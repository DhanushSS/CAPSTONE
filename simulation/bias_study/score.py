"""Read predictions, compute paired whole-drive uncertainty and matched failure controls."""
import os
for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"
import csv, gzip, json, sys
from pathlib import Path
from random import Random
from collections import Counter
import numpy as np
from bias_simulation import RULES,GROUPS,MODES,BITS,Packet,prepare,vote,SLOTS,SD,HERE,LABELS
from external import PROTOCOL

METHODS=("core",*RULES,"review")
def output(row,method,mode):
    bit=BITS[mode]
    if method=="review":
        return "shared" if int(row["review_extra"])&bit else row["review_core"]
    if method!="core" and int(row[method])&bit:
        return "shared"
    return row["core"]

def num(z):
    return round(float(z),8) if np.isfinite(z) else None

def interval(x):
    good=x[np.isfinite(x)]
    return [num(z) for z in np.quantile(good,[.025,.975])] if len(good) else None

def summary(truth,core,guess,w):
    answered=guess>=0
    wrong=(guess!=truth)&answered
    extra=answered&(core<0)
    sh=LABELS.index("shared")
    per=np.stack([q.reshape(-1,120).sum(1) for q in (answered,wrong,extra,extra&wrong)],1)
    counts=w@per
    ans,err,new,bad=counts.T
    with np.errstate(invalid="ignore",divide="ignore"):
        risk=err/ans
    coverage=ans/len(truth)
    def val(q):return int(q.sum())
    result=dict(n=len(truth),answers=int(ans[0]),wrong=int(err[0]),abstained=int(len(truth)-ans[0]),
        risk=num(risk[0]),coverage=num(coverage[0]),added=int(new[0]),added_wrong=int(bad[0]),
        shared_found=val((truth==sh)&(guess==sh)),shared_total=val(truth==sh),
        shared_false=val((truth!=sh)&(guess==sh)),coverage_ci=interval(coverage[1:]),risk_ci=interval(risk[1:]))
    return result,dict(coverage=coverage,risk=risk,wrong_per_case=err/len(truth))

def compare(ref,candidate):
    def delta(v):
        return dict(delta=num(v[0]),ci=interval(v[1:]))
    return {k:delta(candidate[k]-ref[k]) for k in ref}

def classify(rows,j):
    w=np.random.default_rng(241002+j).multinomial(120,np.full(120,1./120),size=2000)
    w=np.vstack([np.ones(120,dtype=int),w])
    idx={c:i for i,c in enumerate(LABELS)}
    idx["unknown"]=-1
    truth=np.array([idx[q["truth"]] for q in rows])
    assert min(truth)>=0
    core=np.array([idx[q["core"]] for q in rows])
    results={}
    for mode in MODES:
        full,stats,pred={},{},{}
        for method in METHODS:
            out=pred[method]=np.array([idx[output(q,method,mode)] for q in rows])
            assert np.all(out[core>=0]==core[core>=0])
            full[method],stats[method]=summary(truth,core,out,w)
        early,late=pred["reference"],pred["review"]
        assert np.all(early[early>=0]==late[early>=0])
        extra=(early<0)&(late>=0)
        changed=dict(added=int(extra.sum()),wrong=int((extra&(late!=truth)).sum()),
                     by_label={k:dict(n=int((extra&(truth==i)).sum()),wrong=int((extra&(truth==i)&(late!=truth)).sum()))
                               for i,k in enumerate(LABELS)})
        comparisons={k+"_vs_previous":compare(stats["previous"],stats[k]) for k in METHODS if k!="previous"}
        comparisons["review_vs_reference"]=compare(stats["reference"],stats["review"])
        results[mode]=dict(scores=full,paired=comparisons,late_only=changed)
    return results

def twins(cuts):
    # Matched observable inputs. An unresolved physical explanation is scored as such.
    counts={key:Counter() for key in RULES}
    for i in range(1000):
        rng=Random(f"twin-check-{i}")
        axis="brake" if i%2==0 else "turn"
        sd=SD[axis]
        delta=(1 if i%4<2 else -1)*sd*10
        # In world A the target really moves and the two primaries miss it.
        # World B has no displacement. All witnesses share the same target-specific offset.
        start=15.
        base=(start,start)
        obs=[]
        for moved in (True,False):
            r=Random(f"paired-obs-{i}")
            packets={}
            for m in SLOTS:
                real=start+delta if moved else start
                bias=0. if moved else delta
                pair=tuple(round(real+bias+r.gauss(0,sd),6) for _ in range(2))
                control=tuple(round(r.gauss(0,sd),6) for _ in range(2))
                past=tuple(round(start+r.gauss(0,sd),6) for _ in range(5))
                packets[m]=Packet(20,pair,control,past)
            obs.append(packets)
        assert obs[0]==obs[1]
        orders=[vote(axis,base,base,(start,)*5,p,40,cuts) for p in obs]
        assert orders[0]==orders[1]
        for k in RULES:
            yes=orders[0][k]
            counts[k].update(dict(pairs=1,answers=int(yes)*2,wrong=int(yes),correct=int(yes),abstentions=2*int(not yes)))
    return {k:dict(v) for k,v in counts.items()}

def calculate(folder):
    _,cuts=prepare()
    results=dict(protocol=PROTOCOL,thresholds={str(k):v for k,v in cuts.items()},
                 conditions=MODES,policies=METHODS,mask=BITS,twins=twins(cuts),groups={})
    seen=set()
    for j,g in enumerate(GROUPS):
        with gzip.open(folder/(g+".csv.gz"),"rt") as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==14400
        for i in range(120):
            batch=rows[i*120:i*120+120]
            key=batch[0]["session"]
            assert key not in seen and all(r["session"]==key for r in batch)
            assert [int(r["second"]) for r in batch]==list(range(1,121))
            seen.add(key)
        results["groups"][g]=classify(rows,j)
        print(g,flush=True)
        for m in ("independent","coupled","target_only","drifting","bad_control"):
            a=results["groups"][g][m]["scores"]
            print(m,[(k,v["answers"],v["wrong"]) for k,v in a.items()],flush=True)
    c=results["groups"]["changed"]
    base=c["coupled"]["scores"]["previous"]["added_wrong"]
    after=c["coupled"]["scores"]["reference"]["added_wrong"]
    clean=c["independent"]["scores"]
    gain=(clean["reference"]["added"]-clean["reference"]["added_wrong"])-(clean["previous"]["added"]-clean["previous"]["added_wrong"])
    results["criterion"]=dict(prior_wrong_additions=base,reference_wrong_additions=after,
          reduction=num(1-after/base) if base else None,change_correct_clean=gain,
          passed=bool(base>0 and after*10<=base and gain>=0))
    print(results["criterion"],flush=True)
    (folder/"summary.json").write_text(json.dumps(results,indent=2,allow_nan=False,sort_keys=True)+"\n")
    with (folder/"comparison.csv").open("w",newline="") as f:
        columns=["group","condition","rule",*[k for k in clean["reference"] if not k.endswith("_ci")]]
        z=csv.DictWriter(f,fieldnames=columns,extrasaction="ignore",lineterminator="\n")
        z.writeheader()
        for g in GROUPS:
            for m in MODES:
                for k,vals in results["groups"][g][m]["scores"].items():
                    z.writerow(dict(group=g,condition=m,rule=k,**vals))
    return results

if __name__=="__main__":
    calculate(Path(sys.argv[1]))
