"""Rebuild baselines and a portable forest on development data only."""
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"
from pathlib import Path
import gzip, json
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from advisory import LABELS,NAMES
from inputs import PARTS
from verdicttrace.lab import attribution,study
from verdicttrace_lab import PIN

KEYS=("original","prior_rf","logistic","mixed_rf","mixed_guard","extended","proposed")
def data(folder,k):
    with np.load(folder/(k+".npz"),allow_pickle=False) as f:
        out=dict(f)
    assert out["x"].shape==(PARTS[k]*120,len(NAMES))
    assert len(set(out["ids"]))==PARTS[k] and np.isfinite(out["x"]).all()
    return out

def top(est,x):
    scores=np.round(est.predict_proba(x),8)
    order=np.array(sorted(range(7),key=lambda k:LABELS[k]))
    pred=order[scores[:,order].argmax(1)]
    best=scores[np.arange(len(pred)),pred]
    return pred,best,5*pred+np.minimum(4,(5*best).astype(int))

def development(folder):
    packs={k:data(folder,k) for k in ("old_train","old_cal","fit","cal")}
    records,_=study.load(study.REFERENCE,PIN)
    models={"original":records[0]["models"]["five_seconds"]}
    ids=[v for a in packs.values() for v in a["ids"]]
    assert len(ids)==len(set(ids))
    for tag in ("prior_rf","logistic","mixed_rf","extended"):
        fit,cal=(packs["old_train"],packs["old_cal"]) if tag=="prior_rf" else (packs["fit"],packs["cal"])
        cols=len(NAMES) if tag=="extended" else 19
        if tag=="logistic":
            model=make_pipeline(StandardScaler(),LogisticRegression(C=1.,max_iter=2500))
        else:
            model=RandomForestClassifier(n_estimators=200,random_state=9137,max_depth=12,
                    min_samples_leaf=8,max_features="sqrt",n_jobs=1)
        model.fit(fit["x"][:,:cols],fit["y"])
        assert model.classes_.tolist()==list(range(7))
        pred,_,bins=top(model,cal["x"][:,:cols])
        n=np.bincount(bins,minlength=35)
        hits=np.bincount(bins,weights=pred==cal["y"],minlength=35)
        rel=np.where(n>=20,(hits+1)/(n+2),0.).round(8)
        models[tag]=model,cols,n,rel
    return models,set(ids)

def export(candidate,folder):
    model,_,n,rel=candidate
    trees=[]
    for estimator in model.estimators_:
        tr=estimator.tree_
        nodes=[]
        for i in range(tr.node_count):
            if tr.children_left[i]==-1:
                values=tr.value[i,0]
                assert abs(values.sum()-1.)<1e-9
                nodes.append([-1,*values.tolist()])
            else:
                nodes.append([int(tr.feature[i]),float(tr.threshold[i]),int(tr.children_left[i]),int(tr.children_right[i])])
        trees.append(nodes)
    obj=dict(schema="vt-advisory-1",classes=LABELS,features=NAMES,trees=trees,
             bins=[[int(cnt),float(r)] for cnt,r in zip(n,rel)])
    blob=json.dumps(obj,separators=(",",":"),allow_nan=False).encode("utf8")
    (folder/"model.json.gz").write_bytes(gzip.compress(blob,compresslevel=6,mtime=0))

def forecast(models,x,anchors_only=False):
    """The caller never passes a drive, generator key, observation time or labels."""
    results={}
    pred=[attribution.infer(models["original"],row[:19]) for row in x]
    results["original"]=tuple(np.asarray([LABELS.index(t[k]) if k=="forced" else t[k] for t in pred])
                               for k in ("forced","score","bin_size","confidence"))
    for tag in ("prior_rf","logistic","mixed_rf","extended"):
        model,width,n,rel=models[tag]
        y,score,b=top(model,x[:,:width])
        results[tag]=y,score,n[b],rel[b]
        if anchors_only and tag=="prior_rf":
            return results
    results["proposed"]=results["extended"]
    results["mixed_guard"]=results["mixed_rf"]
    return results
