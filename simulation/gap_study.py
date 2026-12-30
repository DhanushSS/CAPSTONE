"""Reproduce the local-history study without changing the VerdictTrace 6.1.1 gate."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import webbrowser

from simulate import EXAMPLE, EXAMPLE_KEYS
from verdicttrace.io import canonical
from verdicttrace.sim import history_study as study, history_view as view

HOME = Path(__file__).resolve().parent
REFERENCE = HOME / "history_reference"
# Reproducibility anchors for this distribution, independent of the run directory.
PIN = "bc2307f4c06983ebeef8c6c42528b4915e579e360a2667e8e0dea773edb65e3e"
KEY = "d436c64f83ca1b7d0992b1e97549552e3fa4436f24ece36c51ec6bc1ac2a72d8"


def verify_reference():
    cfg = study.design()
    report, rows = study.verify(REFERENCE, PIN, KEY, required=cfg)
    old = study.recheck(EXAMPLE, **EXAMPLE_KEYS[0])
    if canonical(old) + b"\n" != (REFERENCE/"historical.json").read_bytes():
        raise ValueError("historical check changed")
    if (REFERENCE/"anchor.json").read_bytes() != canonical(dict(pin=PIN, public_key=KEY))+b"\n":
        raise ValueError("unexpected anchor metadata")
    if view.render(report, rows, old) != (REFERENCE/"history.html").read_bytes():
        raise ValueError("offline inspector differs from verified results")
    return report


def display(report):
    for seed, run in zip(report["config"]["seeds"], report["runs"], strict=True):
        print(f"\nSeed {seed} • {run['n']:,} simulated cases")
        print("Policy       Valid stops   Misleading   Faults   Unknown   Review")
        for name in study.METHODS:
            m = run["overall"][name]
            numbers = [m[k]["blocked"] for k in study.LABELS]
            other = [sum(v[k] for v in m.values()) for k in ("unknown", "review")]
            print(f"{name:12s}{numbers[0]:12,}{numbers[1]:13,}{numbers[2]:9,}"
                  f"{other[0]:10,}{other[1]:9,}")
    print("All study criteria met" if report["decision"]["meets_criteria"]
          else "Adoption criteria unmet or incomplete. Original gate unchanged.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify-example", action="store_true", help="check the signed study and its display")
    mode.add_argument("--show", action="store_true", help="open saved offline results")
    mode.add_argument("--verify", type=Path, help="recompute a custom run with a separate receipt pin")
    mode.add_argument("--inspect", metavar="ID", help="reconstruct one first-seed case by ID")
    parser.add_argument("--pin", help="receipt digest for custom verification")
    parser.add_argument("--key", help="optional public key for custom verification")
    parser.add_argument("--groups", type=int, help="drive groups per seed, 1 to 120")
    parser.add_argument("--seed", type=int, help="use only this one seed for a new run")
    parser.add_argument("--out", type=Path, help="choose a fresh output directory")
    parser.add_argument("--signed", action="store_true", help="sign new receipts with the optional package")
    parser.add_argument("--open", action="store_true", help="open the new offline report")
    args = parser.parse_args(argv)
    if (args.verify_example or args.show or args.verify or args.inspect is not None) and (
            args.seed is not None or args.groups is not None or args.out or args.signed or args.open):
        parser.error("separate verification or inspection from a new run")
    if args.verify and not args.pin:
        parser.error("--verify needs a separately retained --pin")
    if not args.verify and (args.pin is not None or args.key is not None):
        parser.error("--pin and --key are for --verify")
    try:
        if args.show:
            page = (REFERENCE/"history.html").resolve(strict=True)
            print("Opening the saved display without verification", page)
            webbrowser.open(page.as_uri())
            return 0
        if args.inspect is not None:
            print(json.dumps(view.find(study.design(), args.inspect), indent=2))
            return 0
        if args.verify_example:
            report = verify_reference()
            print("Signed study, historical replay, group digests, counts, CSV and display verified.")
        elif args.verify:
            report, rows = study.verify(args.verify, args.pin, args.key)
            if view.render(report, rows) != (args.verify/"history.html").read_bytes():
                raise ValueError("custom report display changed")
            print("Verified the replay and display with", "pin and signature." if args.key else "pin only.")
        else:
            opts = {}
            if args.groups is not None:
                opts["groups"] = args.groups
            if args.seed is not None:
                opts["seeds"] = [args.seed]
            out = args.out or HOME/"runs"/datetime.now().strftime("history-%Y%m%d-%H%M%S-%f")
            cfg = study.design(**opts)
            report, rows, anchor = study.run(out, cfg, signed=args.signed)
            page = (out/"history.html").resolve()
            page.write_bytes(view.render(report, rows))
            print("Save these values independently of the run.")
            print("--pin", anchor["pin"])
            if anchor["public_key"]:
                print("--key", anchor["public_key"])
            print("Offline inspector", page)
            if args.open:
                webbrowser.open(page.as_uri())
        display(report)
        return 0
    except ImportError as exc:
        print("Signature verification requires requirements-signed.txt.", exc, file=sys.stderr)
    except (ValueError, OSError, KeyError, IndexError, TypeError, AssertionError) as exc:
        print("Study stopped.", exc, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
