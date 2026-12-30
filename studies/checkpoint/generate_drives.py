"""Recreate the two motion sets using a common telemetry generator."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'previous'))
from new_drives import generate,lanes
from experiment import check_motion,verify
from checkpoint import INC

BATCH={'standard':(648000,300),'stop_start':(650000,200)}


def separate(seed):
    """Straight parallel point masses. Piecewise acceleration and full stops."""
    g=random.Random(f'vt-independent-stop-start/{seed}')
    x=[g.randint(0,12_000_000) for _ in range(2)]
    v=[g.randint(80_000,210_000)*100 for _ in range(2)]
    trace=[(0,v[0]/1e6,0.,v[1]/1e6,0.)]
    positions=[list(x)]
    desired=v.copy()
    end=[0,0]
    mode=[0,0]
    change=[0,0]
    for k in range(1,1201):
        values=[]
        for j in range(2):
            if k>end[j]:
                if mode[j]==0:
                    desired[j]=0
                    change[j]=g.randint(16000,39500)*10
                    # Ensure a complete stop and a variable hold.
                    end[j]=k+(v[j]+change[j]-1)//change[j]+g.randint(15,60)
                elif mode[j]==1:
                    desired[j]=g.randint(120000,275000)*100
                    change[j]=g.randint(13000,24500)*10
                    end[j]=k+g.randint(85,170)
                else:
                    desired[j]=g.randint(65000,185000)*100
                    change[j]=g.randint(8500,20500)*10
                    end[j]=k+g.randint(35,105)
                mode[j]=(mode[j]+1)%3
            delta=max(-change[j],min(change[j],desired[j]-v[j]))
            v[j]+=delta
            x[j]+=v[j]//10
            values.extend((v[j]/1e6,delta/1e5))
        trace.append((k,*values))
        positions.append(list(x))
    return trace,positions


def one(args):
    net,batch,seed=args
    if batch=='standard':
        trace,x=generate.motion(net,'express','parallel',seed)
    else:
        trace,x=separate(seed)
    events,records=generate.old.one(('express',seed,trace))
    base={k:[] for k in ('busy','clear')}
    for row in records:
        r=dict(zip(generate.old.OUTPUT,row,strict=True))
        assert r['second']==1+len(base[r['profile']])
        base[r['profile']].append((r['review'],r['truth']))
    cache=dict(road='express',pair='parallel',seed=seed,base=base,positions=x,
               speeds=[[round(t[1]*1e6),round(t[3]*1e6)] for t in trace],
               events=[[e[i] for i in (4,5,7,8,10,11,16,19)] for e in events],
               motion_sha=hashlib.sha256(repr(trace).encode()).hexdigest())
    check_motion(cache)
    v=cache['speeds']
    assert max(abs(a[j]-b[j]) for a,b in zip(v,v[1:]) for j in (0,1))<=INC,seed
    assert all(len(z)==120 for z in base.values())
    return seed,json.dumps(cache,separators=(',',':')).encode()


def main():
    verify()
    generate.verify()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dest',type=Path)
    p.add_argument('--jobs',type=int,default=5,choices=range(1,13))
    p.add_argument('--batch',choices=list(BATCH)+['all'],default='all')
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp, ProcessPoolExecutor(max_workers=a.jobs) as pool:
        w=Path(tmp)
        assert generate.traffic.sim('sumo',w,['--version'])[0].splitlines()[0].endswith('1.26.0')
        net=lanes.network(w/'highway')
        for b,(start,num) in BATCH.items():
            if a.batch not in (b,'all'):
                continue
            out=a.dest/b
            out.mkdir(exist_ok=False,parents=True)
            jobs=[(net,b,i) for i in range(start,start+num)]
            for i,(seed,raw) in enumerate(pool.map(one,jobs),1):
                f=out/f'{seed}.json.gz'
                f.write_bytes(gzip.compress(raw,compresslevel=4,mtime=0))
                old=ROOT/'data'/b/f.name
                if old.exists() and old.resolve()!=f.resolve():
                    assert raw==gzip.decompress(old.read_bytes())
                if i%50==0:
                    print(b,i,'of',num,flush=True)


if __name__=='__main__':
    main()
