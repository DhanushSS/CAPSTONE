"""Reproducible one-computer comparison. See SINGLE_PROTOCOL.md for fixed design."""

from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import io
from ..sim.scenes import key
from . import decide, dependence, experiment, fleet, followup, residual
from . import paired_data as data

SEEDS = tuple(range(71, 76))
POLICIES = ("fixed", "sender", "guard")
SAMPLE_GROUPS = ("ordinary", "copy", "shifted", "smooth", "bias")
VIEWS = (
    ("holdout", False, False, ("ordinary", "copy", "blend")),
    ("transfer", False, False, ("shifted", "shifted_copy", "dropout")),
    ("transfer", True, False, ("smooth",)),
    ("holdout", False, True, ("bias",)),
)


def fit(root, seed):
    instrument = residual.Recorder()
    train = followup.generate(root, "train", seed, None)
    cal = followup.generate(root, "calibration", seed, instrument)
    truth = followup.answer_key(root, "calibration", cal)
    model = decide.fit(train, followup.answer_key(root, "train", train), cal, truth)
    limits = residual.calibrate(
        [
            residual.features(e, x, instrument.samples[e.event_id])
            for e, x in cal
            if not truth[e.event_id]["suspicious"] and None not in x.values()
        ]
    )
    return model, limits, {e.drive for e, _ in train + cal}


def select(readings, group):
    fraction = {"copy": 1.0, "shifted_copy": 1.0, "blend": 0.5}.get(group, 0)
    return {
        side: [
            dependence.Sample(
                r.actor,
                r.lane,
                r.tx_ms,
                r.seen_ms,
                round((1 - fraction) * r.upstream + fraction * r.common, 4),
            )
            for r in readings.get(side, ())
        ]
        for side in decide.LAYERS
    }


def predict(event, row, readings, model, limits):
    a, scores = decide.decide(model, row)
    fixed = decide.decide(model, row, mode="fixed")[0]["verdict"]
    evidence = dependence.inspect(event, row, readings)
    control = dependence.decision({"signals": scores, "assessment": a}, evidence, limits)
    verdicts = {"fixed": fixed, "sender": control["baseline"], "guard": control["verdict"]}
    channel = experiment.condition(event.event_id)
    outcomes = {
        k: experiment.observe(event.event_id, v == "suspicious", channel)["observed"]
        for k, v in verdicts.items()
    }
    return {
        "event_id": event.event_id,
        "drive": event.drive,
        "tick_ms": event.tick_ms,
        "signals": scores,
        "score": a["score"],
        "evidence": evidence,
        "control": control,
        "verdicts": verdicts,
        "outcomes": outcomes,
    }


def case_record(event, result, group, index):
    # Each counterfactual has its own identity. The simulated transport draws
    # are paired by original event. Observer votes never flow back into detection.
    eid = key("single-case", group, event.event_id)
    v = result["control"]["verdict"]
    if v == "unknown":
        vote = {
            "status": "local_only",
            "verdict": None,
            "independent": 0,
            "reason": "local_abstention",
            "synthetic": True,
        }
    else:
        vote = fleet.demo(eid, v, fleet.SCENARIOS[index % len(fleet.SCENARIOS)])
    channel = experiment.condition(event.event_id)
    return {
        "event_id": eid,
        "source_event": event.event_id,
        "drive": event.drive,
        "tick_ms": event.tick_ms,
        "signals": result["signals"],
        "evidence": result["evidence"],
        "assessment": {
            "verdict": v,
            "score": result["score"],
            "action": "allow" if v == "benign" else "review",
            "reason": result["control"]["reason"],
        },
        "delivery": experiment.observe(eid, False, channel),
        "shadow": experiment.observe(eid, v == "suspicious", channel),
        "fleet": vote,
        "intent": "unresolved",
    }


def run_seed(folder, seed, examples):
    with TemporaryDirectory() as tmp:
        model, limits, fitted = fit(Path(tmp), seed)
    io.write_json(folder / f"fit-{seed}.json", {"model": model, "limits": limits})
    n = 0
    with (
        (folder / f"windows-{seed}.jsonl").open("xb") as predictions,
        (folder / f"labels-{seed}.jsonl").open("xb") as answers,
    ):
        seen = set()
        for split, smooth, bias, groups in VIEWS:
            for i in range(data.SIZES[split]):
                instrument = residual.Recorder()
                for event, truth in data.generate_drive(
                    seed, split, i, observe_source=instrument, smooth=smooth, shared_bias=bias
                ):
                    if event.drive in fitted:
                        raise ValueError("evaluation drive used for fitting")
                    row = {side: decide.extract(event, side) for side in decide.LAYERS}
                    if not smooth and not bias:
                        if event.event_id in seen:
                            raise ValueError("duplicate evaluation window")
                        seen.add(event.event_id)
                        answers.write(io.canonical(truth) + b"\n")
                    elif event.event_id not in seen:
                        raise ValueError("counterfactual missing original")
                    for group in groups:
                        e, x, hidden = (
                            followup.hide_radio(event, row)
                            if group == "dropout"
                            else (event, row, False)
                        )
                        refs = select(instrument.samples[event.event_id], group)
                        r = predict(e, x, refs, model, limits)
                        predictions.write(
                            io.canonical(dict(r, seed=seed, condition=group, masked=hidden)) + b"\n"
                        )
                        if i < 2 and group in SAMPLE_GROUPS:
                            examples.append(case_record(e, r, group, len(examples)))
                        n += 1
    if len(seen) != 1200 or n != 4800:
        raise ValueError("incomplete drive schedule")


