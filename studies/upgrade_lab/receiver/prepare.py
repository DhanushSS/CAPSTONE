"""Re-fit the frozen joint-spread detector. Only derived scores are cached locally."""
from pathlib import Path
import argparse,csv,json,random,sys
from dataclasses import replace
import numpy as np
HERE=Path(__file__).resolve().parent
LAB=HERE.parent
sys.path.insert(0,str(LAB))
from v2x_joint import TRAIN,TEST,read,train_model,choose_cut,NAMES,SOURCES,weights
from v2x_history import get_features,data


def load_scene(folder,src,split,jitter,seed,err,streams=None):
    noise,other=random.Random(seed),random.Random(seed+343)
    offsets,distort={},{}
    seq,truth,ids,fields=[],[],[],[]
    if streams is None: streams=data.cam_files(folder/src.filename,split,src)
    for rx,stream in enumerate(streams):
        past, peaks, history, dwell = {}, {}, {}, {}
        for obs,label,k in stream:
            if jitter:
                if k not in offsets:
                    offsets[k]=(noise.uniform(-jitter,jitter),noise.uniform(-jitter,jitter))
                dx,dy=offsets[k]
                obs=replace(obs,x=obs.x+dx,y=obs.y+dy)
            if err:
                if k not in distort:
                    distort[k]=(other.uniform(-err,err),other.uniform(-err,err))
                dv,da=distort[k]
                obs=replace(obs,speed=max(0.,obs.speed+dv),accel=obs.accel+da)
            seq.append(get_features(obs,past,peaks,history,dwell))
            truth.append(label)
            ids.append(k)
            fields.append((rx,obs.alias,obs.sent_ns,obs.received_ns))
    return np.asarray(seq),np.asarray(truth,dtype=bool),ids,np.asarray(fields,dtype=np.int64)


def fit(folder):
    train=[read(folder,s,'Train',j,3193,e) for j,e in TRAIN for s in SOURCES[:2]]
    original=set(k for x,y,keys in train for k in keys)
    for i,b in enumerate(train):
        assert b[2]==train[i%2][2]
    model=train_model(train,list(range(26)),100)
    del train
    validation=[]
    for j,e in TRAIN:
        for scene,src in zip(NAMES[:2],SOURCES[:2]):
            x,y,k,m=load_scene(folder,src,'Validation',j,8161,e)
            assert original.isdisjoint(k)
            validation.append(('Validation',scene,j,e,8161,model(x),y,k,m,x[:,0].copy()))
    known=original|{key for b in validation for key in b[7]}
    cut=choose_cut([b[5] for b in validation],[b[6] for b in validation])
    return model,cut,known,validation


def save(dest,rows,prior,cut,split,name,j,e,seed,p,y,keys,meta,speed):
    key=(split,name,j,e,seed)
    if key in prior:
        ref=prior[key]
        assert cut==float(ref['cutoff'])
        assert (int(((p>=cut)&y).sum()),int(((p>=cut)&~y).sum()))==(int(ref['tp']),int(ref['fp']))
    fname=f'{split}_{name}_{j:g}_{e:g}_{seed}.npz'
    ids={}
    order=np.fromiter((ids.setdefault(k,len(ids)) for k in keys),np.int64,len(keys))
    np.savez(dest/fname,p=p,y=y,meta=meta,speed=speed,weights=weights(keys),broadcast=order)
    entry=dict(file=fname,split=split,scene=name,jitter=j,error=e,seed=seed,n=len(y),broadcasts=len(ids),cut=cut)
    rows.append(entry)
    print(fname,len(y),flush=True)


def run(folder,dest):
    dest.mkdir(parents=True,exist_ok=False)
    with (LAB/'results/v2x_joint.csv').open() as f:
        prior={(r['split'],r['scene'],float(r['jitter_m']),float(r['channel_noise']),int(r['seed'])):r
               for r in csv.DictReader(f) if r['method']=='joint_spread'}
    model,cut,known,val=fit(folder)
    manifest=[]
    def snapshot():
        (dest/'manifest.json').write_text(json.dumps(manifest,indent=2))
    for b in val:
        save(dest,manifest,prior,cut,*b)
    del val
    snapshot()
    sources=zip(NAMES,SOURCES)
    for scene,src in sources:
        for j,e,seed in TEST:
            x,y,k,meta=load_scene(folder,src,'Test',j,seed,e)
            if not known.isdisjoint(k):
                raise ValueError('Overlap with training or validation keys')
            save(dest,manifest,prior,cut,'Test',scene,j,e,seed,model(x),y,k,meta,x[:,0])
            del x,y,k,meta
            snapshot()


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Keep assertions enabled')
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('folder',type=Path)
    a.add_argument('dest',type=Path)
    args=a.parse_args()
    run(args.folder,args.dest)
