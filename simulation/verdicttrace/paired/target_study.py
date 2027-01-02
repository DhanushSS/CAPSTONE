"""Reproduce the paired benchmark on frozen cohorts. See TARGET_PROTOCOL.md."""

import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .. import io
from ..sim.scenes import rng
from . import decide, dependence, experiment, followup, residual
from . import paired_data as data
from . import single_study as reference
from . import target_policy as rule

COHORTS = {
    "fresh": tuple(range(801, 806)),
    "replication": tuple(range(811, 816)),
    "historical": reference.SEEDS,
}
EXTRA = ("motion", "motion_local", "journal", "journal_local", "lossy", "mixed", "late")
POLICIES = reference.POLICIES + EXTRA
CONDITIONS = tuple(name for *_, names in reference.VIEWS for name in names)
TARGETS = (
    ("ordinary", "f1", 95),
    ("copy", "f1", 90),
    ("bias", "f1", 80),
    ("dropout", "f1", 85),
    ("copy", "fp", 100),
)
N_BOOT = 2000
ROOT = Path(__file__).parent


class Capture:
    """Simulated local, lossy record of a noisy sample. Never receives a cause."""

    def __init__(self):
        self.early = defaultdict(lambda: defaultdict(list))
        self.lossy = defaultdict(lambda: defaultdict(list))
        self.sources = {}

    def __call__(self, eid, side, actor, lane, tx_ms, value_cms2):
        key = eid, side
        if key not in self.sources:
            engine = rng("retained-sample-v1", *key)
            self.sources[key] = engine, engine.random()
        engine, outage = self.sources[key]
        lost = engine.random()
        if outage < 0.12 or lost < 0.10:
            return
        # Separate perturbation and delivery delay. The stress view is a subset.
        time = tx_ms + engine.randint(8, 300)
        value = round(value_cms2 / 100 + engine.gauss(0, 0.11), 2)
        item = dependence.Sample(actor, lane, tx_ms, time, value)
        # Store residual perturbation only on the simulation side so the matched
        # negative control gets exactly the same sampling, delay and noise.
        entry = item, round(value * 100) - value_cms2
        self.early[eid][side].append(entry)
        if outage >= 0.40 and lost >= 0.25:
            self.lossy[eid][side].append(entry)

    def views(self, event):
        early, lossy, late = {}, {}, {}
        for s in decide.LAYERS:
            channel = self.early[event.event_id].get(s, ())
            early[s] = [item for item, _ in channel]
            lossy[s] = [item for item, _ in self.lossy[event.event_id].get(s, ())]
            observed = {o.tx_ms: o for o in getattr(event, s)}
            late[s] = [
                dependence.Sample(
                    a.actor,
                    a.lane,
                    a.tx_ms,
                    a.seen_ms,
                    (observed[a.tx_ms].accel_cmps2 + error) / 100,
                )
                for a, error in channel
                if a.tx_ms in observed
            ]
        return {"journal": early, "lossy": lossy, "late": late}


def evaluate(event, row, refs, samples, model, limits):
    """Compute every verdict before joining the truth, experimental view or seed."""
    base = reference.predict(event, row, refs, model, limits)
    layers = rule.measurements(row, base["evidence"])
    guard = base["verdicts"]["guard"]
    versions = {k: rule.comparisons(event, layers, v) for k, v in samples.items()}
    decisions = {
        "motion": rule.classify(layers, guard),
        "motion_local": rule.classify(layers, guard, local=True),
        "journal_local": rule.classify(layers, guard, versions["journal"], local=True),
        **{k: rule.classify(layers, guard, v) for k, v in versions.items()},
    }
    eid = event.event_id
    # Choose the simulated placement per event, outside the inference code.
    # The selector never sees a label and no placement bit enters classify().
    placement = "late" if rng("journal-location-v1", eid).random() < 0.5 else "journal"
    decisions["mixed"] = decisions[placement]
    channel = experiment.condition(eid)
    outcomes = dict(base["outcomes"])
    for k, v in decisions.items():
        outcomes[k] = experiment.observe(eid, v == "suspicious", channel)["observed"]
    return {
        "event_id": eid,
        "drive": event.drive,
        "verdicts": {**base["verdicts"], **decisions},
        "outcomes": outcomes,
        "eligible": [s for s in decide.LAYERS if layers[s] is not None],
        "usable": {k: [s for s in decide.LAYERS if v[s] is not None] for k, v in versions.items()},
        "gaps": {
            k: {s: [x.count, round(x.value, 7)] for s, x in gaps.items() if x}
            for k, gaps in versions.items()
        },
    }


