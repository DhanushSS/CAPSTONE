"""Follow-up calibration. Evidence qualifies a report for a lower local score cutoff."""
from pathlib import Path
import csv
import sys
import numpy as np
from run_fleet import (relay,metadata,read,train_model,TRAIN,TEST,NAMES,SOURCES,weights,scores,choose_cut,LAB)

def thresholds(records,rule,cut):
    # Array of scores for messages with context and messages without context.
    decisions=[(p,signals[rule]>=cut,y) for p,signals,y in records]
    grid=np.unique(np.concatenate([p[flag&(p<cut)] for p,flag,_ in decisions]+[[cut]]))
    options=np.unique(np.concatenate([p[(~flag)&(p>=cut)] for p,flag,_ in decisions]+[[cut,1.01]]))
    # Limit search to 49 quantiles of the unsupported scores, including the original.
    ordinary=options[np.unique(np.linspace(0,len(options)-1,49).round().astype(int))]
    feasible=np.ones((len(ordinary),len(grid)),dtype=bool)
    quality=np.zeros_like(feasible,dtype=float)
    def count(x,g):
        return len(x)-np.searchsorted(np.sort(x),g)
    for p,context,y in decisions:
        def positives(mask):
            a=count(p[mask&~context],ordinary)
            b=count(p[mask&context],grid)
            return a[:,None]+b[None,:]
        tp=positives(y)
        fp=positives(~y)
        feasible &= fp<=.01*(~y).sum()
        quality += 2*tp/(tp+fp+y.sum())
    quality[~feasible]=-1.
    assert ordinary[0]==cut and grid[-1]==cut and quality[0,-1]>=0
    def pick(n):
        candidate=quality[:n]
        i=np.flatnonzero(candidate.max(1)==candidate.max())[0]
        j=np.flatnonzero(candidate[i]==candidate.max())[-1]
        return float(ordinary[i]),float(grid[j])
    return {'guard':pick(1),'balanced':pick(len(ordinary))}

def run(folder,out):
    def make(part,seed):
        return [read(folder,s,part,j,seed,err) for j,err in TRAIN for s in SOURCES[:2]]
    train=make('Train',3193)
    val=make('Validation',8161)
    model=train_model(train,list(range(26)),100)
    a={k for _,_,ids in train for k in ids}
    b={k for _,_,ids in val for k in ids}
    assert a.isdisjoint(b)
    known=a|b
    cut=choose_cut([model(x) for x,y,k in val],[y for x,y,k in val])
    with (LAB/'results/v2x_joint.csv').open() as f:
        prior={(r['split'],r['scene'],float(r['jitter_m']),float(r['channel_noise']),int(r['seed'])):r
               for r in csv.DictReader(f) if r['method']=='joint_spread'}
    del train
    rows=[]
    def evaluate(p,signals,batch,part,name,j,err,seed,ms,levels):
        _,y,ids=batch
        weight=weights(ids)
        old=p>=cut
        ref=prior[part,name,j,err,seed]
        assert int(ref['tp'])==int((old&y).sum()) and int(ref['fp'])==int((old&~y).sum())
        for rule,signal in signals.items():
            supported=signal>=cut
            for policy,(regular,lower) in levels[rule].items():
                decision=p>=np.where(supported,lower,regular)
                result=scores(y,decision)
                assert lower<=cut<=regular
                if part=='Validation':assert result['fpr']<=.01
                if policy=='guard':assert not (old&~decision).any()
                rows.append(dict(split=part,scene=name,position_error_m=j,channel_error=err,seed=seed,
                    delay_ms=ms,rule=rule,policy=policy,report_cut=cut,regular_cut=regular,context_cut=lower,
                    supported=int(supported.sum()),**result,weighted_f1=scores(y,decision,weight)['f1'],
                    gained_tp=int((decision&~old&y).sum()),lost_tp=int((~decision&old&y).sum()),
                    gained_fp=int((decision&~old&~y).sum()),lost_fp=int((~decision&old&~y).sum())))
    vi=[metadata(folder,s,'Validation') for s in SOURCES[:2]]
    delays=[200,1000]
    levels={}
    for ms in delays:
        records=[]
        for i,(x,y,k) in enumerate(val):
            meta,keys,collisions=vi[i%2]
            assert keys==k and not collisions
            p=model(x)
            records.append((p,relay(meta,p,cut,ms),y))
        levels[ms]={r:thresholds(records,r,cut) for r in records[0][1]}
        print(ms,levels[ms],flush=True)
        for i,(p,s,y) in enumerate(records):
            evaluate(p,s,val[i],'Validation',NAMES[i%2],*TRAIN[i//2],8161,ms,levels[ms])
    del vi,records,val
    for scene,s in zip(NAMES,SOURCES):
        meta,keys,collisions=metadata(folder,s,'Test')
        assert not collisions and known.isdisjoint(keys)
        for j,err,seed in TEST:
            batch=read(folder,s,'Test',j,seed,err)
            assert batch[2]==keys
            p=model(batch[0])
            for ms in delays:
                signals=relay(meta,p,cut,ms)
                evaluate(p,signals,batch,'Test',scene,j,err,seed,ms,levels[ms])
                if ms==200:
                    print(scene,j,err,[(r['rule'],r['policy'],round(r['f1'],4),r['fp']) for r in rows[-8:] if r['rule'] in ('carry','distinct','combined')],flush=True)
            del batch
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
