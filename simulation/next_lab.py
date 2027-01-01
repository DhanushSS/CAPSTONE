"""Build and independently check the offline follow-up study."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from verdicttrace import io
from verdicttrace.paired import (
    bench_intake,
    local_review,
    pipeline,
    second_witness,
    witness,
)

SEEDS = list(range(56, 61))
ROOTS = ("study", "demo", "confirm", "timing")
CSV_NAMES = ("overall", "by_seed", "by_cause", "ranking", "ranking_half")


def _sha(p):
    if not p.is_file() or p.is_symlink():
        raise ValueError(f"expected regular file {p.name}")
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _tree(root):
    """All release data, including both signed batches and the standalone dashboard."""
    files = {"index.html": _sha(root / "index.html")}
    for folder in ROOTS:
        d = root / folder
        if not d.is_dir() or d.is_symlink():
            raise ValueError("invalid study folder")
        for p in sorted(d.rglob("*")):
            if p.is_symlink():
                raise ValueError("linked input")
            if p.is_file() and p.name != ".DS_Store":
                files[p.relative_to(root).as_posix()] = _sha(p)
    return {"schema": "verdicttrace-lab-release-v1", "sha256": files}


def _read_csv(p):
    def convert(v):
        if v is None or v == "":
            return None
        try:
            return int(v)
        except ValueError:
            try:
                return float(v)
            except ValueError:
                return v

    with p.open(newline="", encoding="utf-8") as f:
        return [{k: convert(v) for k, v in r.items()} for r in csv.DictReader(f)]


def study_data(folder, replay):
    files = [k + ".csv" for k in CSV_NAMES] + ["contrasts.json"]
    for seed in SEEDS:
        files.extend([f"fit-{seed}.json", f"windows-{seed}.jsonl", f"labels-{seed}.jsonl"])
    expected = {n: _sha(folder / n) for n in files}
    manifest = pipeline._json(folder / "manifest.json")
    if manifest != {"schema": "followup-v1", "seeds": SEEDS, "sha256": expected}:
        raise ValueError("incomplete or altered study manifest")
    if replay:
        from verdicttrace.paired import followup

        with TemporaryDirectory(prefix="vt-check-") as tmp:
            fresh = Path(tmp) / "study"
            followup.study(fresh)
            for name in files:
                if _sha(fresh / name) != expected[name]:
                    raise ValueError("fresh study differs for " + name)
    output = {name: _read_csv(folder / (name + ".csv")) for name in CSV_NAMES}
    output["changes"] = pipeline._json(folder / "contrasts.json")
    return output


def batch(folder, replay):
    sample = folder / "sample"
    checkpoint = folder / "sample.checkpoint.json"
    replica = folder / "second"
    anchor = folder / "second.checkpoint.json"
    args = sample, checkpoint, replica, anchor
    if replay:
        pipeline.verify(sample, checkpoint, replay=True)
    checked = second_witness.verify(sample, replica, checkpoint, anchor)
    session = pipeline._json(folder / "rehearsal.json")
    if {k: session[k] for k in checked} != checked or session.get("transport") != "local-rehearsal":
        raise ValueError("inconsistent witness rehearsal")
    records = local_review.verified_records(*args)
    report = pipeline._json(folder / "review.json")
    local_review.validate(records, report)
    seed = pipeline._json(sample / "metrics.json")["seed"]
    result = {"seed": seed, "review": report, "session": session}
    if seed == 56:
        initial = pipeline._json(folder / "initial.json")
        local_review.validate(records, initial)
        result["initial_overrides"] = initial["overrides"]
    return result


def load_data(root, replay=False):
    fixture = bench_intake.audit(root / "timing")
    if (
        fixture != pipeline._json(root / "timing/result.json")
        or fixture["declared_origin"] != "synthetic_fixture"
    ):
        raise ValueError("timing check differs from recorded result")
    data = study_data(root / "study", replay)
    data["timing"] = fixture
    for name, seed in [("demo", 56), ("confirm", 61)]:
        data[name] = batch(root / name, replay)
        if data[name]["seed"] != seed:
            raise ValueError("incorrect case study seed")
    # Confirm exact identity with the unmodified baseline for the first study seed.
    orig = list(io.read_rows(root / "demo/sample/predictions.jsonl"))
    added = [r for r in io.read_rows(root / "study/windows-56.jsonl") if r["split"] != "dropout"]
    for prev, cur in zip(orig, added, strict=True):
        if (
            prev["event_id"] != cur["event_id"]
            or prev["signals"] != cur["signals"]
            or prev["baselines"]["fixed"] != cur["verdicts"]["fixed"]
            or prev["assessment"]["verdict"] != cur["verdicts"]["selective"]
            or prev["shadow"]["observed"] != cur["outcomes"]["selective"]
        ):
            raise ValueError("baseline changed between studies")
    return data


def render(data):
    template = Path(__file__).with_name("verdicttrace") / "paired/followup.html.in"
    shared = template.with_name("dashboard.html.in").read_bytes().split(b"<main", 1)[0]
    shared = shared.replace(b"Paired benchmark", b"Evidence lab").replace(
        b"</style>", template.with_name("followup.css").read_bytes() + b"</style>"
    )
    return shared + template.read_bytes().replace(
        b"@@DATA@@", io.canonical(data).replace(b"<", b"\\u003c")
    )


def publish_local(root, checkpoint):
    if checkpoint.exists() or checkpoint.is_symlink() or (root / "seal").exists():
        raise FileExistsError("choose a fresh export and checkpoint")
    with (root / "index.html").open("xb") as f:
        f.write(render(load_data(root)))
    result = witness.seal(root / "seal", [_tree(root)])
    with checkpoint.open("xb") as f:
        f.write(io.canonical(result["anchor"]) + b"\n")


def verify(root, checkpoint, replay=False):
    if checkpoint.resolve().is_relative_to((root / "seal").resolve()):
        raise ValueError("use a separately retained release checkpoint")
    signed = witness.open_verified(root / "seal", pipeline._json(checkpoint))
    if len(signed) != 1 or signed[0] != _tree(root):
        raise ValueError("release differs from trusted checkpoint")
    data = load_data(root, replay)
    if (root / "index.html").read_bytes() != render(data):
        raise ValueError("dashboard differs from recomputed report")
    return {
        "files": len(signed[0]["sha256"]),
        "seeds": SEEDS,
        "matching_records": sum(
            data[k]["session"]["matching_records"] for k in ("demo", "confirm")
        ),
        "cases": sum(len(data[k]["review"]["cases"]) for k in ("demo", "confirm")),
        "replayed": replay,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "export"))
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument(
        "--replay", action="store_true", help="also regenerate the scientific study and paired runs"
    )
    a = parser.parse_args()
    if a.command == "export":
        publish_local(a.bundle, a.checkpoint)
    print("Verified", json.dumps(verify(a.bundle, a.checkpoint, a.replay), sort_keys=True))


if __name__ == "__main__":
    main()