def one_seed(folder, seed):
    with TemporaryDirectory() as tmp:
        model, limits, fitted = reference.fit(Path(tmp), seed)
    if len(fitted) != data.SIZES["train"] + data.SIZES["calibration"]:
        raise ValueError("drive reuse during fitting")
    io.write_json(folder / f"fit-{seed}.json", {"model": model, "limits": limits})
    seen = {}
    with (folder / f"windows-{seed}.jsonl").open("xb") as predictions:
        for split, smooth, bias, groups in reference.VIEWS:
            for index in range(data.SIZES[split]):
                reader, capture = residual.Recorder(), Capture()
                for event, truth in data.generate_drive(
                    seed,
                    split,
                    index,
                    observe_source=reader,
                    observe_capture=capture,
                    smooth=smooth,
                    shared_bias=bias,
                ):
                    if event.drive in fitted:
                        raise ValueError("evaluation drive entered training")
                    eid = event.event_id
                    row = {s: decide.extract(event, s) for s in decide.LAYERS}
                    for name in groups:
                        e, x, hidden = (
                            followup.hide_radio(event, row)
                            if name == "dropout"
                            else (event, row, False)
                        )
                        refs = reference.select(reader.samples[eid], name)
                        # Do not hand even an unused reference to a masked layer.
                        samples = capture.views(e)
                        for s in decide.LAYERS:
                            if x[s] is None:
                                refs[s] = []
                                for view in samples.values():
                                    view[s] = []
                        rec = evaluate(e, x, refs, samples, model, limits)
                        predictions.write(
                            io.canonical(
                                dict(
                                    rec,
                                    condition=name,
                                    seed=seed,
                                    masked=hidden,
                                )
                            )
                            + b"\n"
                        )
                    if smooth or bias:
                        if seen.get(eid) != truth:
                            raise ValueError("counterfactual label drift")
                    elif eid in seen:
                        raise ValueError("reused window")
                    else:
                        seen[eid] = truth
    if len(seen) != 1200:
        raise ValueError("unexpected window count")
    io.write_rows(folder / f"labels-{seed}.jsonl", seen.values())
    return seed


def verdict_gate(row, metric, threshold):
    """Compare integers, without rounding a near miss up to a pass."""
    if (row["positives"], row["negatives"]) != (1200, 1800):
        raise ValueError("wrong cohort size")
    if metric == "fp":
        return row["fp"] < threshold
    if metric != "f1":
        raise ValueError("unsupported metric")
    return 200 * row["tp"] >= threshold * (row["positives"] + row["tp"] + row["fp"])


def bootstrap(pairs):
    """Resample intact drives within seed using identical draws for all policies."""
    by_seed = defaultdict(lambda: defaultdict(list))
    for r, t in pairs:
        by_seed[r["seed"]][r["drive"]].append((r, t))
    if len(by_seed) != 5 or any(len(group) != 60 for group in by_seed.values()):
        raise ValueError("expected 5 × 60 drives")
    counts = np.zeros((5, 60, len(POLICIES), 2), dtype=np.int32)
    for i, drives in enumerate(by_seed.values()):
        for j, block in enumerate(drives.values()):
            if Counter(t["cause"] for _, t in block) != Counter(data.CAUSES.keys()):
                raise ValueError("incomplete drive")
            for r, t in block:
                for k, arm in enumerate(POLICIES):
                    counts[i, j, k, int(not t["suspicious"])] += r["verdicts"][arm] == "suspicious"
    gen = np.random.default_rng(80105)
    totals = np.zeros((N_BOOT, len(POLICIES), 2), dtype=np.int32)
    for seed in counts:
        totals += seed[gen.integers(0, 60, (N_BOOT, 60))].sum(axis=1, dtype=np.int32)
    tp, fp = totals.transpose(2, 0, 1)
    f1 = 2 * tp / (1200 + tp + fp)
    guard = POLICIES.index("guard")
    low, high = np.quantile(
        np.stack([f1, fp, f1 - f1[:, [guard]], fp - fp[:, [guard]]]), (0.025, 0.975), axis=1
    )
    return {
        arm: {
            f"{metric}_{bound}": round(float(array[j, k]), 7)
            for j, metric in enumerate(("f1", "fp", "d_f1", "d_fp"))
            for bound, array in (("low", low), ("high", high))
        }
        for k, arm in enumerate(POLICIES)
    }


