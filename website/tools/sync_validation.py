"""Build or verify the two paired studies and the site's record comparison."""

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

SITE = Path(__file__).resolve().parents[1]
DIST = SITE / "dist"
DOWNLOADS = DIST / "research"
RUNS = {"confirm": list(range(921, 926)), "validation": list(range(931, 936))}
PROFILES = ("early", "late", "mixed", "lossy", "absent", "spike", "combined")
TESTS = (
    ("ordinary", "f1", ">=95%"),
    ("copy", "f1", ">=90%"),
    ("bias", "f1", ">=80%"),
    ("dropout", "f1", ">=85%"),
    ("copy", "fp", "<100"),
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def rows(path, keys):
    with path.open(encoding="utf-8", newline="") as source:
        items = {}
        for row in csv.DictReader(source):
            key = tuple(row[column] for column in keys)
            require(key not in items, f"Duplicate record in {path.name}: {key}")
            items[key] = row
        return items


def comparison(folder, manifest):
    overall = rows(folder / "overall.csv", ["cohort", "profile", "rule", "condition"])
    checks = rows(folder / "gates.csv", ["cohort", "profile", "rule", "condition", "metric"])
    require(len(overall) == 1120 and len(checks) == 700, "Review study dimensions")
    data = {}
    for cohort, seeds in RUNS.items():
        require(manifest["cohorts"][cohort] == seeds, "Unexpected confirmation seeds")
        data[cohort] = {}
        for profile in PROFILES:
            results = data[cohort][profile] = {}
            for rule in ("prior", "quality"):
                scores = []
                for condition, metric, target in TESTS:
                    key = (cohort, profile, rule, condition)
                    row = overall[key]
                    check = checks[(*key, metric)]
                    tp, fp = int(row["tp"]), int(row["fp"])
                    require((row["n"], row["positives"]) == ("3000", "1200"), key)
                    expected = 2 * tp / (tp + fp + 1200) if metric == "f1" else fp
                    score = float(row[metric]) if metric == "f1" else fp
                    passed = expected >= int(target[2:-1]) / 100 if metric == "f1" else fp < 100
                    require(abs(score - expected) < 1e-7 and float(check["value"]) == score, key)
                    require(check["target"] == target and check["passed"] == str(passed), key)
                    scores.append([score, passed])
                source = overall[cohort, profile, rule, "ordinary"]
                results[rule] = dict(scores=scores, **{
                    field: int(source[field]) for field in ("tp", "fp", "review_events", "cases")
                })
    for cohort in data.values():
        for profile, count in (("early", 5), ("late", 2)):
            passed = sum(flag for _, flag in cohort[profile]["quality"]["scores"])
            require(passed == count, "Review the benchmark headline")
    return data


def build(repo):
    files = {}
    for name, stem, checks in (
        ("Targets", "Target", "targets.csv"),
        ("Reliability", "Reliability", "gates.csv"),
    ):
        folder = repo / "simulation/verdicttrace/paired/results" / name.lower()
        manifest = json.loads((folder / "manifest.json").read_text())
        base = f"VerdictTrace_{name}"
        report = repo / "reports" / f"{base}.html"
        kit = repo / "reports" / f"{base}_Replay.zip"
        with ZipFile(kit) as archive:
            def matches(path):
                require(archive.read(f"{base}/{path.relative_to(repo).as_posix()}") == path.read_bytes(),
                        f"Replay kit disagrees with {path.name}")

            matches(report)
            matches(folder / "manifest.json")
            for filename, digest in manifest["table_sha256"].items():
                path = folder / filename
                require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, filename)
                matches(path)
            raw = manifest.get("raw_sha256") or manifest["uncompressed_sha256"]
            require(len(raw) == (45 if name == "Targets" else 50), "Unexpected replay size")
            for filename, digest in raw.items():
                payload = archive.read(f"{base}/raw/{filename}")
                if filename.endswith(".gz"):
                    payload = gzip.decompress(payload)
                require(hashlib.sha256(payload).hexdigest() == digest, filename)
        files[DOWNLOADS / kit.name] = kit.read_bytes()
        files[DOWNLOADS / report.name] = report.read_bytes()
        for label, source in (("Benchmarks", "overall.csv"), ("Checks", checks)):
            files[DOWNLOADS / f"VerdictTrace_{stem}_{label}.csv"] = (folder / source).read_bytes()
        if name == "Reliability":
            payload = json.dumps(comparison(folder, manifest), separators=(",", ":"))
            files[DIST / "validation-data.js"] = f"window.VTValidation={payload};\n".encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=SITE.parent, help="CAPSTONE root")
    parser.add_argument("--check", action="store_true", help="Verify without writing")
    args = parser.parse_args()
    files = build(args.repo.resolve())
    changed = [p for p, data in files.items() if not p.is_file() or p.read_bytes() != data]
    if args.check and changed:
        raise SystemExit("Out of sync: " + ", ".join(p.name for p in changed))
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(files[path])
    print(f"Verified 95 replay inputs, 10 tables and {len(files)} outputs. Updated {len(changed)}.")


if __name__ == "__main__":
    main()
