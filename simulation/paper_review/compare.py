"""Reproduce additional comparisons from an extracted VerdictTrace_Validation.zip project."""
import os
for k in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ[k]="1"
from pathlib import Path
from collections import defaultdict
import json,sys,platform,hashlib,gzip
from unittest.mock import patch
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(ROOT))
import verdicttrace_lab as cli
import observer_study as obs
from verdicttrace.lab import attribution as a,drives,study
from verdicttrace import ghosttrace
from verdicttrace.sim import scenes

R=2000
L=list(drives.CAUSES)
C=len(L)
H="V5"
def metric(x):
    return None if not np.isfinite(x) else round(float(x),7)
def interval(stat):
    v=np.asarray(stat)
    v=v[np.isfinite(v)]
    return list(map(metric,np.quantile(v,[.025,.975]))) if len(v)>0 else None
def division(a,b):
    with np.errstate(divide="ignore",invalid="ignore"):
        return a/b

def extract(rows):
    return np.array([r["x"] for r in rows]),np.array([L.index(r["truth"]) for r in rows])
def forecast(model,x):
    probs=model.predict_proba(x)
    # Same tie break as the stored model, highest rounded score then class name.
    scores=np.round(probs,8)
    order=sorted(range(C),key=lambda i:L[int(model.classes_[i])])
    cols=np.array(order)[scores[:,order].argmax(1)]
    best=scores[np.arange(len(x)),cols]
    guess=model.classes_[cols]
    return guess,best,guess*5+np.minimum(4,(best*5).astype(int))
def boot_weights(count,seed):
    return np.random.default_rng(seed).multinomial(count,np.full(count,1/count),size=R)
