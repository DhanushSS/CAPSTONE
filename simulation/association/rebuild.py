"""Regenerate all three batches in a fresh directory. Never replace the archive."""
import argparse,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def run(dest,jobs):
    from generate import generate
    import score_position,measure,parallel,fresh,lanes
    dest.mkdir(parents=True,exist_ok=False)
    for folder,variant in [('results','main'),('parallel_results','parallel'),('fresh_results','fresh')]:
        cache=dest/(variant+'_inputs')
        data=dest/folder
        if variant=='main':
            generate(cache,jobs)
            score_position.run(cache,data,jobs)
            measure.summarize(data)
        else:
            lanes.generate_parallel(cache,jobs,final=variant=='fresh')
            (fresh if variant=='fresh' else parallel).run(cache,data,jobs)
        def hashes(path):
            return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in path.iterdir() if p.is_file()}
        a=hashes(ROOT/folder);b=hashes(data)
        if a!=b:raise ValueError('Differences in '+folder+' '+str([k for k in set(a)|set(b) if a.get(k)!=b.get(k)]))
        print(folder,'reproduced',len(a),'files',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('target',type=Path);p.add_argument('--jobs',type=int,choices=range(1,13),default=6)
    args=p.parse_args()
    run(args.target.resolve(),args.jobs)
