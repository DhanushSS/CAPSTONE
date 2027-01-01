"""Follow-up study. Only aggregates are exported."""
from pathlib import Path
import sys,csv
import numpy as np
from collections import defaultdict
from relay import relay
LAB=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(LAB))
from v2x_joint import read,train_model,TRAIN,TEST,NAMES,SOURCES,weights,scores,choose_cut
from v2x_history import data

def metadata(folder,source,split):
    meta,keys=[],[]
    identity=defaultdict(set)
    for rx,inbox in enumerate(data.cam_files(folder/source.filename,split,source)):
        for obs,_,key in inbox:
            meta.append((obs.received_ns,obs.sent_ns,obs.alias,rx))
            keys.append(key)
            identity[obs.alias].add(key[0])
    return meta,keys,sum(len(v)>1 for v in identity.values())

def select(rows,method,cut):
    # Immediate decisions fixed. Rank the other alerts by the auxiliary score.
    joined=[np.where(p>=cut,2.,extra[method]) for p,extra,y in rows]
    options=np.unique(np.concatenate(joined+[[1.01,cut]]))
    options=options[(options>=cut)&(options<=1.01)]
    obj=np.zeros(len(options))
    good=np.ones(len(options),dtype=bool)
    for pred,(_,_,y) in zip(joined,rows):
        tp=y.sum()-np.searchsorted(np.sort(pred[y]),options)
        fp=(~y).sum()-np.searchsorted(np.sort(pred[~y]),options)
        obj+=2*tp/(tp+fp+y.sum())
        good&=fp<=.01*(~y).sum()
    return float(options[good&(obj==obj[good].max())][-1])

def run(folder,out):
    def batches(part,seed):
        return [read(folder,s,part,j,seed,err) for j,err in TRAIN for s in SOURCES[:2]]
    train=batches('Train',3193)
    val=batches('Validation',8161)
    known={k for batch in train for k in batch[2]}
    other={k for batch in val for k in batch[2]}
    assert known.isdisjoint(other)
    known|=other
    model=train_model(train,list(range(26)),100)
    cut=choose_cut([model(x) for x,y,k in val],[y for x,y,k in val])
    del train
    with (LAB/'results/v2x_joint.csv').open() as f:
        prior={(a['split'],a['scene'],float(a['jitter_m']),float(a['channel_noise']),int(a['seed'])):a
               for a in csv.DictReader(f) if a['method']=='joint_spread'}
    rows=[]
    def evaluate(batch,info,part,scene,j,err,seed,ms,thresholds,p,signals):
        x,y,ids=batch
        meta,keys,collisions=info
        assert ids==keys
        w=weights(ids)
        baseline=p>=cut
        expected=prior[part,scene,j,err,seed]
        assert float(expected['cutoff'])==cut
        assert int(expected['tp'])==(y&baseline).sum() and int(expected['fp'])==((~y)&baseline).sum()
        for rule,arr in [('immediate',np.zeros_like(p)),*signals.items()]:
            for policy in ['matched','calibrated']:
                level=cut if policy=='matched' or rule=='immediate' else thresholds[rule]
                decisions=baseline|(arr>=level)
                numbers=scores(y,decisions)
                if policy=='calibrated' and part=='Validation':
                    assert numbers['fpr']<=.01
                rows.append(dict(split=part,scene=scene,position_error_m=j,channel_error=err,
                      seed=seed,delay_ms=ms,rule=rule,policy=policy,base_cut=cut,extra_cut=level,
                      **numbers,weighted_f1=scores(y,decisions,w)['f1'],
                      additional_tp=int((~baseline&decisions&y).sum()),
                      additional_fp=int((~baseline&decisions&~y).sum()),
                      alias_collisions=collisions))
    valinfo=[metadata(folder,s,'Validation') for s in SOURCES[:2]]
    delays=(200,1000)
    levels={}
    for ms in delays:
        records=[]
        for i,(x,y,k) in enumerate(val):
            meta,keys,_=valinfo[i%2]
            assert k==keys
            p=model(x)
            records.append((p,relay(meta,p,cut,ms),y))
        levels[ms]={key:select(records,key,cut) for key in records[0][1]}
        print('Thresholds',ms,cut,levels[ms],flush=True)
        for i,(p,signals,y) in enumerate(records):
            evaluate(val[i],valinfo[i%2],'Validation',NAMES[i%2],*TRAIN[i//2],8161,ms,levels[ms],p,signals)
    del val,records,valinfo
    for scene,s in zip(NAMES,SOURCES):
        info=metadata(folder,s,'Test')
        assert known.isdisjoint(info[1])
        print(scene,len(info[1]),'alias collisions',info[2],flush=True)
        for j,err,seed in TEST:
            batch=read(folder,s,'Test',j,seed,err)
            p=model(batch[0])
            for ms in delays:
                signals=relay(info[0],p,cut,ms)
                evaluate(batch,info,'Test',scene,j,err,seed,ms,levels[ms],p,signals)
                if ms==200:
                    print(scene,j,err,[(r['rule'],round(r['f1'],4),r['fp']) for r in rows[-10:] if r['policy']=='calibrated'],flush=True)
            del batch
    with out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