def load_cohort(folder, seeds):
    groups = defaultdict(list)
    ids = set()
    for seed in seeds:
        labels = list(io.read_rows(folder / f"labels-{seed}.jsonl"))
        truth = {t["event_id"]: t for t in labels}
        if len(labels) != 1200 or len(truth) != 1200 or set(truth) & ids:
            raise ValueError("duplicated or missing labels")
        ids.update(truth)
        windows = defaultdict(set)
        for r in io.read_rows(folder / f"windows-{seed}.jsonl"):
            group, eid = r["condition"], r["event_id"]
            if r["seed"] != seed or group not in CONDITIONS or eid in windows[group]:
                raise ValueError("incorrect prediction schedule")
            if set(r["verdicts"]) != set(POLICIES) or set(r["outcomes"]) != set(POLICIES):
                raise ValueError("incomplete policies")
            t = truth[eid]
            if t["suspicious"] is not bool(data.CAUSES[t["cause"]]):
                raise ValueError("inconsistent answer key")
            if len(r["eligible"]) < 2 and any(
                r["verdicts"][k] != "unknown"
                for k in POLICIES
                if k not in ("motion_local", "journal_local")
            ):
                raise ValueError("paired policy used an incomplete pair")
            if r["masked"] and (
                "v2x" in r["eligible"] or any("v2x" in sides for sides in r["usable"].values())
            ):
                raise ValueError("hidden observation was reused")
            if not r["usable"]["journal"] and r["verdicts"]["journal"] != r["verdicts"]["motion"]:
                raise ValueError("inconsistent fallback")
            if any(
                r["verdicts"][k] == "benign" and r["verdicts"]["guard"] != "benign" for k in EXTRA
            ):
                raise ValueError("unapproved clearance")
            windows[group].add(eid)
            groups[group].append((r, t))
        if any(len(windows[g]) != 600 for g in CONDITIONS):
            raise ValueError("expected 600 windows per seed and condition")
        if windows["ordinary"] | windows["shifted"] != set(truth):
            raise ValueError("unexpected split overlap")
        for split, _, _, names in reference.VIEWS:
            anchor = "ordinary" if split == "holdout" else "shifted"
            if any(windows[g] != windows[anchor] for g in names):
                raise ValueError("counterfactual pairing error")
    return groups


def check_history(name, rows):
    def key(r):
        return str(r.get("seed", "")), r["condition"], r["policy"]

    with (ROOT / "results" / "single" / name).open(encoding="utf-8") as src:
        expected = {key(r): r for r in csv.DictReader(src)}
    actual = {
        key(r): r for r in rows if r["cohort"] == "historical" and r["policy"] in reference.POLICIES
    }
    if actual.keys() != expected.keys():
        raise ValueError("historical coverage changed")
    for k, r in actual.items():
        for field, value in r.items():
            if field in expected[k] and ("" if value is None else str(value)) != expected[k][field]:
                raise ValueError(f"historical mismatch {k} {field}")
    return len(actual)


