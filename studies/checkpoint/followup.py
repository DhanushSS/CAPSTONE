"""Exploratory radio-availability and quantisation controls."""
import argparse
import io
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import random
import csv
import json
import gzip
from benchmark import ROOT,BATCH,MAIN,LINKS,TICKS,read_drive,verify,measurements,prepare,decide,U,S,invalid

METHODS=('planned','wait_radio','grid_wait')
CASES=('standard_offsets','uniform_offsets')


def grid(e):
    options=[k for k in (-1000000,0,1000000) if e.bias_min<=k<=e.bias_max]
    if e.state!='ok' or not options:
        return invalid('no_grid')
    lo=0 if not e.low else e.low+e.bias_max-max(options)
    hi=e.high+e.bias_min-min(options)
    return e._replace(low=lo,high=hi,bias_min=min(options),bias_max=max(options))


def one(job):
    batch,seed=job
    data,sha=read_drive(ROOT/'data'/batch,seed)
    block,window,bridge,_,_=measurements(data)
    rand=random.Random('vt-followup-uniform/'+str(seed))
    out=[]
    for b in range(24):
        packets,anchors,offset=block(MAIN,b)
        forced=rand.randint(-1000000,1000000)
        tables=[prepare(packets),prepare([p._replace(speed=p.speed-offset+forced) for p in packets])]
        for k in TICKS:
            t=50*b+k
            sec=t//10
            for link,idx in [('busy',7),('clear',6)]:
                pts,lat=window(MAIN,sec,link)
                from experiment import decisions
                j,n,g=decisions(data['base'][link][sec-1][0],pts,lat)
                if j!=U:
                    continue
                ev=data['events'][t]
                deadline=t*100+100
                loc,radio=pts[-1].local,pts[-1].radio
                late=ev[3] if 0<=ev[idx]<=deadline+1000 else None
                assert radio is None or radio==late
                extra=max(0,ev[idx]-deadline) if late is not None else 0
                wait=max(extra,(50-k)*100)
                old=g==S or (n==S and bridge(MAIN,t))
                for case,table in zip(CASES,tables,strict=True):
                    e=table[k]
                    snap=grid(e)
                    calls=[decide(U,loc,radio,e),decide(U,loc,late,e),decide(U,loc,late,snap)]
                    y=data['base'][link][sec-1][1]
                    assert e.low<=data['speeds'][t][0]<=e.high
                    assert y==S or not any(v==S for v in calls[:2])
                    if case==CASES[0]:
                        assert y==S or calls[2]!=S
                    assert calls[0]!=S or calls[1]==S
                    reason=''
                    if case==CASES[0] and y==S and old and calls[0]!=S:
                        reason=('local_missing' if loc is None else 'radio_missing' if radio is None
                                else 'reference' if e.state!='ok' else 'overlap')
                    out.append([seed,sec,link,case,y,reason,extra,wait,snap.state,*map(lambda v:int(v==S),calls)])
    return out


def run(dest,batch,jobs):
    p=dest/batch
    with (p/'summary.json').open() as f:
        counts=json.load(f)['comparisons']
    start,n=BATCH[batch]
    stats={c+'/'+l:Counter() for c in CASES for l in LINKS}
    with ProcessPoolExecutor(max_workers=jobs) as pool,(p/'followup.csv.gz').open('xb') as raw, gzip.GzipFile(
          filename='',mode='wb',fileobj=raw,mtime=0) as z,io.TextIOWrapper(z,newline='') as txt:
        w=csv.writer(txt,lineterminator='\n')
        w.writerow(['seed','second','link','condition','truth','lost_reason','extra_radio_ms','wait_ms','grid_state',*METHODS])
        for rows in pool.map(one,[(batch,s) for s in range(start,start+n)]):
            w.writerows(rows)
            for row in rows:
                _,sec,link,case,y,reason,extra,delay,state,*calls=row
                c=stats[case+'/'+link]
                c['n']+=1
                c['rejected_grid']+=state!='ok'
                if reason:
                    c[reason]+=1
                    c['lost']+=1
                for m,v in zip(METHODS,calls,strict=True):
                    c[m+('_correct' if y==S else '_wrong')]+=v
                if calls[1]:
                    c['sum_wait_ms']+=delay
                    c['wait_ms_max']=max(c['wait_ms_max'],delay)
                    if not calls[0]:
                        assert extra>0
                        c['extra_calls']+=1
                        if extra>(-sec)%5*1000:
                            c['past_block']+=1
    for link in LINKS:
        c=stats[CASES[0]+'/'+link]
        primary=counts[MAIN+'/'+link]
        assert c['n']==primary['eligible']
        assert c['planned_correct']==primary['methods']['calibrated']['correct']
        assert c['lost']==primary['crossovers']['two_sides']['lost']
        assert c['extra_calls']==c['wait_radio_correct']-c['planned_correct']
    text=json.dumps(stats,indent=2,sort_keys=True)+'\n'
    with (p/'followup.json').open('x') as f:
        f.write(text)
    print(batch,stats[CASES[0]+'/busy'],stats[CASES[1]+'/busy'],flush=True)


if __name__=='__main__':
    verify()
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('folder',type=Path)
    a.add_argument('--batch',choices=['all',*BATCH],default='all')
    a.add_argument('--jobs',type=int,default=4)
    o=a.parse_args()
    for b in BATCH if o.batch=='all' else [o.batch]:
        run(o.folder,b,o.jobs)
