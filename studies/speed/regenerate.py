"""Optional input regeneration using the earlier simulation package and SUMO."""
from pathlib import Path
import argparse
import sys
import tempfile
import gzip
import json
import hashlib
from concurrent.futures import ProcessPoolExecutor


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('simulation', type=Path, help='Path to extracted VerdictTrace_Simulation')
    p.add_argument('output', type=Path, help='New path to write input files')
    p.add_argument('--batch', choices=['old', 'new'], default='new')
    p.add_argument('--jobs', type=int, choices=range(1, 13), default=5)
    a = p.parse_args()
    sys.path.insert(0, str(a.simulation.resolve() / 'association'))
    import generate
    import lanes
    generate.verify()
    out = a.output.resolve()
    out.mkdir(exist_ok=False, parents=True)
    first = 638000 if a.batch == 'new' else 630000
    with tempfile.TemporaryDirectory() as t:
        ver = generate.traffic.sim('sumo', Path(t), ['--version'])[0].splitlines()[0]
        assert ver.endswith('1.26.0')
        net = lanes.network(Path(t) / 'network')
        jobs = [(net, 'express', 'parallel', s, out) for s in range(first, first+300)]
        with ProcessPoolExecutor(max_workers=a.jobs) as pool:
            for j, seed in enumerate(pool.map(generate.one, jobs), 1):
                assert seed == first+j-1
                if j % 50 == 0:
                    print(j, 'of 300 drives generated', flush=True)
    cache = Path(__file__).resolve().parent / 'data' / a.batch
    if cache.is_dir() and cache != out:
        for file in sorted(out.glob('*.json.gz')):
            if gzip.decompress(file.read_bytes()) != gzip.decompress((cache/file.name).read_bytes()):
                raise ValueError('Input differs for ' + file.name)
        print('Every decompressed input matched the bundled cache.')


if __name__ == '__main__':
    main()
