"""Run or verify VerdictTrace on one computer with no external services."""

import argparse
import json
import sys
import webbrowser
from pathlib import Path
from tempfile import TemporaryDirectory

from verdicttrace import io
from verdicttrace.paired import (
    local_review,
    pipeline,
    second_witness,
    single_review,
    single_study,
    single_view,
    witness,
)


def inspect(root):
    anchors = pipeline._json(root / "witnesses.json")
    records = single_review.checked(root, anchors)
    analysis = single_review.audit(records, pipeline._json(root / "review.json"))
    if io.canonical(analysis["stats"]) != io.canonical(pipeline._json(root / "routing.json")):
        raise ValueError("incorrect routing scores")
    return single_view.payload(root, anchors, records, analysis)


def manifest(root):
    names = ("index.html", "witnesses.json", "review.json", "routing.json")
    if any((root / n).is_symlink() or not (root / n).is_file() for n in names):
        raise ValueError("missing or linked release file")
    return {
        "schema": "single-release-v1",
        "sha256": {n: local_review._digest(root / n) for n in names},
    }


def verify(root, checkpoint, replay=False):
    second_witness._separate(root, checkpoint)
    anchor = second_witness._load(checkpoint)
    if witness.open_verified(root / "seal", anchor) != [manifest(root)] or anchor != witness._read(
        root / "seal/anchor.json"
    ):
        raise ValueError("release manifest changed")
    visible = inspect(root)
    if single_view.render(visible) != (root / "index.html").read_bytes():
        raise ValueError("dashboard mismatch")
    if replay:
        with TemporaryDirectory() as tmp:
            regenerated = Path(tmp) / "replay"
            single_study.run(regenerated)
            if single_review.pathsums(regenerated) != single_review.pathsums(root / "study"):
                raise ValueError("study regeneration mismatch")
    return {
        "signed_cases": len(visible["cases"]),
        "reviewed": visible["stats"]["cases"],
        "model": visible["model"],
        "replayed": replay,
    }


def publish(root, checkpoint):
    second_witness._separate(root, checkpoint)
    if checkpoint.exists() or checkpoint.is_symlink():
        raise FileExistsError("choose a fresh detached checkpoint")
    data = inspect(root)
    with (root / "index.html").open("xb") as stream:
        stream.write(single_view.render(data))
    anchor = witness.seal(root / "seal", [manifest(root)])["anchor"]
    with checkpoint.open("xb") as stream:
        stream.write(io.canonical(anchor) + b"\n")
    return verify(root, checkpoint)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="operation", required=True)
    for op in ("run", "verify"):
        sub = commands.add_parser(op)
        sub.add_argument("folder", type=Path)
        sub.add_argument("--open", action="store_true")
        if op == "run":
            sub.add_argument("--model", type=Path)
            sub.add_argument("--python", default=sys.executable, help="Isolated MLX interpreter")
        else:
            sub.add_argument("--checkpoint", type=Path, required=True)
            sub.add_argument("--replay", action="store_true")
    args = cli.parse_args()
    root = args.folder
    if args.operation == "run":
        pin = root.with_name(root.name + ".checkpoint.json")
        if pin.exists() or pin.is_symlink():
            raise FileExistsError("checkpoint exists")
        if args.model:
            local_review.validate_model(args.model)
            second_witness._separate(root, pin, args.model)
        root.mkdir(parents=True, exist_ok=False)
        single_study.run(root / "study")
        single_review.run(root, args.model, args.python)
        result = publish(root, pin)
        print("Keep this checkpoint separately", pin)
    else:
        result = verify(root, args.checkpoint, args.replay)
    print("Verified", json.dumps(result, sort_keys=True))
    if args.open:
        webbrowser.open((root / "index.html").resolve().as_uri())


if __name__ == "__main__":
    main()
