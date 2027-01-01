"""Replay the frozen results without overwriting any supplied file."""
from pathlib import Path
import sys
import os
import csv
import subprocess
import argparse
import math

LAB=Path(__file__).resolve().parent
BASE=LAB.parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dest',type=Path)
    p.add_argument('--inputs',type=Path,default=BASE/'inputs')
    p.add_argument('--public',type=Path,help='Also use the five previously downloaded publisher archives')
    args=p.parse_args()
    out=args.dest.resolve()
    out.mkdir(parents=True,exist_ok=False)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1')
    def run(name,*argv):
        print('Running',name,flush=True)
        subprocess.run([sys.executable,'-B',str(LAB/(name+'.py')),*map(str,argv)],check=True)
    run('test_upgrade')
    run('speed_study',args.inputs/'initial',out)
    run('repeat',args.inputs/'repeat',out)
    run('review_evidence',args.inputs/'repeat',out/'evidence.csv')
    run('sensor_stress',args.inputs/'initial',out/'stress.csv')
    if args.public:
        for name,file in [('can_study','can'),('can_check','can_check'),('can_pairs','pairs'),
                          ('can_cadence','cadence'),('transfer_motion','transfer'),('v2x_study','v2x'),
                          ('v2x_history','v2x_history'),('v2x_blend','v2x_blend'),('v2x_joint','v2x_joint')]:
            run(name,args.public,out/(file+'.csv'))
        run('verify_results',out)
    def equal(a,b):
        if a==b:
            return True
        try:
            return math.isclose(float(a),float(b),abs_tol=1.e-10,rel_tol=1.e-10)
        except ValueError:
            return False
    files=sorted(out.glob('*.csv'))
    assert len(files)==(15 if args.public else 6)
    for f in files:
        with f.open(newline='') as test,(LAB/'results'/f.name).open(newline='') as original:
            for n,(a,b) in enumerate(zip(csv.reader(test),csv.reader(original),strict=True),1):
                assert all(equal(i,j) for i,j in zip(a,b,strict=True)),(f.name,n,a,b)
    print('Replay matched',len(files),'result files')


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Enable assertions')
    main()