def summarize(raw, folder):
    totals, causes, by_seed, rates, gates, coverage = [], [], [], [], [], []
    for cohort, seeds in COHORTS.items():
        groups = load_cohort(raw, seeds)
        for name in CONDITIONS:
            pairs = groups[name]
            intervals = bootstrap(pairs)
            strata, runs = defaultdict(list), defaultdict(list)
            for r, t in pairs:
                strata[t["cause"]].append((r, t))
                runs[r["seed"]].append((r, t))
            for source in ("journal", "lossy", "late"):
                coverage.append(
                    {
                        "cohort": cohort,
                        "condition": name,
                        "source": source,
                        "windows": len(pairs),
                        "masked": sum(r["masked"] for r, _ in pairs),
                        "eligible_pair": sum(len(r["eligible"]) == 2 for r, _ in pairs),
                        "usable_can": sum("can" in r["usable"][source] for r, _ in pairs),
                        "usable_v2x": sum("v2x" in r["usable"][source] for r, _ in pairs),
                        "both_records": sum(len(r["usable"][source]) == 2 for r, _ in pairs),
                        "neither_record": sum(not r["usable"][source] for r, _ in pairs),
                    }
                )
            for arm in POLICIES:
                case = {"cohort": cohort, "condition": name, "policy": arm}
                row = followup.counts(pairs, arm)
                totals.append(dict(**case, **row, **intervals[arm]))
                for cause in data.CAUSES:
                    causes.append(dict(**case, cause=cause, **followup.counts(strata[cause], arm)))
                for seed in seeds:
                    by_seed.append(dict(**case, seed=seed, **followup.counts(runs[seed], arm)))
                for rate in (0.01, 0.001):
                    rates.append(dict(**case, **reference.projection(row, rate)))
                for condition, metric, limit in TARGETS:
                    if condition != name:
                        continue
                    lo, hi = (intervals[arm][f"{metric}_{b}"] for b in ("low", "high"))
                    is_f1 = metric == "f1"
                    gates.append(
                        dict(
                            **case,
                            metric=metric,
                            rule=f">={limit}%" if is_f1 else f"<{limit}",
                            measured=row[metric],
                            low=lo,
                            high=hi,
                            passed=verdict_gate(row, metric, limit),
                            interval_meets=(lo >= limit / 100 if is_f1 else hi < limit),
                        )
                    )
    checks = {
        "historical_summary_rows": check_history("overall.csv", totals),
        "historical_seed_rows": check_history("by_seed.csv", by_seed),
    }
    for name, rows in [
        ("overall", totals),
        ("by_cause", causes),
        ("by_seed", by_seed),
        ("prevalence", rates),
        ("targets", gates),
        ("evidence", coverage),
    ]:
        followup.csvfile(folder / f"{name}.csv", rows)
    checks["cohorts"] = COHORTS
    checks["bootstrap_draws"] = N_BOOT
    checks["raw_sha256"] = {p.name: digest(p) for p in sorted(raw.glob("*.json*"))}
    checks["table_sha256"] = {p.name: digest(p) for p in sorted(folder.glob("*.csv"))}
    io.write_json(folder / "manifest.json", checks)
    return gates


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(folder, jobs=1):
    seeds = [s for block in COHORTS.values() for s in block]
    if len(seeds) != len(set(seeds)) or set(seeds).intersection({301, 302, 303}):
        raise ValueError("cohort reuse")
    if jobs < 1 or jobs > len(seeds):
        raise ValueError("invalid worker count")
    folder.mkdir(parents=True, exist_ok=False)
    raw = folder / "raw"
    raw.mkdir()
    if jobs == 1:
        for seed in seeds:
            print("Completed seed", one_seed(raw, seed), flush=True)
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for seed in pool.map(one_seed, [raw] * len(seeds), seeds):
                print("Completed seed", seed, flush=True)
    gates = summarize(raw, folder)
    for cohort in COHORTS:
        print(
            cohort,
            {
                arm: sum(
                    1 for g in gates if g["cohort"] == cohort and g["policy"] == arm and g["passed"]
                )
                for arm in POLICIES
            },
        )


def verify(folder, expected):
    """Require a full deterministic rerun, including the separately saved answers."""
    for name in (
        "overall.csv",
        "by_cause.csv",
        "by_seed.csv",
        "prevalence.csv",
        "targets.csv",
        "evidence.csv",
        "manifest.json",
    ):
        if digest(folder / name) != digest(expected / name):
            raise ValueError(f"replay differs in {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new path for the run and raw records")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--verify", action="store_true", help="compare with the tracked results")
    args = parser.parse_args()
    run(args.output, args.jobs)
    if args.verify:
        verify(args.output, ROOT / "results" / "targets")
        print("Replay matched all reference tables and raw file hashes.")


if __name__ == "__main__":
    main()
