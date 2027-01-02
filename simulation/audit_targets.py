"""Independent, standard-library check of saved VerdictTrace predictions and rates."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

DEFAULT = Path(__file__).parent / "verdicttrace/paired/results/targets"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def records(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def table(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rate(a, b):
    return round(a / b, 6) if b else None


def audit(raw, reference=DEFAULT):
    meta = json.loads((reference / "manifest.json").read_text(encoding="utf-8"))
    for root, section in ((raw, "raw_sha256"), (reference, "table_sha256")):
        for name, expected in meta[section].items():
            require(Path(name).name == name, "invalid filename")
            with (root / name).open("rb") as f:
                require(hashlib.file_digest(f, "sha256").hexdigest() == expected, name)
    totals = table(reference, "overall")
    scenarios = {r["condition"] for r in totals}
    methods = {r["policy"] for r in totals}
    require(len(scenarios) == 8 and len(methods) == 10, "study dimensions")
    counts = Counter()
    seen = set()
    decision_count = 0
    for cohort, seeds in meta["cohorts"].items():
        for seed in seeds:
            truth = {t["event_id"]: t["suspicious"] for t in records(raw / f"labels-{seed}.jsonl")}
            require(len(truth) == 1200 and not seen.intersection(truth), "invalid label coverage")
            seen.update(truth)
            keys = set()
            for row in records(raw / f"windows-{seed}.jsonl"):
                eid, condition = row["event_id"], row["condition"]
                key = eid, condition
                require(row["seed"] == seed and key not in keys, "repeated or misplaced window")
                keys.add(key)
                require(set(row["verdicts"]) == methods and condition in scenarios, "wrong view")
                for name, decision in row["verdicts"].items():
                    require(decision in ("unknown", "benign", "suspicious"), "invalid decision")
                    counts[cohort, condition, name, truth[eid], decision] += 1
                    decision_count += 1
            require(len(keys) == 4800, "incomplete seed")
    checked = {}
    for row in totals:
        key = row["cohort"], row["condition"], row["policy"]
        require(key not in checked, "repeated metric")
        tp, up, fn, fp, un, tn = (
            counts[(*key, label, decision)]
            for label in (True, False)
            for decision in ("suspicious", "unknown", "benign")
        )
        require((tp + up + fn, fp + un + tn) == (1200, 1800), "class counts")
        expected = {
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "unknown_positive": up,
            "unknown_negative": un,
            "cleared_positive": fn,
            "missed": up + fn,
            "unknown": un + up,
            "review_rate": rate(3000 - fn - tn, 3000),
            "coverage": rate(3000 - up - un, 3000),
            "precision": rate(tp, tp + fp),
            "recall": rate(tp, 1200),
            "false_flag_rate": rate(fp, 1800),
            "f1": rate(2 * tp, 2 * tp + fp + up + fn),
        }
        for field, value in expected.items():
            require(row[field] == ("" if value is None else str(value)), f"{key} {field}")
        checked[key] = tp, fp
    projections = table(reference, "prevalence")
    for row in projections:
        key = row["cohort"], row["condition"], row["policy"]
        tp, fp = checked[key]
        p = float(row["positive_fraction"])
        true = p * tp / 1200
        false = (1 - p) * fp / 1800
        require(row["precision"] == str(rate(true, true + false)), f"prevalence {key}")
    goals = table(reference, "targets")
    thresholds = {"ordinary": 95, "copy": 90, "bias": 80, "dropout": 85}
    passes = Counter()
    tested = set()
    for row in goals:
        key = row["cohort"], row["condition"], row["policy"]
        tp, fp = checked[key]
        metric = row["metric"]
        require((key, metric) not in tested, "duplicate target")
        tested.add((key, metric))
        if metric == "f1":
            passed = 200 * tp >= thresholds[key[1]] * (1200 + tp + fp)
        else:
            require(metric == "fp" and key[1] == "copy", "unknown target")
            passed = fp < 100
        require(row["passed"] == str(passed), f"incorrect target {key} {metric}")
        passes[key[0], key[2]] += passed
    require((len(checked), len(projections), len(tested)) == (240, 480, 150), "incomplete tables")
    require(len(seen) == 18000 and decision_count == 720000, "incorrect run size")
    return passes


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path, help="folder containing raw predictions and labels")
    cli.add_argument("--tables", type=Path, default=DEFAULT)
    args = cli.parse_args()
    scores = audit(args.raw, args.tables)
    print("Checked 720,000 policy decisions on 18,000 distinct simulated windows.")
    print("Verified 240 summary rows, 480 precision projections and 150 target decisions.")
    for group in ("fresh", "replication", "historical"):
        print(group, {k: scores[group, k] for k in ("guard", "motion", "journal", "late")})
