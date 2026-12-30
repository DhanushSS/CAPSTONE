"""Second, exploratory test batch. CLI accepts an empty directory or precomputed slot files."""
from pathlib import Path
import csv, gzip, hashlib, io, json, sys
import numpy as np
from experiment import HERE,baselines,groups,visible,transform
from rules import NAMES,add,classify,direction,inspect
from summarize import LINKS,ROADS,IDX,stats,common
WPLAN='1493a7644b89478d65292f412214a39cdefd6c3829664bbd0248a5f7d2125bc2'
STARTS={'signals':616000,'express':618000}
CASES=('clean','mixed','persistent','age_300')
METHODS=('review','previous','log_only','proposed','last_three','wide')

def unanimous(slots,lag):
    """Three most recent references. All signed comparisons must exist and agree."""
    if len(slots)!=6 or lag not in (1,3):
        raise ValueError('six slots, lag one or three')
    sign=0
    for i in range(5,2,-1):
        for j in range(i,i-lag-1,-1):
            d=direction(slots[j].local,slots[j].radio,slots[i].ref)
            if not d or (sign and sign!=d):
                return False
            sign=d
    return True

def methods(review,slots):
    calls=classify(review,slots)
    gap=inspect(slots)[3]
    return tuple(calls[NAMES.index(m)] for m in METHODS[:4])+tuple(
        add(review,gap,unanimous(slots,lag)) for lag in (1,3))

def run(folder):
    if not __debug__:raise RuntimeError('Enable Python assertions')
    assert hashlib.sha256((HERE/'WIDE_PLAN.md').read_bytes()).hexdigest()==WPLAN
    if not (folder/'slots.csv.gz').is_file():
        from new_drives import generate
        folder.mkdir(parents=True,exist_ok=True)
        generate(folder,starts=STARTS,size=60)
    initial=baselines(folder,size=60)
    data=np.empty((len(CASES),2,14400,1+len(METHODS)),dtype=np.int8)
    with (folder/'predictions.csv.gz').open('xb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',compresslevel=5,mtime=0) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(('road','seed','second','condition','link','truth',*METHODS))
        for j,(road,seed,sec,r,clocks) in enumerate(groups(folder,STARTS.values(),60)):
            for k,case in enumerate(CASES):
                evidence=transform(clocks,r,case)
                for u,profile in enumerate(LINKS):
                    slots=visible(evidence,sec*1000+100,profile)
                    y,b,old=initial[seed,sec,profile]
                    p=methods(b,slots)
                    if case=='clean':assert p[1]==old
                    assert b=='unknown' or all(t==b for t in p)
                    assert p[-1]=='unknown' or p[-1]==p[-2]==p[-3]
                    data[k,u,j]=[IDX[t] for t in (y,*p)]
                    w.writerow((road,seed,sec,case,profile,y,*p))
        assert j==14399
    doc={'tables':{},'overlap':{}}
    for k,case in enumerate(CASES):
        for u,profile in enumerate(LINKS):
            for road,sel in zip(ROADS,(slice(7200),slice(7200,None),slice(None))):
                tag='/'.join((case,profile,road))
                a=data[k,u,sel]; y=a[:,0];b=a[:,1]
                doc['tables'][tag]={name:stats(y,b,a[:,i]) for i,name in enumerate(METHODS,1)}
                doc['overlap'][tag]=common(y,b,a[:,4],a[:,6])
    (folder/'summary.json').write_text(json.dumps(doc,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print('Wrote 115,200 paired evaluation rows.')
    for case in CASES:
        for profile in LINKS:
            d=doc['tables'][case+'/'+profile+'/pooled']
            print(case,profile,[(k,d[k]['answers'],d[k]['errors'],d[k]['added']['correct'],d[k]['added']['errors']) for k in METHODS])
if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'wide')
