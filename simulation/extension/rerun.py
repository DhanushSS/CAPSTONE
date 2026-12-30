"""Reproduce the two studies into scratch and compare all recorded outputs."""
from pathlib import Path
import sys, tempfile, json, gzip, hashlib, argparse
from evaluate import evaluate
from observers import evaluate_observers
from followup import follow
from replay import generate_replay
from inputs import HERE, collect

def same(a,b):
    if a.name.endswith(".json"):
        return json.loads(a.read_bytes())==json.loads(b.read_bytes())
    return gzip.decompress(a.read_bytes())==gzip.decompress(b.read_bytes())

def run():
    if not __debug__:
        raise RuntimeError("Run Python without optimization so validation checks stay enabled")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="preserve a fresh standalone results folder")
    opt=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        cache=Path(tmp)/"cache"
        target=opt.out or Path(tmp)/"recomputed"
        target.mkdir(exist_ok=False,parents=True)
        collect(cache)
        evaluate(cache,target)
        evaluate_observers(target)
        generate_replay(target)
        follow(cache,target)
        reference=HERE/"results"
        if {entry.name for entry in reference.iterdir() if not entry.name.startswith(".")}!={entry.name for entry in target.iterdir()}:
            raise ValueError("output inventory differs")
        diff=[]
        for p in sorted(target.iterdir()):
            if not same(p,reference/p.name):
                diff.append(p.name)
        if diff:
            raise ValueError(f"results differ in {diff}. Compare pinned package and Python versions.")
        print("All",len(list(target.iterdir())),"outputs reproduced. Saved evidence and original gate unchanged.")

if __name__=="__main__":
    run()
