"""Rebuild the simulated cohorts from source, then verify the published aggregate tables."""
import argparse
import os
from pathlib import Path
import sys,subprocess,shutil
ROOT=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('destination',type=Path,help='New empty working location outside this checkout')
    p.add_argument('--jobs',type=int,default=4,choices=range(1,13))
    p.add_argument('--motion',type=Path,help='Optional local folder containing the two VeReMi NextGen archives')
    args=p.parse_args()
    out=args.destination.resolve()
    if out.is_relative_to(ROOT.parent.parent):raise ValueError('Choose a new directory outside this repository')
    out.mkdir(exist_ok=False,parents=True)
    for path in ROOT.glob('*.py'):shutil.copyfile(path,out/path.name)
    for name in ['rebuild','prior']:
        shutil.copytree(ROOT/name,out/name,ignore=shutil.ignore_patterns('__pycache__'))
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    def invoke(script,*argv):
        subprocess.run([sys.executable,'-B',script,*argv],cwd=out,check=True,env=env)
    def compare(name):
        for paper in sorted((ROOT/name).iterdir()):
            if paper.is_file():
                if paper.read_bytes()!=(out/name/paper.name).read_bytes():
                    raise AssertionError('Inspect differences in '+paper.name)
                print('Matched',paper.name,flush=True)
    for folder,script,extras in (('data','generate.py',()),('confirmation','confirm_generate.py',()),
                                 ('historical','confirm_generate.py',('--historical',))):
        print('Generating',folder,flush=True)
        invoke(script,ROOT.parent,'rebuild','raw_'+folder,folder,'--jobs',str(args.jobs),*extras)
    for script in ('run.py','proofs.py','validate_lp.py','reset.py'):
        invoke(script,'results')
    compare('results')
    if args.motion:
        (out/'public_motion').mkdir()
        invoke('transfer.py',args.motion.resolve(),'public_motion')
        compare('public_motion')
    print('All requested aggregate comparisons verified. Generated trajectories are in',out)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep Python assertions enabled')
    main()
