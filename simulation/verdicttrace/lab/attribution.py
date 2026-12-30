"""Selective causal-pattern model. Input is a vector of already visible features."""
from collections import Counter, defaultdict
from time import perf_counter_ns
from random import Random
from ..bench.models import fit_tree, tree_score
from . import drives

LEVELS = (0., .6, .7, .8, .9, .95)
MIN_CONFIDENCE = .8


def rows(split):
    return [r for i in range(drives.SESSIONS[split]) for r in drives.windows(drives.generate(split,i))]


def ranking(model,x):
    scores = {c:tree_score(model["trees"][c],x) for c in drives.CAUSES}
    total = sum(scores.values())
    return sorted(((k,round(v/total if total else 1/len(scores),8)) for k,v in scores.items()),
                  key=lambda z:(-z[1],z[0]))


def bucket(top):
    return top[0]+"/"+str(min(4,int(5*top[1])))


def train(training,calibration,width):
    if {r["session"] for r in training}&{r["session"] for r in calibration}:
        raise ValueError("overlapping sessions")
    matrix = [r["x"][:width] for r in training]
    model = dict(width=width,trees={},confidence={})
    for cause in drives.CAUSES:
        model["trees"][cause] = fit_tree(matrix,[int(r["truth"]==cause) for r in training],
                                       depth=6,min_rows=32)
    bins=defaultdict(list)
    for r in calibration:
        top=ranking(model,r["x"])[0]
        bins[bucket(top)].append(int(top[0]==r["truth"]))
    model["confidence"] = {k:dict(samples=len(v),correct=sum(v),
                                  probability=round((sum(v)+1)/(len(v)+2),8)) for k,v in bins.items()}
    return model


def infer(model,x):
    if len(x)<model["width"]:
        raise ValueError("incomplete feature vector")
    ordered = ranking(model,x)
    b=model["confidence"].get(bucket(ordered[0]),{})
    p=b.get("probability",0.) if b.get("samples",0)>=20 else 0.
    complete=bool(x[8] and x[9])
    return dict(forced=ordered[0][0],runner_up=ordered[1][0],score=ordered[0][1],confidence=p,
                bin_size=b.get("samples",0),eligible=complete,answer=ordered[0][0] if complete and p>=MIN_CONFIDENCE else "unknown")


def macro_f1(matrix):
    out={}
    for c in drives.CAUSES:
        n=sum(matrix[c].values())+sum(row[c] for row in matrix.values())
        out[c]=round(2*matrix[c][c]/n,6) if n else 0.
    return round(sum(out.values())/len(out),6),out


def ratio(k,n):
    return round(k/n,6) if n else None


def calibration_error(scores,correct):
    bins=defaultdict(list)
    for x,y in zip(scores,correct,strict=True):
        bins[min(9,int(x*10))].append(x-y)
    return round(sum(abs(sum(v)) for v in bins.values())/len(scores),6)


def score(model,examples):
    out=[]
    times=[]
    matrix={k:Counter({c:0 for c in drives.CAUSES}) for k in drives.CAUSES}
    for r in examples:
        t=perf_counter_ns()
        pred=infer(model,r["x"])
        times.append(perf_counter_ns()-t)
        matrix[r["truth"]][pred["forced"]]+=1
        out.append(dict(**pred,truth=r["truth"],session=r["session"],axis=r["axis"],second=r["second"]))
    correct=[int(r["truth"]==r["forced"]) for r in out]
    f1,classes=macro_f1(matrix)
    curve=[]
    for minimum in LEVELS:
        kept=[r for r in out if r["eligible"] and r["confidence"]>=minimum]
        errors=sum(r["truth"]!=r["forced"] for r in kept)
        curve.append(dict(threshold=minimum,n=len(kept),errors=errors,
                          coverage=ratio(len(kept),len(out)),risk=ratio(errors,len(kept))))
    primary=next(r for r in curve if r["threshold"]==MIN_CONFIDENCE)
    accepted=Counter((r["truth"],r["answer"]) for r in out)
    selective={c:{k:accepted[c,k] for k in (*drives.CAUSES,"unknown")} for c in drives.CAUSES}
    by_group=defaultdict(list)
    for r in out:
        by_group[r["session"]].append(r)
    units=[(sum(x["answer"]!="unknown" and x["answer"]!=x["truth"] for x in g),
            sum(x["answer"]!="unknown" for x in g)) for g in by_group.values()]
    rng=Random(936)
    draws=[]
    for _ in range(2000):
        draw=rng.choices(units,k=len(units))
        total=sum(v for _,v in draw)
        if total:
            draws.append(sum(v for v,_ in draw)/total)
    draws.sort()
    interval=[round(draws[int(k*(len(draws)-1))],6) for k in (.025,.975)] if draws else None
    metrics=dict(n=len(out),sessions=len(units),forced_macro_f1=f1,forced_f1=classes,
                 forced_accuracy=ratio(sum(correct),len(out)),confusion=matrix,selective=selective,
                 raw_ece=calibration_error([r["score"] for r in out],correct),
                 calibrated_ece=calibration_error([r["confidence"] for r in out],correct),
                 coverage_curve=curve,primary=primary,group_risk_interval=interval)
    return metrics,out,round(sorted(times)[int(len(times)*.95)]/1000,2)


def build():
    training,calibration=rows("train"),rows("calibration")
    models={name:train(training,calibration,w) for name,w in (("one_second",11),("five_seconds",19))}
    stats,all_predictions,profile={},{},{}
    seen={r["session"] for r in training+calibration}
    for split in ("holdout","transfer"):
        examples=rows(split)
        tokens={r["session"] for r in examples}
        if seen & tokens or len(tokens)!=drives.SESSIONS[split]:
            raise ValueError("data split overlap")
        seen.update(tokens)
        stats[split]={}
        for name,model in models.items():
            result,predictions,timing=score(model,examples)
            stats[split][name]=result
            profile[split+"/"+name]=timing
            if name=="five_seconds":
                all_predictions[split]=predictions
    return models,stats,all_predictions,profile
