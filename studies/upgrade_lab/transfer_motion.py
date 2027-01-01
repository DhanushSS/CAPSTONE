"""Test the new motion rule on the repository's older hybrid comparison."""
import csv
import sys
from pathlib import Path
import numpy as np
from intervals import inertial_bounds
from path_bounds import forward_motion
from transfer import clips,inject,PINS
from drift import auxiliary,project,primary,flags,references,AMP,INF


def run(folder,out):
    rows=[]
    for scene,seed in zip(PINS,(4267,5466)):
        pairs,meta=clips(folder,scene)
        refs,a,shift,seq,y,truth=zip(*(inject(p,scene,k) for k,p in enumerate(pairs)))
        values=auxiliary(a)
        obs=np.where(values==INF,INF,values+np.array(shift))
        pair=primary(seq,400)
        labels=np.array(y)
        truth=np.array(truth)
        # Public speed clips supply the motion shape. These extra observations,
        # labels, pair association, and every bias are simulated, not field data.
        target=np.asarray([p[0] for p in pairs])
        actual=np.diff(target,axis=1).reshape(len(pairs),20,10)
        rng=np.random.default_rng(seed)
        delta=actual+rng.integers(-20000,20001,size=actual.shape)
        present=rng.random(truth.shape)>=.10
        distance=target[:,1:].reshape(len(pairs),20,10).sum(2)//10
        distance+=rng.integers(-200000,200001,size=truth.shape)
        distance=np.where(rng.random(truth.shape)>=.10,distance,INF)
        base=references(refs)
        wide=project(base,obs,2*AMP)
        found={}
        for name,fit in [('wide',wide),('gradual',project(base,obs)),('constant',project(base,obs,0)),
                         ('forward_motion',forward_motion(obs,distance,delta,present,20000)),
                         ('motion_wide',inertial_bounds(wide,distance,delta,present,20000))]:
            assert fit.ok.all() and ((fit.low<=truth)&(truth<=fit.high)).all()
            h=flags(pair,fit,np.ones_like(labels))
            assert not (h&~labels).any()
            found[name]=(labels&h).sum(1)
            tp=int(found[name].sum())
            r=np.random.default_rng(4125)
            diff=found[name]-found["wide"]
            low,high=np.percentile(10*r.choice(diff,(5000,len(pairs))).mean(1),[2.5,97.5])
            rows.append(dict(scene=scene,method=name,pairs=len(pairs),faults=int(labels.sum()),
                hits=tp,recovery_pct=round(100*tp/int(labels.sum()),5),
                other=int((~labels).sum()),false=int((h&~labels).sum()),
                delta_pp_vs_wide=round(10*diff.mean(),4),low=round(low,4),high=round(high,4)))
        assert found['wide'].sum()=={'highway':1088,'urban':2910}[scene]
    with out.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
