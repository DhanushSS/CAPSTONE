"""Post-hoc stress check. Calibrate two complementary views using only highway validation."""
from pathlib import Path
import csv
import sys
import numpy as np
from v2x_history import (read, scores, choose_cut, weights, SOURCES, NAMES,
                          HistGradientBoostingClassifier)

NOISE = (0.,.05,.10,.20,.30)
VIEWS = [0,1,2,3,4,6,7,8,9,10,11]


def train_model(train,cols,n):
    x=np.vstack([b[0][:,cols] for b in train])
    y=np.concatenate([b[1] for b in train])
    weight=weights(train[0][2]+train[1][2])
    model=HistGradientBoostingClassifier(max_iter=n,max_leaf_nodes=12,learning_rate=.08,
                  min_samples_leaf=80,l2_regularization=1.,early_stopping=False,random_state=51)
    model.fit(x,y,sample_weight=np.tile(weight,len(train)//2)/(len(train)//2))
    return lambda x:model.predict_proba(x[:,cols])[:,1]


def run(folder,out):
    train=[read(folder,s,'Train',j) for j in NOISE for s in SOURCES[:2]]
    val=[read(folder,s,'Validation',j) for j in NOISE for s in SOURCES[:2]]
    a={k for batch in train for k in batch[2]}
    b={k for batch in val for k in batch[2]}
    assert a.isdisjoint(b)
    speed=train_model(train[:2],VIEWS,90)
    spread=train_model(train,list(range(26)),100)
    levels=[batch[1] for batch in val]
    c1=choose_cut([speed(t[0]) for t in val],levels)
    c2=choose_cut([spread(t[0]) for t in val],levels)
    def mix(x):
        # Either view can supply evidence. Divide by 3 to keep the default no-alert
        # cutoff of 1.01 available during validation. These are scores, not probabilities.
        return np.maximum(speed(x)/c1,spread(x)/c2)/3.
    assert min(c1,c2)>1/3
    c3=choose_cut([mix(t[0]) for t in val],levels)
    methods=[('speed_memory',speed,c1),('spread',spread,c2),('union',mix,c3)]
    rows=[]
    def evaluate(batch,part,scene,j,err):
        x,y,keys=batch
        w=weights(keys)
        for label,f,c in methods:
            h=f(x)>=c
            result=scores(y,h)
            if part=='Validation':
                assert result['fpr']<=.01
            rows.append(dict(split=part,scene=scene,jitter_m=j,channel_noise=err,method=label,
                    cutoff=c,**result,weighted_f1=scores(y,h,w)['f1']))
            print(part,scene,j,err,label,round(result['f1'],4),result['fp'],flush=True)
    for i,batch in enumerate(val):
        evaluate(batch,'Validation',NAMES[i%2],NOISE[i//2],0.)
    del train,val
    for name,s in zip(NAMES,SOURCES):
        for j,err in [(0.,0.),(.10,0.),(.10,.10)]:
            batch=read(folder,s,'Test',j,channel_noise=err)
            assert a.isdisjoint(batch[2]) and b.isdisjoint(batch[2])
            evaluate(batch,'Test',name,j,err)
            del batch
    with out.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
