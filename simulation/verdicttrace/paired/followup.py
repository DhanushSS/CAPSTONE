"""Frozen, whole-drive follow-up study and receiver audit. No real vehicle I/O."""

import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .. import endpoint, io
from ..sim.scenes import rng
from . import decide, experiment, lag_study, residual
from . import paired_data as data

SEEDS = tuple(range(56, 61))
ARMS = ("fixed", "selective", "residual", "tap", "common")
GROUPS = ("holdout", "transfer", "dropout")


def generate(folder, split, seed, instrument):
    """Keep generated labels out of the prediction and ranking interfaces."""
    rows = []
    directory = folder / split
    directory.mkdir()
    with (directory / "truth.jsonl").open("xb") as f:
        for i in range(data.SIZES[split]):
            for event, label in data.generate_drive(seed, split, i, observe_source=instrument):
                rows.append(event)
                f.write(io.canonical(label) + b"\n")
    return decide.prepare(rows)


def answer_key(root, k, prepared):
    return data.answers(root / k, [e.event_id for e, _ in prepared])


def hide_radio(event, row):
    """A paired stress condition, including positive examples, never extra test drives."""
    hidden = rng("drop-radio-v1", event.event_id).random() < 0.2
    if hidden:
        return replace(event, v2x=()), dict(row, v2x=None), True
    return event, row, False


def predict(record, values, limits, hidden=False):
    verdicts = {k: experiment.verdict(record, k) for k in ARMS[:2]}
    verdicts.update({k: residual.assess(limits, values, record, k) for k in ARMS[2:]})
    eid = record["event_id"]
    outcomes = {}
    for method, v in verdicts.items():
        receipt = experiment.observe(eid, v == "suspicious", experiment.condition(eid))
        if receipt["event_id"] != eid or receipt["observed"] != endpoint.reconcile(
            receipt["trace"]
        ):
            raise ValueError("unmatched endpoint observation")
        outcomes[method] = receipt["observed"]
    return {
        "event_id": eid,
        "drive": record["drive"],
        "tick_ms": record["tick_ms"],
        "masked": hidden,
        "signals": record["signals"],
        "values": values,
        "verdicts": verdicts,
        "outcomes": outcomes,
    }


def one_seed(folder, seed):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        instrument = residual.Recorder()
        train = generate(root, "train", seed, None)
        cal = generate(root, "calibration", seed, instrument)
        cal_key = answer_key(root, "calibration", cal)
        model = decide.fit(train, answer_key(root, "train", train), cal, cal_key)
        refs = [
            residual.features(e, row, instrument.samples[e.event_id])
            for e, row in cal
            if not cal_key[e.event_id]["suspicious"] and None not in row.values()
        ]
        limits = residual.calibrate(refs)
        prepared = {k: generate(root, k, seed, instrument) for k in experiment.EVALUATIONS}
        all_events = [e for group in (train, cal, *prepared.values()) for e, _ in group]
        if len({e.drive for e in all_events}) != sum(data.SIZES.values()) or len(
            {e.event_id for e in all_events}
        ) != sum(data.SIZES.values()) * len(data.CAUSES):
            raise ValueError("drive or event reused")
        rows = {k: [] for k in GROUPS}
        old = {k: [] for k in experiment.EVALUATIONS}
        for k, inputs in prepared.items():
            for e, row in inputs:
                readings = instrument.samples[e.event_id]
                rec = experiment.predict(model, e, row)
                old[k].append(rec)
                entry = predict(rec, residual.features(e, row, readings), limits)
                rows[k].append(entry)
                if k == "transfer":
                    shifted, x, masked = hide_radio(e, row)
                    rows["dropout"].append(
                        predict(
                            experiment.predict(model, shifted, x),
                            residual.features(shifted, x, readings),
                            limits,
                            True,
                        )
                        if masked
                        else entry
                    )
        # Freeze detection outputs before opening the evaluation keys. No labels go
        # to the structure optimizer or the ranking function.
        io.write_rows(
            folder / f"windows-{seed}.jsonl", (dict(r, split=k) for k in GROUPS for r in rows[k])
        )
        labels = {}
        for k, inputs in prepared.items():
            labels.update(answer_key(root, k, inputs))
        lag = lag_study.study(train, old, labels, prepared)
        io.write_rows(folder / f"labels-{seed}.jsonl", labels.values())
        info = {"seed": seed, "cutoffs": model["cutoffs"], "limits": limits, "lag": lag}
        io.write_json(folder / f"fit-{seed}.json", info)
        return rows, labels, info


