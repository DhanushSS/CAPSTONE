"""Verified, two-step case review. Inference is optional, offline and advisory."""

import argparse
import hashlib
import json
import os
import selectors
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import io
from . import investigate, pipeline, second_witness, witness

LOCK = json.loads(Path(__file__).with_name("qwen-lock.json").read_text())
TOPICS = {"A": "Receiver", "B": "Layer observations", "C": "Fleet reports"}
LOOKUPS = {
    "A": ("tick_ms", "assessment/verdict", "delivery/observed"),
    "B": ("tick_ms", "assessment/verdict", "signals/can", "signals/v2x"),
    "C": ("assessment/verdict", "fleet/status", "fleet/verdict", "fleet/independent"),
}
QUESTIONS = {
    "A": [
        "Which receiver record confirms the outcome for this window?",
        "Does the receiver timestamp match the original notification?",
        "Can a separate observer confirm what reached the receiver?",
    ],
    "B": [
        "Do the CAN and V2X readings describe the same vehicle and time window?",
        "Could a sensor fault account for the observed scores?",
        "Which original measurements support the layer scores?",
    ],
    "C": [
        "Which reports came from independent sources?",
        "Can the registered sources corroborate the local assessment?",
        "Do the signed peer reports concern the same event?",
    ],
}


def _digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def validate_model(folder):
    if (
        folder.is_symlink()
        or not folder.is_dir()
        or {p.name for p in folder.iterdir()} != set(LOCK["files"])
    ):
        raise ValueError("expected a dedicated folder with exactly the pinned files")
    for name, digest in LOCK["files"].items():
        path = folder / name
        if path.is_symlink() or not path.is_file() or _digest(path) != digest:
            raise ValueError("model file differs from pin: " + name)


def fetch_model(folder):
    """Explicit opt-in download of publicly available local model weights, excluding code."""
    import shutil
    from urllib.request import urlopen

    folder.mkdir(parents=True, exist_ok=False)
    for filename, target in LOCK["files"].items():
        url = (
            "https://huggingface.co/"
            + LOCK["model"]
            + "/resolve/"
            + LOCK["revision"]
            + "/"
            + filename
        )
        path = folder / filename
        with urlopen(url, timeout=120) as resp, path.open("xb") as f:
            shutil.copyfileobj(resp, f)
        if _digest(path) != target:
            raise ValueError("unexpected model file " + filename)
    validate_model(folder)


