"""Portable comparison of the measured decision and queue tradeoffs."""

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent


def summary(folder, raw):
    hashes = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for name in ("overall.csv", "gates.csv"):
        p = folder / name
        if hashlib.sha256(p.read_bytes()).hexdigest() != hashes["table_sha256"][name]:
            raise ValueError("table mismatch")
        with p.open(encoding="utf-8") as f:
            rows.append(list(csv.DictReader(f)))
    samples = {}
    for group, seeds in hashes["cohorts"].items():
        seed = seeds[0]
        filename = f"events-{seed}.jsonl.gz"
        source = gzip.decompress((raw / filename).read_bytes())
        if hashlib.sha256(source).hexdigest() != hashes["uncompressed_sha256"][filename]:
            raise ValueError("trace mismatch")
        # First drive only, without inspecting truth or picking a favourable outcome.
        first = {}
        view = {}
        for line in source.splitlines():
            event = json.loads(line)
            condition = event["condition"]
            if first.setdefault(condition, event["drive"]) == event["drive"]:
                view.setdefault(condition, []).append(
                    {
                        "t": event["time"],
                        "id": event["event_id"][:10],
                        "v": {
                            profile: {
                                name: [v, reason, one and one[:10], two and two[:10]]
                                for name, (v, reason, one, two) in versions.items()
                            }
                            for profile, versions in event["reviews"].items()
                        },
                    }
                )
        if len(view) != 8 or any(len(values) != 10 for values in view.values()):
            raise ValueError("incomplete example")
        samples[group] = view
    return {"rows": rows[0], "checks": rows[1], "sample": samples}


def build(folder, raw):
    data = json.dumps(summary(folder, raw), separators=(",", ":"), ensure_ascii=True).replace(
        "<", r"\u003c"
    )
    template = (ROOT / "reliability_report.html.in").read_text(encoding="utf-8")
    return template.replace("__STUDY__", data).encode("utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--tables", type=Path, default=ROOT / "results" / "reliability")
    opts = cli.parse_args()
    opts.output.write_bytes(build(opts.tables, opts.raw))