def counts(pairs, arm):
    # Reuse the original definition, including unresolved positives as misses.
    packed = [({"assessment": {"verdict": r["verdicts"][arm]}}, t) for r, t in pairs]
    summary = experiment.score(packed, "selective")
    deliveries = Counter((t["suspicious"], r["outcomes"][arm]) for r, t in pairs)
    for label, key in [(True, "positive"), (False, "benign")]:
        for outcome in experiment.CONDITIONS:
            summary[key + "_" + outcome] = deliveries[label, outcome]
    return summary


def paired_changes(pairs, arm, reference):
    """Resample drives within each seed. Repeated dropout views stay separate."""
    groups = defaultdict(lambda: defaultdict(list))
    for r, t in pairs:
        groups[r["seed"]][r["drive"]].append((r, t))
    cases = []
    for drives in groups.values():
        per = []
        for drive in drives.values():
            successes = sum(t["suspicious"] for _, t in drive)
            if len(drive) != 10 or successes != 4:
                raise ValueError("expected complete drives")
            delta = [0, 0, 0]
            for r, t in drive:
                a, b = (r["verdicts"][k] for k in (arm, reference))
                delta[0 if t["suspicious"] else 1] += (a == "suspicious") - (b == "suspicious")
                delta[2] += (a != "benign") - (b != "benign")
            per.append(delta)
        cases.append(per)
    values = np.asarray(cases, dtype=float) / [4, 6, 10]
    draws = np.random.default_rng(571).integers(0, values.shape[1], (2000, *values.shape[:2]))
    averages = values[np.arange(len(cases))[None, :, None], draws, :].mean(axis=(1, 2))
    stats = np.vstack((values.mean(axis=(0, 1)), np.quantile(averages, (0.025, 0.975), axis=0)))
    return {
        k: dict(zip(("difference", "lo", "hi"), row.round(7).tolist(), strict=True))
        for k, row in zip(("recall", "false_flag_rate", "review_rate"), stats.T, strict=True)
    }


def csvfile(path, rows):
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def study(folder, seeds=SEEDS):
    folder = Path(folder)
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("expected distinct seeds")
    folder.mkdir(parents=True, exist_ok=False)
    groups = defaultdict(list)
    ranking = []
    sensitivity = []
    runs = []
    for seed in seeds:
        windows, labels, info = one_seed(folder, seed)
        for k, rows in windows.items():
            pairs = [(dict(r, seed=seed), labels[r["event_id"]]) for r in rows]
            groups[k].extend(pairs)
            runs.extend(dict(seed=seed, split=k, policy=arm, **counts(pairs, arm)) for arm in ARMS)
        for mode, a in info["lag"]["arms"].items():
            ranking.append(
                dict(
                    seed=seed,
                    ranking=mode,
                    scorable=info["lag"]["scored_windows"],
                    **{key: val for key, val in a.items() if key != "selected"},
                )
            )
        for split, results in info["lag"]["exploratory_half"].items():
            for name, result in results.items():
                sensitivity.append(dict(seed=seed, split=split, ranking=name, **result))
        print("Completed seed", seed, flush=True)
    aggregate = []
    cause_rows = []
    changes = {}
    for k, pairs in groups.items():
        strata = defaultdict(list)
        for r, t in pairs:
            strata[t["cause"]].append((r, t))
        changes[k] = {
            "masked": sum(r["masked"] for r, _ in pairs),
            "masked_positive": sum(r["masked"] and t["suspicious"] for r, t in pairs),
            "both_taps": sum(
                all(v["tap"] is not None for v in r["values"].values()) for r, _ in pairs
            ),
        }
        for arm in ARMS:
            summary = counts(pairs, arm)
            aggregate.append(dict(split=k, policy=arm, **summary))
            print(
                k,
                arm,
                summary["tp"],
                summary["fp"],
                summary["recall"],
                summary["coverage"],
                flush=True,
            )
            for cause in data.CAUSES:
                cause_rows.append(
                    dict(split=k, policy=arm, cause=cause, **counts(strata[cause], arm))
                )
        for a, b in [
            ("residual", "selective"),
            ("residual", "fixed"),
            ("tap", "residual"),
            ("tap", "fixed"),
            ("common", "tap"),
        ]:
            changes[k][a + "_vs_" + b] = paired_changes(pairs, a, b)
    csvfile(folder / "overall.csv", aggregate)
    csvfile(folder / "by_seed.csv", runs)
    csvfile(folder / "by_cause.csv", cause_rows)
    csvfile(folder / "ranking.csv", ranking)
    csvfile(folder / "ranking_half.csv", sensitivity)
    io.write_json(folder / "contrasts.json", changes)
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}
    io.write_json(
        folder / "manifest.json", {"schema": "followup-v1", "seeds": list(seeds), "sha256": hashes}
    )
    return aggregate


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--single", action="store_true", help="run the first seed only")
    args = parser.parse_args()
    study(args.output, SEEDS[:1] if args.single else SEEDS)
