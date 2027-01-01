"""Final exploratory check. Train with simultaneous speed, acceleration and position noise.
Do not tune on the Test results. The final two joint-noise draws use new seeds.
"""
import csv
from pathlib import Path
import sys
import numpy as np
from v2x_blend import train_model, VIEWS
from v2x_history import read, scores, weights, choose_cut, NAMES, SOURCES

TRAIN = ((0.,0.),(.10,0.),(.10,.10),(.20,.20),(.05,.05))
TEST = ((0.,0.,25711),(.10,0.,25711),(.10,.10,25711))
EXTRA = ((.10,.10,55171),(.10,.10,77234))


def run(folder,dest):
    def cohort(part,seed):
        return [read(folder,src,part,jitter,seed,noise) for jitter,noise in TRAIN for src in SOURCES[:2]]
    train=cohort('Train',3193)
    val=cohort('Validation',8161)
    a={k for batch in train for k in batch[2]}
    b={k for batch in val for k in batch[2]}
    assert a.isdisjoint(b)
    for cohort in [train,val]:
        for i in range(2,len(cohort)):
            assert cohort[i][2]==cohort[i%2][2]
    models={}
    for name,cols in [('joint_speed',VIEWS),('joint_spread',list(range(26)))]:
        model=train_model(train,cols,100)
        cut=choose_cut([model(batch[0]) for batch in val],[batch[1] for batch in val])
        models[name]=(model,cut)
    rows=[]
    def evaluate(batch,part,scene,j,err,seed):
        x,y,keys=batch
        w=weights(keys)
        for label,(f,c) in models.items():
            h=f(x)>=c
            result=scores(y,h)
            if part=='Validation':
                assert result['fpr']<=.01
            rows.append(dict(split=part,scene=scene,jitter_m=j,channel_noise=err,seed=seed,method=label,
                    cutoff=c,**result,weighted_f1=scores(y,h,w)['f1']))
            print(part,scene,j,err,seed,label,round(result['f1'],5),result['fp'],flush=True)
    for i,batch in enumerate(val):
        evaluate(batch,'Validation',NAMES[i%2],*TRAIN[i//2],8161)
    del train,val,cohort
    for name,s in zip(NAMES,SOURCES):
        for j,err,seed in (TEST+EXTRA if 'stop' in name else TEST):
            batch=read(folder,s,'Test',j,seed,err)
            assert a.isdisjoint(batch[2]) and b.isdisjoint(batch[2])
            evaluate(batch,'Test',name,j,err,seed)
            del batch
    with dest.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
