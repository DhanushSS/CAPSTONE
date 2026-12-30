"""Verify the offline simulation package from a clean extraction."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from verdicttrace.lab import study
from verdicttrace.io import canonical

ROOT = Path(__file__).resolve().parent


def check(*args):
    print("\nRunning", *args, flush=True)
    subprocess.run(args, cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all",action="store_true",help="also replay the three older signed studies")
    parser.add_argument("--fresh",action="store_true",help="build a fresh run and verify its new checkpoint")
    parser.add_argument("--raw",metavar="CACHE",type=Path,help="also rebuild the separate urban evaluation from four cached ZIPs")
    parser.add_argument("--require-node",action="store_true",help="require Node for the optional offline UI logic tests")
    args = parser.parse_args()
    try:
        import cryptography
    except ImportError:
        parser.error("Install requirements-signed.txt in your virtual environment before running the full check.")
    print("Python",sys.version.split()[0],"• cryptography",cryptography.__version__)
    node = shutil.which("node")
    if args.require_node and not node:
        parser.error("Node was requested and is unavailable")
    py = sys.executable
    check(py,"-m","unittest","discover","-s","tests")
    check(py,"project_status.py")
    check(py,"verdicttrace_lab.py","--verify-example")
    if node:
        for script in ("lab-ui","status-ui","history-ui","simulation-ui"):
            check(node,"tests/"+script+".cjs")
        check(node,"tests/ui-check.cjs","reference/replay.html")
    else:
        print("Node not found. Skipped five JavaScript logic checks.")
    if args.all:
        check(py,"rehearse.py")
        for script in ("simulate.py","gap_study.py","observer_study.py"):
            check(py,script,"--verify-example")
    if args.fresh:
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d)/"new-study"
            checkpoint, summary = study.build(dst)
            study.verify(dst,checkpoint)
            if (dst/"windows.csv").read_bytes()!=(study.REFERENCE/"windows.csv").read_bytes():
                raise ValueError("new run differs from the supplied predictions")
            ref = study.read(study.REFERENCE/"summary.json")
            for k in ("attribution","investigator","delivered","similarity","recovery","decisions"):
                if canonical(summary[k])!=canonical(ref[k]):
                    raise ValueError("fresh result differs for "+k)
            if checkpoint["key"]==study.read(study.REFERENCE/"anchor.json")["key"]:
                raise ValueError("expected fresh signing identity")
            if node:
                check(node,"tests/lab-ui.cjs",str(dst/"lab.html"))
            print("Fresh run verified with a new signing identity and identical prediction table.")
    if args.raw:
        import external_check, urban_pairs
        print("Recomputing the urban benchmark from locally supplied archives.",flush=True)
        if canonical(external_check.run(args.raw.resolve()))!=canonical(study.external()):
            raise ValueError("urban evaluation changed")
        print("Exact match for the urban benchmark.",flush=True)
        if canonical(urban_pairs.run(args.raw.resolve()))!=canonical(study.pair_results()):
            raise ValueError("urban motion replay changed")
        print("Exact match for the seven-pattern hybrid study.")
    else:
        print("Pinned aggregate verified. Raw external archives were outside this check.")
    print("All requested offline checks passed.")


if __name__=="__main__":
    try:
        main()
    except (subprocess.CalledProcessError,ValueError,OSError) as exc:
        sys.exit(f"Verification failed • {exc}")
