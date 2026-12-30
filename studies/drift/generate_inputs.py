"""Optional recreation of fresh inputs with the inherited generator and SUMO 1.26.0."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "checkpoint"))
from generate_drives import one, lanes, generate, verify

FRESH = {"sumo_new": ("standard", 654000, 200),
         "stops_new": ("stop_start", 656000, 100)}


def generate_fresh(dest, workers):
    verify()
    generate.verify()
    if not 1 <= workers <= 12:
        raise ValueError("Choose 1 to 12 workers")
    dest.mkdir(exist_ok=False, parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        version = generate.traffic.sim("sumo", tmp, ["--version"])[0].splitlines()[0]
        if not version.endswith("1.26.0"):
            raise ValueError(version)
        highway = lanes.network(tmp / "highway")
        with ProcessPoolExecutor(workers) as pool:
            for label, (batch, start, count) in FRESH.items():
                folder = dest / label
                folder.mkdir()
                tasks = [(highway, batch, seed) for seed in range(start, start+count)]
                for i, (seed, data) in enumerate(pool.map(one, tasks), 1):
                    assert seed == start+i-1
                    (folder / f"{seed}.json.gz").write_bytes(
                        gzip.compress(data, compresslevel=4, mtime=0))
                    if i % 25 == 0:
                        print(label, i, "of", count, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest", type=Path)
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    generate_fresh(args.dest, args.jobs)
