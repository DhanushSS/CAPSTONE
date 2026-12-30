"""Fixed and random switching controls. Standard-library replay with an isolated holdout."""
import argparse
from pathlib import Path
import csv
import gzip
import hashlib
import io
import json
import random
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from benchmark import read_drive,ROOT,TICKS,measurements,verify
from checkpoint import U,S,E,Packet,prepare,decide
from one_change import alternatives,classify
from kinematics import separate

METHODS=('bounded','calibrated','one_change')
STRESSES=('constant','random_step','middle_step','two_changes')


def supports(packets):
    base=prepare(packets,'bounded')
    fixed=prepare(packets)
    for t in TICKS:
        right=prepare([p for p in packets if p.slot>=t])[t]
        left=fixed[t] if t==50 else prepare([p for p in packets if p.slot<=t])[t]
        options=alternatives(packets,t,base[t],left,right)
        yield t,(base[t],fixed[t],options)


def assess(a,b,refs):
    r,f,options=refs
    return (int(decide(U,a,b,r)==S),int(decide(U,a,b,f)==S),int(classify(U,a,b,options)==S))


def same(job):
    seed,meta=job
    d,_=read_drive(ROOT/'data'/'standard',seed)
    ref=measurements(d)[0]
    out=[]
    for block in range(24):
        packets,_,_=ref('step',block)
        for k,e in supports(packets):
            sec=5*block+k//10
            truth=d['speeds'][sec*10][0]
            assert any(z.low<=truth<=z.high for z in e[-1]) if e[0].state=='ok' else not e[-1]
            if sec not in meta:
                continue
            y,a,b,prev,base=meta[sec]
            values=assess(a,b,e)
            assert values[1]==prev and values[0]==base
            assert not values[2] or y==S
            out.append((seed,sec,'standard_step',int(y==S),*values))
    return out


def unseen(seed):
    trace,x=separate(seed)
    v=[[round(t[1]*1e6),round(t[3]*1e6)] for t in trace]
    assert all(10*(x[t][0]-x[t-1][0])==v[t][0] and abs(v[t][0]-v[t-1][0])<=450001
               for t in range(1,1201))
    rng=random.Random('vt-change-v1/'+str(seed))
    out=[]
    for block in range(24):
        start=block*50
        a,b=rng.randint(-1000000,1000000),rng.randint(-1000000,1000000)
        change=rng.randint(1,49)
        pos=[]
        for k in range(1,51):
            tau=k-rng.randint(0,1)
            t=start+tau
            if rng.random()<.10:
                continue
            pos.append(Packet(k,tau,x[t][0]+rng.randint(-E,E),rng.randint(-E,E),
                              v[t][0]+rng.randint(-200000,200000)))
        noise={t:(rng.randint(-120000,120000),rng.randint(-120000,120000)) for t in TICKS}
        for case in STRESSES:
            def bias(k):
                if case=='constant':return a
                if case=='random_step':return a if k<=change else b
                if case=='middle_step':return 400000 if k<=25 else -400000
                return -400000 if 16<k<=34 else 400000
            packets=[p._replace(speed=p.speed+bias(p.slot)) for p in pos]
            for k,support in supports(packets):
                target=v[start+k][0]
                if case!='two_changes':
                    assert any(z.low<=target<=z.high for z in support[-1])
                for shared in (0,1):
                    total=v[start+k][shared]
                    calls=assess(total+noise[k][0],total+noise[k][1],support)
                    if not shared:
                        assert not calls[0]
                        if case!='two_changes':assert not calls[2]
                        if case=='constant':assert not calls[1]
                    out.append((seed,block*5+k//10,case,shared,*calls))
    return hashlib.sha256(repr(trace).encode()).hexdigest(),out


def main(folder,jobs):
    verify()
    for a in (ROOT/'step.sha256').read_text().splitlines():
        h,name=a.split('  ',1)
        assert h==hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
    assert (ROOT/'kinematics.py').read_text().split('def separate',1)[1].strip()==(
        ROOT/'generate_drives.py').read_text().split('def separate',1)[1].split('def one',1)[0].strip()
    index=defaultdict(dict)
    with gzip.open(folder/'standard'/'decisions.csv.gz','rt') as f:
        r=csv.reader(f)
        names=next(r)
        for row in r:
            if row[2:4]!=['busy','step'] or row[6]!=U:
                continue
            index[int(row[0])][int(row[1])]=(row[4],int(row[9]) if row[9] else None,int(row[10]) if row[10] else None,
                                    int(row[names.index('calibrated')]),int(row[names.index('bounded')]))
    assert len(index)==300
    dest=folder/'switching'
    dest.mkdir(exist_ok=False)
    known=set()
    for name in ('standard','stop_start'):
        with (folder/name/'drives.csv').open() as f:
            known.update(r['motion_sha'] for r in csv.DictReader(f))
    assert len(known)==500
    scores=defaultdict(Counter)
    with ProcessPoolExecutor(max_workers=jobs) as pool,(dest/'decisions.csv.gz').open('xb') as raw,gzip.GzipFile(
             filename='',mode='wb',fileobj=raw,mtime=0) as z,io.TextIOWrapper(z,newline='') as txt:
        w=csv.writer(txt,lineterminator='\n')
        w.writerow(['seed','second','condition','is_shared',*METHODS])
        def collect(rows):
            w.writerows(rows)
            for _,_,case,shared,*values in rows:
                c=scores[case]
                c['shared' if shared else 'healthy']+=1
                for m,val in zip(METHODS,values,strict=True):
                    c[m+('_correct' if shared else '_wrong')]+=val
        for i,rows in enumerate(pool.map(same,sorted(index.items())),1):
            collect(rows)
            if i%100==0:print('Standard step replay',i,flush=True)
        with (dest/'fresh_motion.csv').open('x',newline='') as motion:
            log=csv.writer(motion,lineterminator='\n')
            log.writerow(('seed','motion_sha'))
            for seed,(h,rows) in enumerate(pool.map(unseen,range(652000,652100)),652000):
                assert h not in known
                known.add(h)
                log.writerow((seed,h))
                collect(rows)
    for s in STRESSES:
        assert scores[s]['shared']==scores[s]['healthy']==12000
    text=json.dumps(scores,sort_keys=True,indent=2)+'\n'
    print(text)
    with (dest/'switching.json').open('x') as out:
        out.write(text)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    ap.add_argument('--jobs',type=int,default=4)
    args=ap.parse_args()
    main(args.folder,args.jobs)
