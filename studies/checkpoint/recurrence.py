"""Re-run the previous 100-drive isolated timing tests, including one-tick switches."""
from pathlib import Path
import argparse
import csv
import gzip
import io
import random
from concurrent.futures import ProcessPoolExecutor
from benchmark import ROOT,verify,read_drive,old
from motion import first_conflict,Reading
from checkpoint import prepare,decide,Packet,S,U,INC
GAPS=(1,10,20,40,60,80,98,99)
CASES=tuple('gap_'+str(g) for g in GAPS)+('continuous','one_tick_fault')
METHODS=('nominal','guard','two_sides','untimed','bounded','calibrated')


def observations(data,t):
    r=random.Random('vt-repeat-v1/%d/%d'%(data['seed'],t))
    sign=r.choice((-1,1))
    out=[]
    for k in range(t-50,t+51):
        a,b=data['speeds'][k]
        x=data['positions'][k][0]
        l=r.randint(-120000,120000)
        z=r.randint(-120000,120000)
        speed=a+sign*1000000+r.randint(-200000,200000)
        track=x+r.randint(-1500000,1500000)
        packet=x+r.randint(-1500000,1500000)
        out.append((a,b,l,z,speed,track,packet))
    return out


def fixture(observed,case):
    span=[]
    rows=[]
    for i,(a,b,local,radio,ref,track,x) in enumerate(observed):
        if case.startswith('gap_'):
            g=int(case[4:])
            before=min(g,max(8,(g+1)//2))
            healthy=50-before<i<=50+g-before
        else:
            healthy=case=='one_tick_fault' and i!=50
        v=a if healthy else b
        span.append(Reading(track,v+local))
        if 43<=i<=50:
            rows.append(dict(local=v+local,radio=v+radio,reference=ref,track_x=track,
                             track_y=0,packet_x=x,packet_y=0))
    return span,rows


def trial(seed):
    data,sha=read_drive(ROOT/'gap_inputs',seed)
    v=data['speeds']
    assert max(abs(x[0]-y[0]) for x,y in zip(v,v[1:]))<=INC
    old.check_motion(data)
    rows=[]
    for t in range(100,1001,100):
        obs=observations(data,t)
        packets=[Packet(i,i,obs[i][-1],0,obs[i][4]) for i in range(1,51)]
        ref=[prepare(packets,mode)[50] for mode in ('untimed','bounded','block')]
        assert all(q.state=='ok' and q.low<=v[t][0]<=q.high for q in ref)
        saved={}
        for case in CASES:
            span,r=fixture(obs,case)
            original,_,guard=old.compare_rules(r)
            left,right=[first_conflict(span,50,d) for d in (-1,1)]
            past=guard==S or bool(original==S and left and right)
            new=[decide(U,r[-1]['local'],r[-1]['radio'],q)==S for q in ref]
            shared=case in ('continuous','one_tick_fault')
            assert shared or not any(new)
            if shared in saved:
                assert saved[shared]==new
            saved[shared]=new
            rows.append([seed,t//10,case,int(shared),*map(int,[original==S,guard==S,past,*new])])
    return data['motion_sha'],sha,rows


def run(dest,jobs):
    dest.mkdir(parents=True,exist_ok=False)
    counts={c:[0 for m in METHODS] for c in CASES}
    seen=set()
    with ProcessPoolExecutor(max_workers=jobs) as pool,(dest/'cases.csv.gz').open('xb') as out, gzip.GzipFile(
        filename='',mode='wb',fileobj=out,mtime=0) as f,io.TextIOWrapper(f,newline='') as x,(dest/'inputs.csv').open('x',newline='') as idx:
        w=csv.writer(x,lineterminator='\n')
        w.writerow(['seed','second','condition','is_shared',*METHODS])
        ins=csv.writer(idx,lineterminator='\n')
        ins.writerow(['seed','motion_sha','input_sha'])
        for digest,sha,rows in pool.map(trial,range(646000,646100)):
            assert digest not in seen and len(rows)==100
            seen.add(digest)
            w.writerows(rows)
            ins.writerow([rows[0][0],digest,sha])
            for row in rows:
                oldcounts=counts[row[2]]
                counts[row[2]]=[a+b for a,b in zip(oldcounts,row[4:],strict=True)]
    with (ROOT/'previous'/'previous_gaps.csv').open() as prior:
        for item in csv.DictReader(prior):
            c='gap_'+item['gap'] if item['state']=='healthy' else 'continuous'
            assert counts[c][:3]==[int(item[k]) for k in ('original','guard','planned_99')]
    with (dest/'timing.csv').open('x',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['condition','n','kind',*METHODS])
        for case,values in counts.items():
            w.writerow([case,1000,'wrong' if case.startswith('gap_') else 'correct',*values])
            print(case,*values)


if __name__=='__main__':
    verify()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dest',type=Path)
    p.add_argument('--jobs',type=int,default=4,choices=range(1,13))
    a=p.parse_args()
    run(a.dest/'timing',a.jobs)
