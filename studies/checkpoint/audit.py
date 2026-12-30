"""Literal cross-check of every standard-condition interval and call. No classifier imports."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import itertools
import argparse
import hashlib
import random
import csv
import json
import gzip
import io

ROOT=Path(__file__).resolve().parent
SETS={'standard':(648000,300),'stop_start':(650000,200)}


def direct(samples,targets):
    # Each sample is (time, position in micrometres, speed in micrometres/s).
    # Evaluate every time against every sample. Use no forward/backward passes
    # or cumulative sums. Query the pair constraints on the raw observations.
    if not samples:
        return {k:None for k in targets}
    low={}
    high={}
    for t in range(-2,51):
        low[t]=max([-1000000]+[v-200000-450001*abs(t-i) for i,x,v in samples])
        high[t]=min(v+200000+450001*abs(t-i) for i,x,v in samples)
        if low[t]>high[t]:
            raise ValueError('Velocity mismatch')
    lo=-1000000
    hi=min(1000000,min(high.values()))
    L=list(low.values())
    H=list(high.values())
    for (a,x,_),(b,y,_) in itertools.combinations(sorted(samples),2):
        if a==b:
            assert abs(x-y)<=3000000
            continue
        if b-a>50:
            continue
        # Slice endpoints a+1..b in an array whose index zero is tick -2.
        first=sum(L[a+3:b+3])-10*(y-x)-31200000
        last=sum(H[a+3:b+3])-10*(y-x)+31200000
        lo=max(lo,first//(b-a))
        top,rem=divmod(last,b-a)
        hi=min(hi,top+int(bool(rem)))
    if lo>hi:
        raise ValueError('Displacement mismatch')
    return {k:(max(0,low[k]-hi),high[k]-lo,lo,hi) for k in targets}


def one(job):
    batch,seed=job
    raw=gzip.decompress((ROOT/'data'/batch/(str(seed)+'.json.gz')).read_bytes())
    d=json.loads(raw)
    tag='vt-position-v1/'+str(seed)+'/'
    xnoise=random.Random(tag+'packet')
    pos=[xnoise.randint(-1500000,1500000) for _ in range(1201)]
    g=random.Random('vt-evidence-v1/'+str(seed)+'/lag')
    lag=[int(g.random()<.5) for _ in range(1201)]
    gl=random.Random(tag+'review-block-glitch')
    rows=[]
    for j in range(24):
        bias=gl.choice([-1000000,1000000]) if gl.random()<.01 else 0
        start=j*50
        refs=[]
        for i in range(start+1,start+51):
            stamp=i-lag[i]
            e=d['events'][i]
            if 0<=e[4]<=i*100+100:
                x=d['positions'][stamp][0]+pos[i]
                residual=e[5]-d['speeds'][i][0]
                refs.append((stamp-start,x,d['speeds'][stamp][0]+bias+residual))
        fits=direct(refs,[10,20,30,40,50])
        for k,(l,h,bl,bh) in fits.items():
            t=start+k
            assert l<=d['speeds'][t][0]<=h and bl<=bias<=bh
            for link,rx in (('busy',7),('clear',6)):
                loc0,loc,_,rad,*_=d['events'][t]
                available=0<=loc0<=100*t+100 and 0<=d['events'][t][rx]<=100*t+100
                readable=available and abs(loc-rad)<=240000 and min(loc,rad)>=-120000
                positive=readable and (max(loc,rad)-120000>h or min(loc,rad)+120000<l)
                rows.append((seed,t//10,link,l,h,bl,bh,int(positive)))
    return rows


def build(batch,nworkers):
    start,n=SETS[batch]
    with ProcessPoolExecutor(max_workers=nworkers) as pool:
        for part in pool.map(one,((batch,s) for s in range(start,start+n))):
            yield from part


def check(dest,batch,nworkers):
    path=dest/batch
    outputs=build(batch,nworkers)
    total=eligible=added=0
    proof=hashlib.sha256()
    with gzip.open(path/'decisions.csv.gz','rt') as inp:
        r=csv.reader(inp)
        head=next(r)
        i=head.index('calibrated')
        for row in r:
            if row[3]!='block_glitch':
                continue
            seed,sec,link,lo,hi,blo,bhi,verdict=next(outputs)
            assert row[:3]==[str(seed),str(sec),link]
            assert row[7]=='ok' and list(map(int,row[11:15]))==[lo,hi,blo,bhi]
            assert int(row[i])==verdict*int(row[6]=='unknown')
            proof.update((','.join(row[:3]+row[11:15]+[row[i]])+'\n').encode())
            total+=1
            eligible+=row[6]=='unknown'
            added+=int(row[i])
    assert next(outputs,None) is None and total==SETS[batch][1]*240
    result=dict(total=total,unresolved=eligible,positive=added,comparison_sha=proof.hexdigest())
    payload=json.dumps(result,sort_keys=True,indent=2)+'\n'
    with (path/'audit.json').open('x') as f:
        f.write(payload)
    print(batch,result,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Assertions must be enabled')
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('folder',type=Path)
    arg.add_argument('--jobs',type=int,default=4)
    arg.add_argument('--batch',choices=['all',*SETS],default='all')
    opt=arg.parse_args()
    for b in SETS if opt.batch=='all' else [opt.batch]:
        check(opt.folder,b,opt.jobs)