def count(pairs, policy):
    counts = followup.counts(pairs, policy)
    if policy == "guard":
        leads = [t for r, t in pairs if r["control"]["sensor_lead"]]
        counts.update(
            sensor_leads=len(leads),
            fault_leads=sum(t["cause"] == "sensor_fault" for t in leads),
            suspicious_leads=sum(t["suspicious"] for t in leads),
            copy_warnings=sum(bool(r["control"]["warned"]) for r, t in pairs),
            extra_flags=sum(r["control"]["reason"] == "possible_copy" for r, t in pairs),
            faults_without_lead=sum(
                t["cause"] == "sensor_fault"
                and r["verdicts"]["guard"] == "unknown"
                and not r["control"]["sensor_lead"]
                for r, t in pairs
            ),
        )
    else:
        counts.update(
            dict.fromkeys(
                (
                    "sensor_leads",
                    "fault_leads",
                    "suspicious_leads",
                    "copy_warnings",
                    "extra_flags",
                    "faults_without_lead",
                ),
                None,
            )
        )
    return counts


def projection(stats, rate):
    """Standardize within-class rates, keeping unknowns in both denominators."""
    pos, neg = stats["positives"], stats["negatives"]
    true = rate * stats["tp"] / pos
    false = (1 - rate) * stats["fp"] / neg
    queue = rate * (1 - stats["cleared_positive"] / pos) + (1 - rate) * (1 - stats["tn"] / neg)
    return {
        "positive_fraction": rate,
        "precision": experiment.ratio(true, true + false),
        "true_per_10000": round(true * 10000, 2),
        "false_per_10000": round(false * 10000, 2),
        "review_per_10000": round(queue * 10000, 2),
    }


def summarize(folder, seeds):
    total, causes, seed_rows, rates = [], [], [], []
    groups = defaultdict(list)
    ids = set()
    for seed in seeds:
        truth = {t["event_id"]: t for t in io.read_rows(folder / f"labels-{seed}.jsonl")}
        if len(truth) != 1200 or ids.intersection(truth):
            raise ValueError("unexpected label coverage")
        ids.update(truth)
        per_seed = defaultdict(list)
        for r in io.read_rows(folder / f"windows-{seed}.jsonl"):
            item = r, truth[r["event_id"]]
            per_seed[r["condition"]].append(item)
            groups[r["condition"]].append(item)
        for group, pairs in per_seed.items():
            if len(pairs) != 600 or len({r["event_id"] for r, t in pairs}) != 600:
                raise ValueError("incomplete or duplicate condition")
            for policy in POLICIES:
                seed_rows.append(
                    dict(seed=seed, condition=group, policy=policy, **count(pairs, policy))
                )
    changes = {}
    for group, pairs in groups.items():
        changes[group] = followup.paired_changes(pairs, "guard", "sender")
        strata = defaultdict(list)
        for r, t in pairs:
            strata[t["cause"]].append((r, t))
        for policy in POLICIES:
            values = count(pairs, policy)
            total.append(dict(condition=group, policy=policy, **values))
            for cause, subset in sorted(strata.items()):
                causes.append(
                    dict(condition=group, policy=policy, cause=cause, **count(subset, policy))
                )
            for rate in (0.01, 0.001):
                rates.append(dict(condition=group, policy=policy, **projection(values, rate)))
    for name, rows in [
        ("overall", total),
        ("by_cause", causes),
        ("by_seed", seed_rows),
        ("prevalence", rates),
    ]:
        followup.csvfile(folder / (name + ".csv"), rows)
    io.write_json(folder / "intervals.json", changes)


def run(folder, seeds=SEEDS):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    cases = []
    for seed in seeds:
        run_seed(folder, seed, cases)
        print("Finished seed", seed, flush=True)
    if len({r["event_id"] for r in cases}) != len(seeds) * 100:
        raise ValueError("invalid witness sample")
    io.write_rows(folder / "cases.jsonl", cases)
    summarize(folder, seeds)
