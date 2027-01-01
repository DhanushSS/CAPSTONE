"""Follow-up to the point-coordinate stress failure. No identifiers as predictors."""
import sys
from collections import deque
from pathlib import Path
import csv
import numpy as np
from v2x_study import (features, replace, data, random, HORIZON, weights, choose_cut,
                        scores, HistGradientBoostingClassifier, NAMES, SOURCES, ROOT,
                        tree_score, json)

def get_features(obs, past, peaks, history, dwell):
    x = features(obs,past,peaks,history)
    seq = dwell.setdefault(obs.alias,deque())
    if obs.speed>=.2 or not x[2]:
        seq.clear()
    while seq and obs.received_ns-seq[0][0]>HORIZON:
        seq.popleft()
    if obs.speed<.2:
        seq.append((obs.received_ns,obs.x,obs.y,x[12] if seq else 0))
    if len(seq)<2:
        return x+(0.,)*10
    _,xs,ys,steps = zip(*seq)
    steps=steps[1:]
    radii = [(s-obs.x)**2 + (t-obs.y)**2 for s,t in zip(xs,ys)]
    return x+(len(seq),max(xs)-min(xs),max(ys)-min(ys),sum(steps)/len(steps),
              max(steps),sum(radii)/len(seq),max(radii),
              *(sum(z<=c for z in steps)/len(steps) for c in (.05,.15,.30)))


def read(folder,spec,split,jitter,seed=25711,channel_noise=0.):
    other = random.Random(seed+343)
    distort = {}
    noise = random.Random(seed)
    offsets, x, y, keys = {}, [], [], []
    for messages in data.cam_files(folder/spec.filename,split,spec):
        past, peaks, history, dwell = {}, {}, {}, {}
        for obs,label,k in messages:
            if jitter:
                if k not in offsets:
                    offsets[k] = (noise.uniform(-jitter,jitter),noise.uniform(-jitter,jitter))
                dx,dy = offsets[k]
                obs=replace(obs,x=obs.x+dx,y=obs.y+dy)
            if channel_noise:
                if k not in distort:
                    distort[k]=(other.uniform(-channel_noise,channel_noise),
                                other.uniform(-channel_noise,channel_noise))
                dv,da=distort[k]
                obs=replace(obs,speed=max(0.,obs.speed+dv),accel=obs.accel+da)
            x.append(get_features(obs,past,peaks,history,dwell))
            y.append(label)
            keys.append(k)
    return np.asarray(x),np.asarray(y,dtype=bool),keys


def run(folder, dest):
    noise_levels = (0.,.05,.10,.20,.30)
    train=[read(folder,src,'Train',j) for j in noise_levels for src in SOURCES[:2]]
    val=[read(folder,src,'Validation',j) for j in noise_levels for src in SOURCES[:2]]
    seen={k for b in train for k in b[2]}
    vk={k for b in val for k in b[2]}
    assert seen.isdisjoint(vk)
    seen |= vk
    wf = weights(train[0][2]+train[1][2])
    X = np.vstack([b[0] for b in train])
    y = np.concatenate([b[1] for b in train])
    w = np.tile(wf,len(noise_levels))/len(noise_levels)
    for k in range(2,len(train)):
        assert train[k][2] == train[k%2][2]
    saved=json.loads((ROOT/'simulation/results/models.json').read_text())
    tree=saved['trees']['five_seconds']
    model={'recalibrated':lambda x:np.array([tree_score(tree,row[:7]) for row in x])}
    for name, cols in [('spread',list(range(26))),
                        ('pooled_only',[0,1,2,3,4,6,7,8,9,10,11,14,15]+list(range(16,26)))]:
        fit=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=12,learning_rate=.08,
                min_samples_leaf=80,l2_regularization=1.,early_stopping=False,random_state=51)
        fit.fit(X[:,cols], y, sample_weight=w)
        model[name]=lambda a,m=fit,c=cols:m.predict_proba(a[:,c])[:,1]
    levels=[batch[1] for batch in val]
    cuts={name:choose_cut([predict(b[0]) for b in val], levels) for name,predict in model.items()}
    rows=[]
    def evaluate(batch, split, scene, jitter, seed):
        x,y,keys = batch
        weight=weights(keys)
        for name,predict in model.items():
            flags=predict(x)>=cuts[name]
            result=scores(y,flags)
            if split=='Validation':
                assert result['fpr']<=.01
            rows.append(dict(split=split,scene=scene,jitter_m=jitter,seed=seed,method=name,
                             cutoff=cuts[name],**result,weighted_f1=scores(y,flags,weight)['f1']))
            print(split,scene,jitter,seed,name,round(result['f1'],5),result['fp'],flush=True)
    for i,batch in enumerate(val):
        evaluate(batch,'Validation',NAMES[i%2],noise_levels[i//2],25711)
    del train, val, X, y
    for scene,src in zip(NAMES,SOURCES):
        # Two more realizations of the 10 cm test for each stop scenario.
        for j,seed in ([(0.,25711),(.10,25711)]+([(.20,25711),(.10,443),(.10,553)] if 'stop' in scene else [])):
            batch=read(folder,src,'Test',j,seed)
            assert seen.isdisjoint(batch[2])
            evaluate(batch,'Test',scene,j,seed)
            del batch
    with dest.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