def evaluate(name,y,p,conf,eligible,w,tie):
    n=len(y)
    groups=np.arange(n)//120
    m=n//120
    cm=np.bincount(groups*C*C+y*C+p,minlength=m*C*C).reshape(m,-1)
    mats=np.vstack([cm.sum(0),w@cm]).reshape(-1,C,C)
    correct=np.diagonal(mats,axis1=1,axis2=2)
    f1=(2*correct/(mats.sum(1)+mats.sum(2))).mean(1)
    kept=eligible&(conf>=.8)
    idx=np.flatnonzero(eligible)
    forced_rank=idx[np.lexsort((tie[idx],-conf[idx]))]
    assert len(forced_rank)>=n//4
    matched=forced_rank[:n//4]
    summary_by_drive=np.stack([np.bincount(groups,weights=v,minlength=m) for v in
                             (kept,kept&(p!=y),np.isin(np.arange(n),matched),np.isin(np.arange(n),matched)&(p!=y))],1)
    k,e,k25,e25=np.vstack([summary_by_drive.sum(0),w@summary_by_drive]).T
    risk=division(e,k)
    risk25=division(e25,k25)
    cov=k/n
    out=dict(windows=n,drives=m,correct_forced=int((y==p).sum()),accuracy=metric((y==p).mean()),
             macro_f1=metric(f1[0]),f1_ci=interval(f1[1:]),coverage=metric(cov[0]),
             answered=int(k[0]),errors=int(e[0]),risk=metric(risk[0]),risk_ci=interval(risk[1:]),
             coverage_ci=interval(cov[1:]),equal_n=int(k25[0]),equal_errors=int(e25[0]),
             equal_risk=metric(risk25[0]),confusion=mats[0].tolist(),
             calibration_ece=a.calibration_error(conf,(p==y).astype(int)))
    return out,dict(macro_f1=f1,coverage=cov,risk=risk,equal_risk=risk25)

def classify():
    records,_=study.load(study.REFERENCE,cli.PIN)
    models=records[0]["models"]
    train,cal=a.rows("train"),a.rows("calibration")
    xx,yy=extract(train)
    cx,cy=extract(cal)
    fitted={}
    for k,est in [
        ("Majority",DummyClassifier(strategy="most_frequent")),
        ("Logistic",make_pipeline(StandardScaler(),LogisticRegression(max_iter=2500,C=1.0))),
        ("CART",DecisionTreeClassifier(max_depth=6,min_samples_leaf=32,random_state=9137)),
        ("AvailabilityRF",RandomForestClassifier(n_estimators=200,max_depth=12,min_samples_leaf=8,random_state=9137,n_jobs=1)),
        ("RF",RandomForestClassifier(n_estimators=200,max_depth=12,min_samples_leaf=8,random_state=9137,n_jobs=1))]:
        cols=[2,3,6,7,8,9,13,14,17,18] if k=="AvailabilityRF" else list(range(19))
        est.fit(xx[:,cols],yy)
        p,b,idx=forecast(est,cx[:,cols])
        counts=np.bincount(idx,minlength=35)
        ok=np.bincount(idx,weights=p==cy,minlength=35)
        rel=np.where(counts>=20,(ok+1)/(counts+2),0.).round(8)
        fitted[k]=est,cols,rel
    result={}
    predictions=[]
    seen={r['session'] for r in train+cal}
    assert len(seen)==120
    for j,(split,fresh) in enumerate([("holdout",False),("transfer",False),("holdout",True),("transfer",True)]):
        test=("new_" if fresh else "original_")+split
        if fresh:
            with patch.object(drives,"key",lambda *items:scenes.key("paper-audit-v1",*items)),patch.dict(drives.SESSIONS,{split:80}):
                data=a.rows(split)
        else:
            data=a.rows(split)
        tokens={r['session'] for r in data}
        assert not tokens & seen and len(tokens)==(80 if fresh else 40)
        seen.update(tokens)
        x,y=extract(data)
        elig=(x[:,8]>0)&(x[:,9]>0)
        wt=boot_weights(len(tokens),73300+j)
        tie=np.random.default_rng(2710+j).permutation(len(y))
        stats,samples,chosen={},{},{}
        for tag,model in [("V1",models["one_second"]),("V5",models["five_seconds"])]:
            pred=[a.infer(model,r['x']) for r in data]
            p=np.array([L.index(v["forced"]) for v in pred])
            conf=np.array([v["confidence"] for v in pred])
            chosen[tag]=(p,conf)
            stats[tag],samples[tag]=evaluate(tag,y,p,conf,elig,wt,tie)
            if not fresh:
                ref=records[0]['attribution'][split]['one_second' if tag=='V1' else 'five_seconds']
                assert abs(ref["forced_macro_f1"]-stats[tag]["macro_f1"])<.000002
                assert stats[tag]["errors"]==ref['primary']['errors'] and stats[tag]["answered"]==ref['primary']['n']
        for k,(est,cols,rel) in fitted.items():
            p,b,idx=forecast(est,x[:,cols])
            chosen[k]=(p,rel[idx])
            stats[k],samples[k]=evaluate(k,y,p,rel[idx],elig,wt,tie)
        both={}
        for k,(p,c) in chosen.items():
            v5,base=chosen['V5']
            co=elig&(base>=.8)&(c>=.8)
            both[k]=dict(n=int(co.sum()),vt_wrong=int((co&(v5!=y)).sum()),other_wrong=int((co&(p!=y)).sum()),
                         both_wrong=int((co&(p!=y)&(v5!=y)).sum()))
        for i,r in enumerate(data):
            predictions.append(dict(split=test,session=r['session'],second=r['second'],truth=r['truth'],eligible=bool(elig[i]),
                         tie=int(tie[i]),pred={k:[L[v[i]],float(c[i])] for k,(v,c) in chosen.items()}))
        diffs={}
        for k in samples:
            if k==H:continue
            diffs[k]={}
            for what,v in samples[H].items():
                d=v-samples[k][what]
                diffs[k][what]=dict(difference=metric(d[0]),ci=interval(d[1:]))
        result[test]=dict(metrics=stats,vt5_minus_other=diffs,common_accepted=both)
        print(test,[(k,r["macro_f1"],r["answered"],r["errors"],r["equal_errors"]) for k,r in stats.items()],flush=True)
    assert len(seen)==360
    encoded=''.join(json.dumps(row,separators=(',',':'))+'\n' for row in predictions)
    Path(__file__).with_name('predictions.jsonl.gz').write_bytes(gzip.compress(encoded.encode(),mtime=0))
    return result

def observation():
    rec=ghosttrace.read_verified(obs.REFERENCE,pin=obs.PIN,public_key=obs.KEY)
    labels=rec[-1]["answers"]
    seeds=rec[0]["seeds"]
    methods=["first","identity","source","unanimous"]
    bins=defaultdict(lambda:defaultdict(list))
    for block in rec[1:-1]:
        if block["seed"] not in seeds:continue
        for c in block["cases"]:
            y=labels[c["event"]]=="genuine"
            for row in c["conditions"]:
                v=row['verdicts']
                eligible=v["members"]["admitted"]
                def answer(k):
                    return {"oppose":False,"support":True}.get(v[k]["status"])
                votes=[eligible[s] for s in sorted(eligible)]
                policy=[votes[0] if votes else None,answer("members"),answer("sources"),
                        votes[0] if len(votes)==4 and len(set(votes))==1 else None]
                bins[row["mode"]][(block["seed"],block["group"],c["pair"])].append((y,policy,c["input_digest"]))
    result={}
    weights=boot_weights(180,78578)
    for mode,pairs in bins.items():
        assert len(pairs)==360
        by_drive=defaultdict(lambda:np.zeros((4,3),int))
        for (seed,group,pair),items in pairs.items():
            assert len(items)==2 and items[0][0]!=items[1][0] and items[0][2]==items[1][2]
            for k in range(4):
                a=sum(x[k]!=None for y,x,_ in items)
                e=sum(x[k]!=None and x[k]!=y for y,x,_ in items)
                by_drive[(seed,group)][k]+=[a,e,int(a==2 and e==0)]
        A=np.asarray(list(by_drive.values()))
        assert A.shape==(180,4,3)
        sums=A.sum(0)
        boot=weights@A[:,:,2]/360
        result[mode]={}
        for k,name in enumerate(methods):
            a,e,r=map(int,sums[k])
            result[mode][name]=dict(n=720,answered=a,wrong=e,abstained=720-a,pairs=360,resolved=r,
                                  coverage=metric(a/720),risk=metric(e/a) if a else None,
                                  pair_fraction=metric(r/360),pair_ci=interval(boot[:,k]),
                                  source_minus_method_ci=interval(boot[:,2]-boot[:,k]))
    return result

if __name__=="__main__":
    folder=Path(__file__).resolve().parent
    assert hashlib.sha256((folder/'protocol.md').read_bytes()).hexdigest()=="b768b8ec2294491bec0e1e8b9ea46b297b3aed08996a22fd3208f446b5ea14b1"
    out=dict(python=platform.python_version(),numpy=np.__version__,sklearn=sklearn.__version__,label_order=L,
             comparisons=classify(),observer=observation())
    (folder/'additional.json').write_text(json.dumps(out,allow_nan=False,indent=2,sort_keys=True)+'\n')
