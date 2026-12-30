"""Use the existing simulator with separate seeds and a modified speed-limit profile."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import gzip
import sys
import tempfile
ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'simulator'/'association'))
import generate
import lanes
BATCH = {'standard':642000,'braking':644000,'archive':638000}


def build(path, step):
    net = lanes.network(path)
    if step:
        doc = generate.ET.parse(net)
        for p in 'ab':
            for i in range(14):
                lane = doc.find(f"edge[@id='{p}e{i}']/lane")
                assert lane is not None
                lane.set('speed', '14.00' if i%2 else '30.00')
        doc.write(net, encoding='utf-8', xml_declaration=True)
    return net


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('dest',type=Path)
    arg.add_argument('--jobs',type=int,choices=range(1,13),default=5)
    arg.add_argument('--batch',choices=tuple(BATCH)+('both',),default='both')
    opts = arg.parse_args()
    generate.verify()
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        assert generate.traffic.sim('sumo',work,['--version'])[0].splitlines()[0].endswith('1.26.0')
        todo = ['standard','braking'] if opts.batch == 'both' else [opts.batch]
        networks = {batch:build(work/batch, batch=='braking') for batch in todo}
        with ProcessPoolExecutor(max_workers=opts.jobs) as pool:
            for batch in todo:
                dst = opts.dest.resolve()/batch
                dst.mkdir(exist_ok=False,parents=True)
                start = BATCH[batch]
                jobs = [(networks[batch],'express','parallel',s,dst) for s in range(start,start+300)]
                for j,seed in enumerate(pool.map(generate.one,jobs),1):
                    assert start+j-1 == seed
                    if j%50==0:print(batch,j,'of 300 simulated',flush=True)
                cache = ROOT/'data'/batch
                if cache.is_dir() and cache!=dst:
                    for s in range(start,start+300):
                        name = f'{s}.json.gz'
                        assert gzip.decompress((dst/name).read_bytes())==gzip.decompress((cache/name).read_bytes())
                    print(batch,'regenerated inputs match',flush=True)


if __name__ == '__main__':
    main()
