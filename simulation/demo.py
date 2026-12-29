"""VerdictTrace Review 1 command line. Python 3.10+."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import webbrowser
from verdicttrace import __version__
from verdicttrace import ghosttrace, pipeline, report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Replay a synthetic braking trial or verify an existing receipt.")
    parser.add_argument("--version", action="version", version="VerdictTrace " + __version__)
    parser.add_argument("--out", type=Path, help="new folder (default runs/<timestamp>)")
    parser.add_argument("--groups", type=int, default=12, help="1 to 240 simulated drives")
    parser.add_argument("--seed", type=int, default=51)
    parser.add_argument("--signed", action="store_true", help="sign with an ephemeral Ed25519 witness key")
    parser.add_argument("--no-copies", action="store_true", help="retain commitments without witness payloads")
    parser.add_argument("--open", action="store_true", help="open the offline replay after success")
    parser.add_argument("--verify", type=Path, help="verify a previous run instead of generating one")
    parser.add_argument("--pin", help="independently saved SHA-256 receipt digest")
    parser.add_argument("--public-key", help="independently saved Ed25519 public key, hex")
    args = parser.parse_args(argv)
    if (args.signed or args.public_key) and not has_signing():
        parser.error("Install requirements-signed.txt for Ed25519, or use the standard receipt pin.")
    if args.verify:
        if not (args.pin or args.public_key):
            parser.error("Supply an independent --pin or --public-key from the original run.")
        audit = ghosttrace.verify(args.verify, pin=args.pin, public_key=args.public_key)
        warnings = [r for r in audit.pop("records", [])
                    if r["status"] != "verified" or r["replica"] == "mismatch"]
        print(json.dumps(dict(audit, exceptions=warnings), indent=2))
        return 0 if audit["ok"] else 1
    if args.pin or args.public_key:
        parser.error("--pin and --public-key apply to --verify only")
    out = args.out or Path("runs")/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        rows, stats, anchor = pipeline.run(out, groups=args.groups, seed=args.seed,
                                         signed=args.signed, retain=not args.no_copies)
        html = out/"replay.html"
        report.build(html, rows, stats, anchor)
    except FileExistsError:
        parser.error("Output already exists. Choose a new --out path to preserve evidence.")
    except (OSError, ValueError) as e:
        parser.error(str(e))
    print(f"VerdictTrace | {len(rows)} synthetic events in {args.groups} related groups | seed {args.seed}")
    print("Policy        Valid blocked    Malicious blocked   Hypotheses     Unknown delivery")
    for method, r in stats.items():
        def frac(label):
            return f'{r[label]["blocked"]}/{r[label]["n"]}'
        print(f'{method:<14}{frac("valid"):<17}{frac("malicious"):<20}'
              f'{r["answers"]}/{r["total"]:<13}{r["outcomes"].get("unknown",0)}')
    print("Verified event records:",len(rows))
    print("Keep this receipt pin separately:",anchor["pin"])
    if anchor["public_key"]:
        print("Keep this witness public key separately:",anchor["public_key"])
    print("Offline replay:",html.resolve())
    if args.open:
        webbrowser.open(html.resolve().as_uri())
    return 0


def has_signing():
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    sys.exit(main())
