"""Controlled interventions and frozen input records. Detectors never see the draws."""
import csv,gzip,json,random
from pathlib import Path
import numpy as np
from drift import AMP,INF,auxiliary

ROOT=Path(__file__).resolve().parent
CASES=('joint','nominal','twice','plus_one','both_fixed','triangle','step','large_aux','large_ref','common')
VALID=CASES[:6]
DESIGN=(('sumo',710000,200),('stops',712000,200),('close',714000,100))


def read(base='data'):
    root=ROOT/base
    with gzip.open(root/'drives.jsonl.gz','rt') as f:
        rows=[json.loads(line) for line in f]
    with gzip.open(root/'truth.csv.gz','rt') as f:
        truth={(int(r['seed']),int(r['second'])):int(r['target_um_s']) for r in csv.DictReader(f)}
    assert len(truth)==120*len(rows)
    if base=='data':
        assert [r[0] for r in rows]==[s+i for _,s,n in DESIGN for i in range(n)]
        assert len(set(r[1] for r in rows))==500
    else:
        assert [r[0] for r in rows]==[base+i for base in [690000,692000] for i in range(100)]
    speed=np.array([[truth[r[0],j] for j in range(1,121)] for r in rows])
    return rows,speed


def jumps(seed,size):
    rng=random.Random(f'vt-many/ref/{seed}')
    for k in range(size):
        l,r=sorted(rng.sample(range(1,50),2))
        a,b,c=[rng.randint(-AMP,AMP) for _ in range(3)]
        yield [a]*l+[b]*(r-l)+[c]*(50-r)


def aux_shift(seed,n,scenario):
    x=random.Random(f'vt-many/bias/{seed}').randint(-AMP,AMP)
    if scenario in ('joint',):return [x]*n
    if scenario in ('plus_one','both_fixed'):return [AMP]*n
    if scenario in ('large_aux','common'):return [1500000]*n
    if scenario=='triangle':return [AMP-50000*abs((t%80)-40) for t in range(n)]
    if scenario=='step':return [800000 if t<n//2 else -800000 for t in range(n)]
    if scenario not in CASES:raise ValueError(scenario)
    return [0]*n


def change(row,scenario):
    seed,_,_,reports,aux,*_=row
    old=random.Random(f'vt-position-v1/{seed}/review-block-glitch')
    shifts=[old.choice((-AMP,AMP)) if old.random()<.01 else 0 for _ in reports]
    if scenario in ('nominal','plus_one'):
        return reports
    if scenario in ('twice','both_fixed'):
        mixed=iter([[400000]*16+[-400000]*17+[400000]*17]*len(reports))
    elif scenario in ('large_ref','common'):
        mixed=iter([[1500000]*50]*len(reports))
    else:
        mixed=jumps(seed,len(reports))
    return [[(s,t,z-base+effect[s-1]) for s,t,z in block]
            for block,base,effect in zip(reports,shifts,mixed,strict=True)]


def observations(rows,case):
    refs=[change(r,case) for r in rows]
    raw=auxiliary([r[4] for r in rows])
    off=np.array([aux_shift(r[0],len(r[4]),case) for r in rows],dtype=np.int64)
    return refs,np.where(raw==INF,INF,raw+off),raw


def schedule(rows,mode):
    seq=[r[6][0 if mode=='long' else 1] for r in rows]
    eligible=np.array([[s[3]=='unknown' for s in o] for o in seq])
    shared=np.array([[s[4]=='shared' for s in o] for o in seq])
    old=np.array([[s[3]!=s[4] and s[3]!='unknown' for s in o] for o in seq])
    return seq,eligible,shared,old
