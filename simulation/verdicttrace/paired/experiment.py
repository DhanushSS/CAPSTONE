"""Predeclared, drive-disjoint paired experiment. No hardware or network access."""

from collections import Counter, defaultdict
from dataclasses import replace
from types import SimpleNamespace

from .. import endpoint, io, policy
from ..sim.scenes import rng
from . import decide
from . import paired_data as data

EVALUATIONS = ("holdout", "transfer")
QUICK = {"train": 16, "calibration": 8, "holdout": 4, "transfer": 4}
CONDITIONS = ("received", "blocked", "lost", "unknown", "late")


def observe(event_id, hold, mode):
    """Each window emits one simulated notification with its own clock origin."""
    decision = SimpleNamespace(
        action="QUARANTINE" if hold else "ALLOW", decision_ms=policy.CUTOFF_MS
    )
    trace = endpoint.transport(decision, {"mode": mode, "delay_ms": 5})
    # Bind the observer's receipt to the event before joining the two streams.
    return {
        "event_id": event_id,
        "requested": decision.action,
        "trace": trace,
        "observed": endpoint.reconcile(trace),
    }


def condition(event_id):
    """Draw the same channel condition for both arms before seeing any label."""
    i = int(event_id[:8], 16) % 100
    return ("unobserved", "loss", "bypass")[i // 5] if i < 15 else "normal"


def predict(model, event, row):
    trials = {p: decide.decide(model, row, mode=p)[0] for p in decide.POLICIES[:-1]}
    assessment, signals = decide.decide(model, row)
    no_timing, _ = decide.decide(model, row, timing=False)
    if any(assessment[k] != no_timing[k] for k in ("action", "verdict", "reason")):
        raise ValueError("priority must not change a decision")
    # Channel conditions are identical for both policies and independent of the label.
    mode = condition(event.event_id)
    return {
        "event_id": event.event_id,
        "drive": event.drive,
        "tick_ms": event.tick_ms,
        "assessment": assessment,
        "signals": signals,
        "intent": "unresolved",
        "baselines": {p: t["verdict"] for p, t in trials.items()},
        "delivery": observe(event.event_id, False, mode),
        "shadow": observe(event.event_id, assessment["verdict"] == "suspicious", mode),
    }


def verdict(rec, mode):
    return rec["assessment"]["verdict"] if mode == "selective" else rec["baselines"][mode]


def ratio(n, d):
    return round(n / d, 6) if d else None


def score(pairs, mode):
    counts = Counter((truth["suspicious"], verdict(rec, mode)) for rec, truth in pairs)
    tp, fp = counts[True, "suspicious"], counts[False, "suspicious"]
    tn, fn = counts[False, "benign"], counts[True, "benign"]
    up, un = counts[True, "unknown"], counts[False, "unknown"]
    n = len(pairs)
    decisions = tp + tn + fp + fn
    return {
        "n": n,
        "positives": tp + fn + up,
        "negatives": tn + fp + un,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "cleared_positive": fn,
        "unknown_positive": up,
        "unknown_negative": un,
        "missed": fn + up,
        "unknown": up + un,
        "coverage": ratio(decisions, n),
        "decision_error": ratio(fp + fn, decisions),
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn + up),
        "false_flag_rate": ratio(fp, fp + tn + un),
        "f1": ratio(2 * tp, 2 * tp + fp + fn + up),
        "review_rate": ratio(n - tn - fn, n),
    }


def compare_drives(pairs):
    """Paired percentile intervals conditional on this fitted model and generator."""
    groups = defaultdict(list)
    for r, t in pairs:
        groups[r["drive"]].append((r, t))
    changes = []
    for group in groups.values():
        fixed, sel = (score(group, p) for p in ("fixed", "selective"))
        if fixed["positives"] != 4 or fixed["negatives"] != 6:
            raise ValueError("expected complete balanced drives")
        changes.append(((sel["fp"] - fixed["fp"]) / 6, (sel["tp"] - fixed["tp"]) / 4))
    draws = rng("paired-bootstrap", "v1")
    samples = [draws.choices(changes, k=len(changes)) for _ in range(1000)]
    result = {}
    for j, k in enumerate(("false_flag_rate", "recall")):

        def avg(values, j=j):
            return round(sum(c[j] for c in values) / len(values), 6)

        vals = sorted(avg(b) for b in samples)
        result[k] = {"delta": avg(changes), "lo": vals[24], "hi": vals[974]}
    return result


def receiver(pairs, channel):
    tally = {k: dict.fromkeys(CONDITIONS, 0) for k in ("benign", "suspicious")}
    for rec, truth in pairs:
        receipt = rec[channel]
        hold = channel == "shadow" and verdict(rec, "selective") == "suspicious"
        expected = observe(rec["event_id"], hold, condition(rec["event_id"]))
        if io.canonical(expected) != io.canonical(receipt):
            raise ValueError("observer mismatch")
        tally["suspicious" if truth["suspicious"] else "benign"][receipt["observed"]] += 1
    return tally


