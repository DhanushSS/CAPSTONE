"""Run on the computer under test. A local receipt does not establish the host's identity."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent.parent
EXPECTED="2d3787e01f59870422c4395fe7bc20f0296458cbb6b71c76e1571a861f8c1060"


def run(*args):
    p=subprocess.run([sys.executable,*map(str,args)],cwd=ROOT,text=True,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if p.returncode:
        raise SystemExit(p.stdout)
    return p.stdout


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,required=True)
    opts=ap.parse_args()
    if opts.out.exists():
        ap.error("select a new output name")
    try:
        import cryptography
    except ImportError:
        ap.error("install requirements-signed.txt in a virtual environment and use its Python")
    print("Checking the example and rebuilding a second run locally.",flush=True)
    run("verdicttrace_lab.py","--verify-example")
    with TemporaryDirectory() as tmp:
        directory=Path(tmp)/"rerun"
        metadata=run("verdicttrace_lab.py","--run","--out",directory)
        pin,=[line.split() for line in metadata.splitlines() if line.startswith("--pin ")]
        run("verdicttrace_lab.py","--verify",directory,*pin)
        prediction=hashlib.sha256((directory/"windows.csv").read_bytes()).hexdigest()
        if prediction!=EXPECTED:
            sys.exit("recomputed prediction digest differs")
        saved=json.loads((ROOT/"simulation_reference"/"anchor.json").read_bytes())
        if pin[1]==saved["key"]:
            sys.exit("new identity was expected")
        profile=json.loads((directory/"summary.json").read_bytes())["profile"]
        result=dict(example_replay=True,new_run_replay=True,fresh_public_key=pin[1],
                    python=platform.python_version(),system=platform.system(),arch=platform.machine(),
                    cryptography=cryptography.__version__,csv_sha256=prediction,
                    compute_seconds=profile["computation_wall_s"],
                    utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        with opts.out.open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=2)
        print("Both replays passed. Verified the original 9,600 predictions.",opts.out)
        print("Record separately where the run took place. This file does not prove it was another computer.")


if __name__=="__main__":
    main()
