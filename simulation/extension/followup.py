"""Evaluate the supplementary inputs on fresh paired drives with fixed contrasts."""
from pathlib import Path
import sys, json, hashlib
from random import Random
from unittest.mock import patch
from train import data, development, forecast
from evaluate import store, r, ci, div
from inputs import HERE, TEST, drives, scenes, road
from advisory import SD,SLOTS,LABELS,observe,read_model,predict
from witness import check,METHODS
import numpy as np

WPLAN="f4de4f0ee7bf8750b935c079577034ab0cff046b5d4cccc073e7460a5e249a5e"
MODES=("independent","one_biased","blind","copy_bias","common_bias")
BASES=("original","prior_rf","core")
SHARED=LABELS.index("shared")
BOOK={name:1<<i for i,name in enumerate(MODES)}

def session(k,i):
    if k=="route":
        return road.make(10000+i)
    split="holdout" if k=="smooth" else "transfer"
    with patch.object(drives,"key",lambda *q:scenes.key("extra-witness-v1",*q)),patch.dict(drives.SESSIONS,{split:120}):
        return drives.generate(split,i)

def primary(view,tick):
    seen={z.tick:z.state for z in drives.present(view,tick)}
    return (seen[tick-2],seen[tick]) if tick-2 in seen and tick in seen else None

def extra(d,tick,left,right,sign):
    """Only the simulator sees the physical state. Downstream logic sees packets."""
    rng=Random(f"extra-{d.session}-{tick}")
    base=(d.states[tick-2],d.states[tick])
    avg=[(x+y)/2. for x,y in zip(left,right)]
    sd=SD[d.axis]
    delays={m:rng.randint(4,44) for m in SLOTS}
    noise={m:[rng.gauss(0,sd) for _ in avg] for m in SLOTS}
    for mode in MODES:
        data={}
        for m in SLOTS:
            vals=base if mode in ("independent","one_biased") else avg
            delta=10*sd*sign if mode in ("copy_bias","common_bias") or (mode=="one_biased" and m=="A") else 0.
            eps=noise["A" if mode=="copy_bias" else m]
            data[m]=(delays[m],tuple(round(s+delta+e,6) for s,e in zip(vals,eps)))
        yield mode,data

def measure(pred,y,w):
    on=pred>=0
    wrong=on&(pred!=y)
    ans=w@on.reshape(-1,120).sum(1)
    err=w@wrong.reshape(-1,120).sum(1)
    risk=div(err,ans)
    coverage=ans/len(y)
    return dict(n=len(y),answers=int(ans[0]),errors=int(err[0]),coverage=r(coverage[0]),risk=r(risk[0]),
                coverage_ci=ci(coverage[1:]),risk_ci=ci(risk[1:]),
                shared_correct=int(((y==SHARED)&(pred==SHARED)).sum()),
                shared_total=int((y==SHARED).sum()),unanswered=int((~on).sum())),(risk,coverage)

def compare(a,b):
    d=a[0]-b[0]
    g=a[1]-b[1]
    return dict(risk_delta=r(d[0]),risk_ci=ci(d[1:]),coverage_delta=r(g[0]),coverage_ci=ci(g[1:]),
                criterion=bool(d[0]<0 and g[0]>=0))

def score(rows,j):
    w=np.random.default_rng(880763+j).multinomial(120,np.full(120,1/120),size=2000)
    w=np.vstack([np.ones(120,dtype=int),w])
    y=np.array([LABELS.index(z["truth"]) for z in rows])
    baselines={}
    state={}
    for key in BASES:
        p=np.array([-1 if z[key]=="unknown" else LABELS.index(z[key]) for z in rows])
        baselines[key],state[key]=measure(p,y,w)
    conditions={}
    for mode in MODES:
        conditions[mode]={}
        for method in METHODS:
            added=np.array([bool(z[method]&BOOK[mode]) for z in rows])
            assert np.all(p[added]==-1)
            v=np.where(added,SHARED,p)
            a,st=measure(v,y,w)
            a.update(extra=int(added.sum()),extra_wrong=int((added&(y!=SHARED)).sum()),
                     paired={b:compare(st,state[b]) for b in BASES})
            conditions[mode][method]=a
    return dict(baselines=baselines,conditions=conditions)

def follow(cache,folder):
    assert hashlib.sha256((HERE/"WITNESS_PLAN.md").read_bytes()).hexdigest()==WPLAN
    models,seen=development(cache)
    saved=read_model(folder/"model.json.gz")
    cut=json.loads((folder/"observers.json").read_bytes())["event_cut"]
    results=dict(protocol=WPLAN,conditions=MODES,bit_flags=BOOK,tests={})
    for k in TEST:
        seen.update(data(cache,k)["ids"])
    assert len(seen)==680
    for j,k in enumerate(TEST):
        rows=[]
        for i in range(120):
            d=session(k,i)
            assert d.session not in seen
            seen.add(d.session)
            x=np.array([observe(d.local,d.radio,d.axis,t*10) for t in range(1,121)])
            full=forecast(models,x,anchors_only=True)
            for idx,z in enumerate(x):
                tick=(idx+1)*10
                core=predict(saved,z)
                row=dict(session=d.session,axis=d.axis,second=idx+1,core=core["answer"],
                         reason=core["reason"],one=0,quorum=0,checked=0,timely=-1)
                for tag in ("original","prior_rf"):
                    p,_,n,q=full[tag]
                    row[tag]=LABELS[p[idx]] if z[8] and z[9] and n[idx]>=20 and q[idx]>=.8 else "unknown"
                if core["reason"]=="ambiguous":
                    left,right=primary(d.local,tick),primary(d.radio,tick)
                    if left and right:
                        for mode,sample in extra(d,tick,left,right,1 if i%4<2 else -1):
                            a=check(left,right,sample,d.axis,cut)
                            row["timely"]=a["timely"]
                            for name in METHODS:
                                row[name]+=BOOK[mode]*int(a[name])
                row["truth"]=d.truth[idx]
                rows.append(row)
        results["tests"][k]=score(rows,j)
        store(folder,"witness_"+k+".csv.gz",rows)
        z=results["tests"][k]
        print(k,[(v,o["answers"],o["errors"]) for v,o in z["baselines"].items()],flush=True)
        print([(tag,v["checked"]["answers"],v["checked"]["errors"]) for tag,v in z["conditions"].items()],flush=True)
    assert len(seen)==1040
    (folder/"witness.json").write_text(json.dumps(results,indent=2,sort_keys=True,allow_nan=False)+"\n")
    return results

if __name__=="__main__":
    follow(Path(sys.argv[1]),HERE/"results")
