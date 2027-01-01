"""Bind paired metrics to a signed manifest, then investigate a bounded sample."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import io
from . import experiment, fleet, investigate, paired_data, view, witness

FILES = ("model.json", "metrics.json", "predictions.jsonl", "controls.json") + tuple(
    f"data/{split}/{name}"
    for split in paired_data.SIZES
    for name in ("events.jsonl", "truth.jsonl", "can.csv", "v2x.jsonl")
)


def _manifest(root):
    files = {}
    for name in FILES:
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing or linked artifact " + name)
        with path.open("rb") as f:
            files[name] = hashlib.file_digest(f, "sha256").hexdigest()
    return {"schema": "paired-lab-v1", "sha256": files}


def _sample(predictions):
    records = []
    for rec in experiment.sample_records(predictions):
        label = rec["assessment"]["verdict"]
        if label == "unknown":
            vote = {
                "status": "local_only",
                "verdict": None,
                "independent": 0,
                "reason": "local_abstention",
                "synthetic": True,
            }
        else:
            fixture = fleet.SCENARIOS[len(records) % len(fleet.SCENARIOS)]
            vote = fleet.demo(rec["event_id"], label, fixture)
        records.append(dict(rec, fleet=vote))
    return records


def _inspect(records):
    # No file names, key material, labels, fleet fixture selection or credentials on stdin.
    request = io.canonical(investigate.projection(records))
    with TemporaryDirectory(prefix="vt-read-") as work:
        worker = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(Path(investigate.__file__).resolve())],
            input=request,
            capture_output=True,
            check=True,
            timeout=20,
            cwd=work,
            env={},
        )
    report = json.loads(worker.stdout)
    if report.get("limit") != 10:
        raise ValueError("unexpected investigation budget")
    investigate.verify(records, report)
    planned = [r["event_id"] for r in experiment.queue_order(records)["timing"][:10]]
    if planned != [c["event_id"] for c in report["cases"]]:
        raise ValueError("case study and investigator disagree on priority")
    return report


def _json(path):
    raw = path.read_bytes()
    value = json.loads(raw)
    if raw not in (io.canonical(value), io.canonical(value) + b"\n"):
        raise ValueError("invalid serialization " + path.name)
    return value


def _verified(root, anchor):
    signed = witness.open_verified(root / "evidence", anchor)
    if not signed or signed[0] != _manifest(root):
        raise ValueError("artifact differs from witnessed manifest")
    if _json(root / "evidence/anchor.json") != anchor:
        raise ValueError("local anchor differs from checkpoint")
    return signed[1:]


def _render(root, anchor, report):
    return view.render(_json(root / "metrics.json"), _json(root / "controls.json"), anchor, report)


def verify(root, checkpoint, *, replay=False):
    """Recheck all receipts, records, input files, output files and derived views."""
    root = Path(root)
    checkpoint = Path(checkpoint)
    if checkpoint.resolve().is_relative_to(root.resolve()) or checkpoint.samefile(
        root / "evidence/anchor.json"
    ):
        raise ValueError("use a separately retained checkpoint outside the run")
    anchor = _json(checkpoint)
    records = _verified(root, anchor)
    report = _json(root / "investigation.json")
    if report.get("limit") != 10:
        raise ValueError("unexpected investigation budget")
    investigate.verify(records, report)
    if (root / "index.html").read_bytes() != _render(root, anchor, report):
        raise ValueError("dashboard differs from verified evidence")
    if replay:
        # Re-run with fresh simulator identities and no new signing service.
        settings = _json(root / "metrics.json")
        if type(settings["seed"]) is not int or type(settings["quick"]) is not bool:
            raise ValueError("invalid simulation settings")
        with TemporaryDirectory(prefix="vt-replay-") as tmp:
            fresh = Path(tmp)
            _, predictions = experiment.experiment(fresh, settings["seed"], settings["quick"])
            io.write_json(fresh / "controls.json", fleet.run_study())
            if _manifest(fresh) != _manifest(root) or io.canonical(
                _sample(predictions)
            ) != io.canonical(records):
                raise ValueError("regenerated experiment differs from verified files")
    return dict(receipts=anchor["count"], artifacts=len(FILES), replayed=replay, **report["stats"])


def run(root, seed=51, quick=False):
    root = Path(root)
    checkpoint = root.with_name(root.name + ".checkpoint.json")
    if checkpoint.exists() or checkpoint.is_symlink():
        raise FileExistsError("choose a fresh name for the output and checkpoint")
    root.mkdir(parents=True, exist_ok=False)
    _, predictions = experiment.experiment(root, seed, quick)
    io.write_json(root / "controls.json", fleet.run_study())
    signed = [_manifest(root)] + _sample(predictions)
    anchor = witness.seal(root / "evidence", signed)["anchor"]
    with checkpoint.open("xb") as f:
        f.write(io.canonical(anchor) + b"\n")
    records = _verified(root, anchor)
    report = _inspect(records)
    io.write_json(root / "investigation.json", report)
    (root / "index.html").write_bytes(_render(root, anchor, report))
    return verify(root, checkpoint)
