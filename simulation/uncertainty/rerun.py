"""Regenerate in a new directory, audit, and compare both batches against the frozen files."""
from pathlib import Path
import argparse,hashlib
from check import HERE,verify
def main():
    import new_drives,experiment,summarize,timing
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path,help='new output directory')
    p.add_argument('--jobs',type=int,default=4,choices=range(1,13))
    a=p.parse_args()
    a.out.mkdir(exist_ok=False,parents=True)
    small=a.out/'results';large=a.out/'wide'
    small.mkdir();large.mkdir()
    new_drives.generate(small,jobs=a.jobs)
    experiment.run(small)
    summarize.summarize(small)
    new_drives.generate(large,jobs=a.jobs,starts=timing.STARTS,size=60)
    timing.run(large)
    verify(a.out)
    def files(root):
        return {f.relative_to(root):hashlib.sha256(f.read_bytes()).hexdigest()
                for k in ('results','wide') for f in (root/k).iterdir() if f.is_file()}
    expected=files(HERE);observed=files(a.out)
    changed=[str(f) for f in set(expected)|set(observed) if expected.get(f)!=observed.get(f)]
    if changed:raise SystemExit('Files differ: '+', '.join(sorted(changed)))
    print('All',len(expected),'generated files match the archived bytes.')
if __name__=='__main__':main()
