"""Two-stream retrospective review, limited to samples taken by the original tick."""
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"
from pathlib import Path
from collections import Counter
from unittest.mock import patch
from hashlib import sha256
import csv,gzip,io,json,sys
import numpy as np
from bias_simulation import prepare, HERE, ROOT, prior_ids, GROUPS, LABELS, drives, road, scenes, channels,predict
from score import interval
from score import num
PLAN="58872b3f93ea5c9f8d919fcd6d7c7192e656846b9b45ecc62cf6cf3466d1a2e6"
LIMITS=(40,50,60,80,100)
TEST=("changed","route")

def review(model,left,right,axis,tick,limits=(40,100)):
    """Only two timed streams are accepted. Do not overwrite an earlier answer."""
    from features import observe
    from bias_simulation import visible
    if tuple(limits)[0]!=40 or any(q not in LIMITS for q in limits):
        raise ValueError("invalid review budget")
    # Never inspect anything sampled after the checkpoint.
    clipped=tuple(tuple(z for z in stream if tick-50<=z.tick<=tick) for stream in (left,right))
    out={}
    cache={}
    for q in limits:
        if q>40 and out[40]["answer"]!="unknown":
            out[q]=out[40]
            continue
        views=[visible(s,tick,q) for s in clipped]
        x=observe(*views,axis,tick)
        if x not in cache:
            cache[x]=predict(model,x)
        out[q]=cache[x]
    return out

def session(group,i):
    if group not in TEST or not 0<=i<120:
        raise ValueError("invalid group or index")
    if group=="route":
        return road.make(40000+i)
    with patch.object(drives,"key",lambda *p:scenes.key("vt-budget-confirm-1",*p)),patch.dict(drives.SESSIONS,{"transfer":120}):
        return drives.generate("transfer",i)

def stats(rows,j):
    w=np.random.default_rng(593521+j).multinomial(120,np.full(120,1/120),size=2000)
    w=np.vstack([np.ones(120,dtype=int),w])
    truth=np.array([r["truth"] for r in rows])
    first=np.array([r["ms40"] for r in rows])
    out={}
    for q in LIMITS:
        answer=np.array([r[f"ms{q}"] for r in rows])
        assert np.all(answer[first!="unknown"]==first[first!="unknown"])
        assert not np.isin(answer,["normal","shared"]).any()
        answered=answer!="unknown"
        wrong=answered&(answer!=truth)
        extra=answered&(first=="unknown")
        n,bad,add,err=(w@a.reshape(-1,120).sum(1) for a in (answered,wrong,extra,extra&wrong))
        with np.errstate(divide="ignore",invalid="ignore"):
            added_risk=err/add
        out[str(q)]=dict(answers=int(n[0]),wrong=int(bad[0]),total=len(rows),coverage=num(n[0]/len(rows)),
                         unanswered=int(len(rows)-n[0]),overall_error=num(bad[0]/n[0]),
                         extra=int(add[0]),new_wrong=int(err[0]),coverage_gain=num(add[0]/len(rows)),
                         gain_ci=interval(add[1:]/len(rows)),new_error=num(added_risk[0]),error_ci=interval(added_risk[1:]),
                         new_by_pattern={k:dict(n=int((extra&(truth==k)).sum()),wrong=int((extra&wrong&(truth==k)).sum())) for k in LABELS})
    main=out["100"]
    out["criterion"]=bool(main["coverage_gain"]>=.05 and main["new_error"] is not None and main["new_error"]<=.01)
    return out

def run(folder):
    if sha256((HERE/"REVIEW_PLAN.md").read_bytes()).hexdigest()!=PLAN:
        raise ValueError("changed analysis plan")
    model,_=prepare()
    used=prior_ids()
    for g in GROUPS:
        with gzip.open(folder/(g+".csv.gz"),"rt") as f:
            used.update(q["session"] for q in csv.DictReader(f))
    assert len(used)==1080
    results={"protocol":PLAN,"groups":{}}
    for j,k in enumerate(TEST):
        rows=[]
        for i in range(120):
            d=session(k,i)
            assert d.session not in used
            used.add(d.session)
            for sec in range(1,121):
                values=review(model,d.local,d.radio,d.axis,sec*10,LIMITS)
                rows.append(dict(session=d.session,second=sec,axis=d.axis,
                       **{f"ms{q}":values[q]["answer"] for q in LIMITS},
                       reason40=values[40]["reason"],reason100=values[100]["reason"],truth=d.truth[sec-1]))
        z=stats(rows,j)
        results["groups"][k]=z
        stream=io.StringIO(newline="")
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        (folder/("review_"+k+".csv.gz")).write_bytes(gzip.compress(stream.getvalue().encode(),mtime=0))
        print(k,[(q,z[str(q)]["answers"],z[str(q)]["wrong"]) for q in LIMITS],z["criterion"],flush=True)
    assert len(used)==1320
    (folder/"review.json").write_text(json.dumps(results,sort_keys=True,indent=2,allow_nan=False)+"\n")
    return results

if __name__=="__main__":
    run(Path(sys.argv[1]))