@contextmanager
def worker(folder, python):
    validate_model(folder)
    program = Path(__file__).with_name("brief_worker.py").resolve()
    with TemporaryDirectory(prefix="vt-model-") as work:
        env = {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "HOME": work,
            "TMPDIR": work,
            "PATH": "/usr/bin:/bin",
        }
        with (
            subprocess.Popen(
                [os.path.abspath(python), "-IB", str(program), str(folder.resolve())],
                cwd=work,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as proc,
            selectors.DefaultSelector() as sel,
        ):
            sel.register(proc.stdout, selectors.EVENT_READ)

            def ask(payload):
                proc.stdin.write(io.canonical(payload) + b"\n")
                proc.stdin.flush()
                if not sel.select(45):
                    raise TimeoutError("local model response timed out")
                raw = proc.stdout.readline(512)
                if not raw or not raw.endswith(b"\n"):
                    raise RuntimeError(
                        "local worker unavailable, use the verified reference report"
                    )
                return json.loads(raw)

            try:
                yield ask
            finally:
                proc.stdin.close()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def _context(case):
    if len(case["timeline"]) != 1:
        raise ValueError("this reviewer expects one frozen assessment per event")
    refs = case["timeline"][0]["refs"]

    def read(path):
        return case["citations"][refs[path] - 1]["value"]

    facts = {
        "delivery": read("delivery/observed"),
        "verdict": read("assessment/verdict"),
        "fleet": read("fleet/status"),
        "conflict": bool(case["conflicts"]),
        "missing_signal": any(read("signals/" + side) is None for side in ("can", "v2x")),
    }
    # Only observable categories are sent. The model never sees answer keys or free text.
    if facts["delivery"] in ("unknown", "late", "lost"):
        required = "A"
    elif facts["missing_signal"] or facts["verdict"] == "unknown":
        required = "B"
    elif facts["conflict"] or facts["fleet"] != "corroborated":
        required = "C"
    else:
        required = None
    return refs, facts, required


def route(case, ask):
    refs, facts, required = _context(case)
    proposed = ask({"kind": "route", "facts": facts, "choices": list(TOPICS)})
    if type(proposed) is not str or proposed not in TOPICS:
        raise ValueError("unexpected retrieval request")
    topic = required or proposed
    selected = [case["citations"][refs[p] - 1] for p in LOOKUPS[topic]]
    fields = {k: c["value"] for k, c in zip(LOOKUPS[topic], selected, strict=True)}
    question = ask({"kind": "question", "facts": fields, "choices": list(QUESTIONS[topic])})
    if question not in QUESTIONS[topic]:
        raise ValueError("unverified model text cannot enter the brief")
    return {
        "event_id": case["event_id"],
        "priority": case["priority"],
        "proposed": proposed,
        "required": required,
        "route": topic,
        "lookup": TOPICS[topic],
        "overridden": topic != proposed,
        "question": question,
        "evidence": selected,
        "summary": case["summary"],
        "citations": case["citations"],
    }


def review(records, ask):
    checked = investigate.run(records, limit=len(records))
    investigate.verify(records, checked)
    cases = [route(case, ask) for case in checked["cases"]]
    return {
        "advisory": True,
        "model": LOCK["model"],
        "revision": LOCK["revision"],
        "verified_records": len(records),
        "cases": cases,
        "required_checks": sum(c["required"] is not None for c in cases),
        "overrides": sum(c["overridden"] for c in cases),
        "cited_fields": sum(len(c["evidence"]) for c in cases),
    }


def validate(records, report):
    """Check all decisions, field references and allowable wording without reloading the model."""
    choices = (s for c in report["cases"] for s in (c["proposed"], c["question"]))
    try:
        expected = review(records, lambda _: next(choices))
    except StopIteration as e:
        raise ValueError("incomplete report") from e
    if io.canonical(report) != io.canonical(expected):
        raise ValueError("case review differs from the verified records")


def verified_records(run, checkpoint, second, anchor):
    comparison = second_witness.verify(run, second, checkpoint, anchor)
    original = pipeline._json(checkpoint)
    if comparison["source_tip"] != original["tip"]:
        raise ValueError("source checkpoint changed")
    return witness.open_verified(run / "evidence", original)[1:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch").add_argument("model", type=Path)
    for name in ("run", "verify"):
        cmd = sub.add_parser(name)
        for field in ("sample", "checkpoint", "second", "anchor", "report"):
            cmd.add_argument(field, type=Path)
        if name == "run":
            cmd.add_argument("--model", required=True, type=Path)
            cmd.add_argument("--python", default=sys.executable)
    args = parser.parse_args()
    if args.command == "fetch":
        fetch_model(args.model)
        return
    params = args.sample, args.checkpoint, args.second, args.anchor
    records = verified_records(*params)
    if args.command == "run":
        second_witness._separate(*params, args.report, args.model)
        if args.report.exists():
            raise FileExistsError("supply a new report path")
        with worker(args.model, args.python) as ask:
            result = review(records, ask)
        validate(verified_records(*params), result)
        with args.report.open("xb") as f:
            f.write(io.canonical(result) + b"\n")
    report = pipeline._json(args.report)
    validate(records, report)
    print(
        dict(
            cases=len(report["cases"]),
            **{k: report[k] for k in ("model", "required_checks", "overrides", "cited_fields")},
        )
    )


if __name__ == "__main__":
    main()
