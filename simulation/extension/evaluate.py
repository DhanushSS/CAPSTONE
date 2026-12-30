"""Evaluate the prespecified advisory comparison. No model or gate updates here."""
from pathlib import Path
import gzip, io, csv, json, platform, hashlib
from collections import Counter
from train import data, development, export, forecast, KEYS
import numpy as np
import sklearn
from inputs import PLAN, HERE, TEST
from advisory import LABELS, predict, read_model, decision

def r(x):
    return round(float(x),8) if np.isfinite(x) else None

def ci(a):
    good=a[np.isfinite(a)]
    return list(map(r,np.quantile(good,[.025,.975]))) if len(good) else None

def div(n,d):
    with np.errstate(divide="ignore",invalid="ignore"):
        return n/d

def store(folder,file,rows):
    buf=io.StringIO(newline="")
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    (folder/file).write_bytes(gzip.compress(buf.getvalue().encode(),compresslevel=6,mtime=0))

def metrics(y,out,eligible,guard,ties,w):
    p,s,n,q=out
    tags=np.array([decision(LABELS[a],b,c,d,guard) for a,b,c,d in zip(p,eligible,n,q)])
    accepted=tags=="answered"
    error=y!=p
    may_rank=eligible & (~np.isin(p,[0,5]) if guard else True)
    ranked=np.flatnonzero(may_rank)
    quota=len(y)//4
    equal=None
    if len(ranked)>=quota:
        chosen=ranked[np.lexsort((ties[ranked],-q[ranked]))][:quota]
        equal=dict(n=quota,errors=int(error[chosen].sum()),risk=r(error[chosen].mean()))
    positions=np.arange(len(y))//120
    counts=np.bincount(positions*49+y*7+p,minlength=(len(y)//120)*49).reshape(-1,49)
    mats=(w@counts).reshape(-1,7,7)
    f1=(2*np.diagonal(mats,axis1=1,axis2=2)/(mats.sum(axis=1)+mats.sum(axis=2))).mean(axis=1)
    ans=w@accepted.reshape(-1,120).sum(1)
    bad=w@(accepted & error).reshape(-1,120).sum(1)
    coverage=ans/len(y)
    risk=div(bad,ans)
    by_label={k:dict(total=int((y==i).sum()),answered=int((accepted&(y==i)).sum()),
                     errors=int((accepted&error&(y==i)).sum())) for i,k in enumerate(LABELS)}
    obj=dict(n=len(y),answers=int(ans[0]),errors=int(bad[0]),coverage=r(coverage[0]),risk=r(risk[0]),
             f1=r(f1[0]),confusion=mats[0].tolist(),by_label=by_label,reasons=dict(Counter(tags.tolist())),
             at_25=equal,coverage_ci=ci(coverage[1:]),risk_ci=ci(risk[1:]),f1_ci=ci(f1[1:]))
    return obj,tags,dict(f1=f1,coverage=coverage,risk=risk)

def paired(stats,accepted,out,y):
    results={}
    for tag in KEYS:
        if tag=="proposed":
            continue
        a=accepted["proposed"]=="answered"
        b=accepted[tag]=="answered"
        diffs={}
        for k in ("f1","risk","coverage"):
            diff=stats["proposed"][k]-stats[tag][k]
            diffs[k]=dict(delta=r(diff[0]),ci=ci(diff[1:]))
        for name,mask in [("both",a&b),("proposed_only",a&~b),("other_only",b&~a),("neither",~a&~b)]:
            diffs[name]=dict(n=int(mask.sum()),
                proposed_wrong=int((out["proposed"][0][mask]!=y[mask]).sum()) if name in ("both","proposed_only") else None,
                other_wrong=int((out[tag][0][mask]!=y[mask]).sum()) if name in ("both","other_only") else None)
        diffs["criterion"]=bool(diffs["risk"]["ci"] and diffs["risk"]["ci"][1]<0 and
                               diffs["risk"]["delta"]<0 and diffs["coverage"]["delta"]>=0)
        results[tag]=diffs
    return results

def evaluate(cache,folder):
    assert hashlib.sha256((HERE/"PLAN.md").read_bytes()).hexdigest()==PLAN
    models,seen=development(cache)
    export(models["extended"],folder)
    saved=read_model(folder/"model.json.gz")
    summary=dict(protocol=PLAN,versions=dict(python=platform.python_version(),numpy=np.__version__,
                 sklearn=sklearn.__version__),labels=LABELS,tests={})
    for j,k in enumerate(TEST):
        ds=data(cache,k)
        assert not set(ds["ids"])&seen
        seen.update(ds["ids"])
        x=ds["x"]
        out=forecast(models,x)
        complete=(x[:,8]>0)&(x[:,9]>0)
        ties=np.random.default_rng(198413+j).permutation(len(x))
        n=len(ds["ids"])
        w=np.random.default_rng(991540+j).multinomial(n,np.full(n,1/n),size=2000)
        w=np.vstack([np.ones(n,dtype=int),w])
        y=ds["y"]
        scores,stats,status={},{},{}
        for tag in KEYS:
            scores[tag],status[tag],stats[tag]=metrics(y,out[tag],complete,tag in ("mixed_guard","proposed"),ties,w)
        summary["tests"][k]=dict(scores=scores,paired=paired(stats,status,out,y))
        raw=[]
        for i,z in enumerate(x):
            d=dict(session=str(ds["ids"][i//120]),axis=str(ds["axes"][i//120]),second=i%120+1,
                   truth=LABELS[y[i]],eligible=int(complete[i]),tie=int(ties[i]))
            for tag in KEYS:
                p,s,n0,q=out[tag]
                d.update({tag:LABELS[p[i]],tag+"_reliability":q[i],tag+"_n":n0[i],tag+"_reason":status[tag][i]})
            # Validate the portable, data-only forest against sklearn at every checkpoint.
            a=predict(saved,z)
            assert (a["forced"],a["reason"],a["reliability"],a["samples"])==(
                d["proposed"],d["proposed_reason"],d["proposed_reliability"],d["proposed_n"])
            raw.append(d)
        store(folder,k+".csv.gz",raw)
        print(k,[(name,g["answers"],g["errors"],g["risk"],g["f1"]) for name,g in scores.items()],flush=True)
    assert len(seen)==680
    (folder/"classification.json").write_text(json.dumps(summary,indent=2,allow_nan=False,sort_keys=True)+"\n")
    return summary

if __name__=="__main__":
    import sys
    target=HERE/"results"
    target.mkdir(exist_ok=True)
    evaluate(Path(sys.argv[1]),target)
