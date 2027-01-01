"""VerdictTrace paired offline development lab."""

import argparse
import json
import subprocess
from pathlib import Path

from verdicttrace.paired import pipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="command", required=True)
    new = cmds.add_parser("run", help="simulate a fresh batch with a local witness")
    new.add_argument("output", type=Path)
    new.add_argument("--seed", type=int, default=51)
    new.add_argument("--quick", action="store_true", help="small smoke test")
    check = cmds.add_parser("verify", help="check artifacts against a retained checkpoint")
    check.add_argument("output", type=Path)
    check.add_argument("--checkpoint", type=Path, required=True)
    check.add_argument(
        "--replay", action="store_true", help="regenerate telemetry, decisions and all scores"
    )
    opts = parser.parse_args()
    try:
        if opts.command == "run":
            result = pipeline.run(opts.output, opts.seed, opts.quick)
            print("Keep an independent copy of", str(opts.output) + ".checkpoint.json")
        else:
            result = pipeline.verify(opts.output, opts.checkpoint, replay=opts.replay)
        print("Verified", json.dumps(result, sort_keys=True))
        print("Offline dashboard", opts.output / "index.html")
    except (
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        parser.exit(1, f"Lab stopped without confirming this run. {exc}\n")


if __name__ == "__main__":
    main()
