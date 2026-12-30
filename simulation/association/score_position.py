"""Use synthetic counterfactuals on the same motion. No truth enters position.decide."""
from pathlib import Path
import sys,random,io,gzip,csv,json,hashlib,argparse
from concurrent.futures import ProcessPoolExecutor
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'uncertainty'))
from experiment import streams
from rules import Slot,classify
from position import METHODS,Observation,decide
from generate import STRATA,verify
LINKS=('busy','clear')
CASES=('clean','mixed','persistent','stale','variable','coupled','split')
FIELDS=['road','spacing','seed','second','link','condition','truth',*METHODS]
def rand(seed,kind):return random.Random('vt-position-v1/'+str(seed)+'/'+kind)
def options(cache,forced=None):
    seed=cache['seed']
    ri,rt,rj,rb,_,_=streams(seed)
    a,b,c=(rand(seed,name) for name in ('track','packet','unavailable'))
    noise=[a.randint(-1500000,1500000) if c.random()>=.10 else None for _ in range(1201)]
    packet=[b.randint(-1500000,1500000) for _ in range(1201)]
    pos=cache['positions'];speed=cache['speeds']
    def build(case,k,t,link):
        lrx,local,send,radio,zrx,ref_a,clear,busy=cache['events'][k]
        block=(k-1)//50
        perturbed=case not in ('clean','stale')
        swap=(ri[k]<.01 if case=='mixed' else perturbed and rb[block]<.01)
        if forced is not None:swap=forced[block]
        lag=3 if case=='stale' else int(4*rt[k]) if case=='variable' else int(perturbed and rt[k]<.5)
        log='?' if perturbed and rj[k]<.20 else ('N' if send<0 else 'Y')
        age_index=k-lag
        # For the very first checkpoint the first three ticks only supply primary and track readings.
        if age_index<0:raise ValueError('unavailable warm-up tick')
        deadline=t*100+100
        arrival=busy if link=='busy' else clear
        z=None;zx=None
        if 0<=zrx<=deadline:
            z=speed[age_index][int(swap)] + (ref_a-speed[k][0])
            zx=pos[age_index][int(swap and case!='split')]+packet[k]
        anchor=None if noise[k] is None else pos[k][int(swap and case=='coupled')]+noise[k]
        return Observation(local if 0<=lrx<=deadline else None,radio if 0<=arrival<=deadline else None,z,anchor,zx,log)
    return build
def run_one(job):
    path,road,pair,seed=job
    raw=gzip.decompress((path/f'{seed}.json.gz').read_bytes())
    cache=json.loads(raw)
    assert (cache['seed'],cache['road'],cache['pair'])==(seed,road,pair)
    build=options(cache)
    xgap=[abs(a-b) for a,b in cache['positions'][1:]]
    metric=(road,pair,seed,min(xgap),sum(xgap),len(xgap),cache['motion_sha'],hashlib.sha256(raw).hexdigest())
    cases={};rows=[]
    for sec in range(1,121):
        t=sec*10
        for link in LINKS:
            review,truth=cache['base'][link][sec-1]
            for case in CASES:
                x=tuple(build(case,k,t,link) for k in range(t-7,t+1))
                v=decide(review,x)
                if review!='unknown':assert all(p==review for p in v)
                # Verify the previous rule and the log-only control directly on every decision.
                ref=classify(review,[Slot(s.local,s.radio,s.reference,s.log) for s in x[-6:]])
                assert (v[1],v[2])==(ref[4],ref[8])
                row=(road,pair,seed,sec,link,case,truth,*v)
                rows.append(row)
                if link=='busy' and review=='unknown':
                    tag=None
                    if v[2]=='shared' and truth!='shared' and v[-1]=='unknown':tag='avoided'
                    if v[-1]=='shared' and truth!='shared':tag='error'
                    if v[-1]=='shared' and truth=='shared' and v[3]=='unknown':tag='recovered'
                    if v[-1]=='unknown' and truth=='shared' and v[2]=='shared':tag='withheld'
                    if tag:
                        cases.setdefault(case+'/'+tag,dict(row=dict(zip(FIELDS,row)),observed=[s._asdict() for s in x]))
    return rows,metric,cases
def run(path,dest,jobs=6,size=250):
    verify()
    dest.mkdir(parents=True,exist_ok=True)
    todo=[(path,r,p,s+i) for r,p,s in STRATA for i in range(size)]
    missing=[seed for folder,r,p,seed in todo if not (folder/f'{seed}.json.gz').is_file()]
    if missing:raise ValueError(f'{len(missing)} missing drives, starting at {missing[0]}')
    keep={}
    with (dest/'decisions.csv.gz').open('xb') as f,gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0,compresslevel=3) as z,io.TextIOWrapper(z,encoding='utf-8',newline='') as out,(dest/'drives.csv').open('x',newline='') as log:
        w=csv.writer(out,lineterminator='\n');w.writerow(FIELDS)
        index=csv.writer(log,lineterminator='\n')
        index.writerow(['road','spacing','seed','min_gap_um','sum_gap_um','ticks','motion_hash','input_hash'])
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for j,(rows,metric,cases) in enumerate(pool.map(run_one,todo),1):
                assert len(rows)==1680
                w.writerows(rows);index.writerow(metric)
                for k,v in cases.items():keep.setdefault(k,v)
                if j%100==0 or j==len(todo):print('Scored',j,'of',len(todo),flush=True)
    (dest/'examples.json').write_text(json.dumps(keep,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--jobs',type=int,default=6)
    p.add_argument('--sample',type=int,choices=range(1,251),metavar='N',default=250)
    a=p.parse_args()
    run(a.cache.resolve(),a.out.resolve(),a.jobs,a.sample)
