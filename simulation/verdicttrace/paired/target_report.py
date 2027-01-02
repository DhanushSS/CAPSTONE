"""Build the portable offline scorecard from measured results, without a server."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent


def build(folder):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    tables = {}
    for name in ("overall", "targets", "prevalence", "by_cause"):
        path = folder / (name + ".csv")
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest["table_sha256"][path.name]:
            raise ValueError(f"unexpected results in {path.name}")
        rows = list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))
        if name == "by_cause":
            rows = [
                {k: r[k] for k in ("cohort", "policy", "cause", "tp", "fp", "unknown")}
                for r in rows
                if r["condition"] == "copy" and r["cause"] in ("sensor_fault", "lookalike_shift")
            ]
        tables[name] = rows
    if len(tables["overall"]) != 240 or len(tables["targets"]) != 150:
        raise ValueError("incomplete study")
    encoded = json.dumps(tables, separators=(",", ":"), ensure_ascii=True).replace("<", r"\u003c")
    template = (ROOT / "target_report.html.in").read_text(encoding="utf-8")
    if template.count("__RESULTS__") != 1:
        raise ValueError("missing data slot")
    return template.replace("__RESULTS__", encoded).encode("utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--input", type=Path, default=ROOT / "results" / "targets")
    args = cli.parse_args()
    args.destination.write_bytes(build(args.input))
