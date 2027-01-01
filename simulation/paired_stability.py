"""Repeat the frozen paired study across five consecutive seeds. No re-selection."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from verdicttrace.paired import experiment

SEEDS = range(51, 56)


def rows(queues):
    for seed in SEEDS:
        with TemporaryDirectory() as tmp:
            metrics, _ = experiment.experiment(Path(tmp), seed, False)
            for order, study in metrics["queue"].items():
                queues.append(dict(seed=seed, order=order, **study))
            for split, report in metrics["splits"].items():
                for name, score in report["policies"].items():
                    yield dict(
                        seed=seed,
                        split=split,
                        policy=name,
                        selective_low=metrics["cutoffs"]["low"],
                        selective_high=metrics["cutoffs"]["high"],
                        **score,
                    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    path = parser.parse_args().output
    if path.exists() or path.is_symlink():
        parser.error("supply a fresh CSV path")
    queues = []
    capacity = path.with_name(path.stem + "_queue.csv")
    if capacity.exists() or capacity.is_symlink():
        parser.error("supply a fresh name for the companion queue CSV")
    data = list(rows(queues))
    with capacity.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=queues[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(queues)
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    for split in experiment.EVALUATIONS:
        for policy in ("fixed", "selective"):
            group = [x for x in data if x["policy"] == policy and x["split"] == split]
            tp, fp, up, un, fn = [
                sum(x[k] for x in group)
                for k in ("tp", "fp", "unknown_positive", "unknown_negative", "cleared_positive")
            ]
            print(
                split,
                policy,
                {
                    "true_flags": tp,
                    "false_flags": fp,
                    "misses": up + fn,
                    "unknown": up + un,
                    "review": tp + fp + up + un,
                    "windows": sum(x["n"] for x in group),
                },
            )


if __name__ == "__main__":
    main()