def evaluate(records, labels):
    if {r["event_id"] for r in records} != set(labels) or len(records) != len(labels):
        raise ValueError("incomplete prediction set")
    pairs = [(r, labels[r["event_id"]]) for r in records]
    groups = defaultdict(list)
    for r, t in pairs:
        groups[t["cause"]].append((r, t))
    eligible = [(r, t) for r, t in pairs if None not in r["signals"].values()]
    return {
        "complete_inputs": {p: score(eligible, p) for p in ("fixed", "selective")},
        "policies": {p: score(pairs, p) for p in decide.POLICIES},
        "by_cause": {c: score(groups[c], "selective") for c in data.CAUSES},
        "receiver": {c: receiver(pairs, c) for c in ("delivery", "shadow")},
        "change_vs_fixed": compare_drives(pairs),
        "priority_changes": sum(r["assessment"]["timing_bonus"] > 0 for r in records),
    }


def sample_records(predictions):
    """Predetermined whole-drive subset for the witness and capacity study."""
    for split in EVALUATIONS:
        chosen = list(dict.fromkeys(r["drive"] for r in predictions[split]))[:4]
        yield from (r for r in predictions[split] if r["drive"] in chosen)


def queue_order(records):
    """A batch analyst has ten slots shared by both evaluation splits."""
    reviewed = [r for r in records if r["assessment"]["action"] == "review"]

    def order(key):
        return sorted(
            reviewed, key=lambda r: (-r["assessment"][key], r["tick_ms"], r["drive"], r["event_id"])
        )

    return {"arrival": reviewed, "raw": order("raw_score"), "timing": order("score")}


def queue_scores(orders, labels):
    results = {}
    for k, rows in orders.items():
        chosen = rows[:10]
        positives = sum(labels[x["event_id"]]["suspicious"] for x in chosen)
        results[k] = {
            "slots": len(chosen),
            "positives": positives,
            "precision": ratio(positives, len(chosen)),
            "candidates": len(rows),
        }
    return results


def twin(model, prepared, labels):
    """Re-use exactly the same observations with two possible underlying causes."""
    event, row = next((e, x) for e, x in prepared if labels[e.event_id]["cause"] == "sensor_fault")
    other = replace(event, drive="alternative", event_id="other")
    first = decide.decide(model, row)
    second = decide.decide(model, decide.prepare([other])[0][1])
    if first != second:
        raise ValueError("identifier leakage")
    return {
        "original": event.event_id,
        "hypotheses": ["sensor_fault", "lookalike_shift"],
        "identical_output": True,
        "verdict": first[0]["verdict"],
        "intent": "unresolved",
    }


def experiment(root, seed, quick):
    sizes = QUICK if quick else data.SIZES
    seen, drives = set(), set()

    def prepare(split):
        folder = root / "data" / split
        data.write_split(folder, split, sizes[split], seed)
        prepared = decide.prepare(data.read_events(folder))
        ids = [e.event_id for e, _ in prepared]
        group = {e.drive for e, _ in prepared}
        if (
            len(group) != sizes[split]
            or drives & group
            or seen.intersection(ids)
            or len(set(ids)) != sizes[split] * len(data.CAUSES)
        ):
            raise ValueError("split overlap or incorrect size")
        drives.update(group)
        seen.update(ids)
        return prepared

    def key(split, rows):
        return data.answers(root / "data" / split, [e.event_id for e, _ in rows])

    train, cal = prepare("train"), prepare("calibration")
    model = decide.fit(train, key("train", train), cal, key("calibration", cal))
    io.write_json(root / "model.json", model)
    summary = {
        "seed": seed,
        "quick": quick,
        "drives": sizes,
        "cutoffs": model["cutoffs"],
        "splits": {},
    }
    prepared = {k: prepare(k) for k in EVALUATIONS}
    predictions = {k: [predict(model, e, x) for e, x in prepared[k]] for k in EVALUATIONS}
    io.write_rows(root / "predictions.jsonl", (r for k in EVALUATIONS for r in predictions[k]))
    orders = queue_order(sample_records(predictions))
    evaluation_truth = {}
    # The first access to evaluation keys occurs after both sets of predictions are frozen.
    for k in EVALUATIONS:
        labels = key(k, prepared[k])
        evaluation_truth.update(labels)
        summary["splits"][k] = evaluate(predictions[k], labels)
        summary["splits"][k]["twin"] = twin(model, prepared[k], labels)
    summary["queue"] = queue_scores(orders, evaluation_truth)
    io.write_json(root / "metrics.json", summary)
    return summary, predictions
