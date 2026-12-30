"""Isolated repeated-episode timing test. Offline unless rebuilding SUMO trajectories."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import random
import tempfile
from motion import Reading, S, U, adjudicate, first_conflict, minimum_gap
from experiment import compare_rules, check_motion, verify, ROOT
from independent_check import literal

SEEDS=range(646000,646100)
GAPS=(10,20,40,60,80,98,99)
FIELDS=('original','guard','planned_99','planned_gap','motion_99','motion_gap')
HEADER=('seed','second','state','gap','bias_sign','left','right','needed',*FIELDS)


def one(job):
    from new_drives import generate
    network,seed=job
    trace,x=generate.motion(network,'express','parallel',seed)
    v=[[round(t[1]*1e6),round(t[3]*1e6)] for t in trace]
    data=dict(seed=seed,positions=x,speeds=v,motion_sha=hashlib.sha256(repr(trace).encode()).hexdigest())
    check_motion(data)
    return data


def build(dest,jobs):
    from new_drives import generate, lanes
    generate.verify()
    dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as work, ProcessPoolExecutor(max_workers=jobs) as pool:
        w=Path(work)
        assert generate.traffic.sim('sumo',w,['--version'])[0].splitlines()[0].endswith('1.26.0')
        net=lanes.network(w/'road')
        for m in pool.map(one,[(net,s) for s in SEEDS]):
            p=dest/(str(m['seed'])+'.json.gz')
            raw=json.dumps(m,separators=(',',':')).encode()
            p.write_bytes(gzip.compress(raw,mtime=0))
            source=ROOT/'gap_inputs'/p.name
            if source.exists() and source.resolve()!=p.resolve():
                assert raw==gzip.decompress(source.read_bytes())
    print('Generated',len(SEEDS),'fresh trajectories',flush=True)


def fixture(data,t,gap):
    """Return the two channels, measured track and vote. None means continuous B."""
    rng=random.Random('vt-repeat-v1/%d/%d'%(data['seed'],t))
    sign=rng.choice((-1,1))
    before=max(8,(gap+1)//2) if gap else 0
    h=[]; rows=[]
    for k in range(t-50,t+51):
        target,other=data['speeds'][k]
        healthy=gap is not None and t-before<k<=t+gap-before
        primary=target if healthy else other
        def err(bound):
            return rng.randint(-bound,bound)
        local=primary+err(120000)
        radio=primary+err(120000)
        ref=target+sign*1_000_000+err(200000)
        x=data['positions'][k][0]
        measured=x+err(1500000)
        packet=x+err(1500000)
        h.append(Reading(measured,local))
        if t-7<=k<=t:
            assert healthy==(gap is not None)
            rows.append(dict(local=local,radio=radio,reference=ref,track_x=measured,
                             track_y=0,packet_x=packet,packet_y=0))
    return h,rows,sign


def score(observations):
    from functools import partial
    history,rows,sign=observations
    o,_,g=compare_rules(rows)
    l,r=[first_conflict(history,50,k) for k in (-1,1)]
    L,R=[q.width if q else 0 for q in (l,r)]
    direct=[literal([None]+history,51,k) for k in (-1,1)]
    assert [q['radius'] if q else 0 for q in direct]==[L,R]
    need=minimum_gap(l,r) or 0
    decide=partial(adjudicate,U,o,g,history,50,reliable_motion=True)
    def row(gap):
        a,b=[decide(minimum_healthy_ticks=k)[0]==S for k in (99,gap)]
        assert a==(g==S or (o==S and bool(need)))
        assert b==(g==S or (o==S and 0<need<=gap))
        return (sign,L,R,need,*map(int,(o==S,g==S,a,b,need>0,0<need<=gap)))
    return row


def evaluate(seed):
    data=json.loads(gzip.decompress((ROOT/'gap_inputs'/f'{seed}.json.gz').read_bytes()))
    assert data['seed']==seed
    check_motion(data)
    out=[]
    for t in range(100,1001,100):
        pos=score(fixture(data,t,None))
        for gap in GAPS:
            neg=score(fixture(data,t,gap))(gap)
            assert neg[5]==neg[7]==neg[9]==0
            assert neg[0]==pos(gap)[0]
            for case,result in (('healthy',neg),('continuous',pos(gap))):
                out.append((seed,t//10,case,gap,*result))
    return data['motion_sha'],out


def run(dest,jobs):
    dest.mkdir(exist_ok=False,parents=True)
    counts={}; affected={}; known=set()
    for b in ('standard','braking','archive'):
        with (ROOT/'results'/b/'drives.csv').open() as f:
            known.update(row['motion_sha'] for row in csv.DictReader(f))
    assert len(known)==900
    with ProcessPoolExecutor(max_workers=jobs) as pool, (dest/'gap_rows.csv.gz').open('xb') as f, gzip.GzipFile(
        filename='',mode='wb',mtime=0,fileobj=f) as z,io.TextIOWrapper(z,newline='') as text:
        writer=csv.writer(text,lineterminator='\n')
        writer.writerow(HEADER)
        for digest,rows in pool.map(evaluate,SEEDS):
            assert digest not in known
            known.add(digest)
            for row in rows:
                writer.writerow(row)
                key=row[2],row[3]
                c=counts.setdefault(key,Counter())
                c['total']+=1
                s=affected.setdefault(key,set())
                for field,value in zip(FIELDS,row[-6:],strict=True):
                    c[field]+=value
                if row[-4]:
                    s.add(row[0])
    assert len(known)==1000 and len(counts)==14
    with (dest/'gap_summary.csv').open('x',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['state','gap','n',*FIELDS,'drives_planned_99'])
        for (case,g),v in sorted(counts.items()):
            assert v['total']==1000
            row=[case,g,v['total'],*[v[k] for k in FIELDS],len(affected[case,g])]
            print(*row)
            w.writerow(row)


if __name__=='__main__':
    verify()
    for entry in (ROOT/'gap.sha256').read_text().splitlines():
        digest,path=entry.split('  ',1)
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('build','score'))
    p.add_argument('dest',type=Path)
    p.add_argument('--jobs',type=int,choices=range(1,13),default=4)
    a=p.parse_args()
    (build if a.action=='build' else run)(a.dest,a.jobs)
