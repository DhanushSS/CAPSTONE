"""Recompute age-bounded, same-actor comparisons from pinned simulated urban logs."""
import argparse, json, sys
from bisect import bisect_right
from collections import Counter,defaultdict
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from hashlib import sha256
from math import isfinite
import re
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from verdicttrace.bench.data import URBAN,URBAN_STOP,check

PROTOCOL="fda7d55c5482c76fc4a4d0aa7f7580fca6d3bfc603b752990ee430b43261fbc3"
def pinned():
    if sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest()!=PROTOCOL:
        raise ValueError("protocol changed")
def source_rows(root,spec):
    path=check(Path(root)/spec.filename,spec)
    seen=set()
    with ZipFile(path) as outer:
        part,=[z for z in outer.namelist() if "/Train/" in z and z.endswith(".zip")]
        with ZipFile(BytesIO(outer.read(part))) as inner:
            for name in sorted(z for z in inner.namelist() if z.endswith(".json")):
                owner=Path(name).stem
                if not re.fullmatch(r"veh_\d+",owner) or owner in seen:
                    raise ValueError("invalid receiver")
                seen.add(owner)
                for row in json.loads(inner.read(name)):
                    yield owner,row

def state(s):
    pair=(s["spd"],s["acl"])
    if any(type(x) not in (int,float) or not isfinite(x) for x in pair):
        raise ValueError("invalid state")
    return pair

def lookup(stream,ns):
    if stream is None:
        return None
    stamps,values=stream
    i=bisect_right(stamps,ns)-1
    if i<0 or ns-stamps[i]>500000000 or values[stamps[i]] is None:
        return None
    return (ns-stamps[i])*1e-9,values[stamps[i]]

def decide(payload,pair,rule):
    if pair is None:
        return None
    age,(v,a)=pair
    if age<0 or age>.5:
        raise ValueError("invalid time")
    if rule=="short" and age>.10000000001:
        return None
    bound=2.
    if rule=="project" and age>.10000000001:
        v=max(0.,v+age*a)
        bound+=2*age*age
    return abs(payload[0]-v)>bound or abs(payload[1]-a)>2.

def divide(n,d):
    return round(n/d,8) if d else None

def finalize(c):
    tp,fp,fn,tn,up,un=(c[k] for k in ("tp","fp","fn","tn","unmatched_positive","unmatched_negative"))
    n=tp+fp+fn+tn
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,unmatched_positive=up,unmatched_negative=un,
        positive=tp+fn+up,negative=fp+tn+un,matched=n,eligible=n+up+un,coverage=divide(n,n+up+un),
        matched_recall=divide(tp,tp+fn),all_positive_yield=divide(tp,tp+fn+up),precision=divide(tp,tp+fp),
        matched_fpr=divide(fp,fp+tn))

def compute(rows):
    own=defaultdict(dict)
    payloads={}
    owners=defaultdict(set)
    n=0
    for owner,row in rows:
        n+=1
        actor,t,mid,u,label=(row[k] for k in ("sender_id","sendTime","messageID","rcvTime","attacker"))
        if any(type(j)!=int or j<0 for j in (t,mid,u,label)) or label>1 or t>u:
            raise ValueError("unexpected timestamps or labels")
        v=state(row["receiver"])
        if own[owner].setdefault(u,v)!=v:
            own[owner][u]=None
        key=(actor,mid,t)
        tag=(state(row["sender"]),label)
        owners[key].add(owner)
        if payloads.setdefault(key,tag)!=tag:
            payloads[key]=None
    tables={owner:(sorted(q),q) for owner,q in own.items()}
    roster=sorted(tables)
    if len(roster)<2:
        raise ValueError("too few receiver logs")
    rotate=dict(zip(roster,roster[1:]+roster[:1]))
    stats={k:Counter() for k in ["short","long","project","rotated"]}
    three=conflict=0
    for key,p in payloads.items():
        sender,_,t=key
        if p is None:
            conflict+=1
            continue
        three+=len(owners[key])>=3
        primary=lookup(tables.get(sender),t)
        other=lookup(tables.get(rotate.get(sender)),t)
        if primary is not None:
            assert primary[0]>=0
        preds={k:decide(p[0],primary,k) for k in ("short","long","project")}
        preds["rotated"]=decide(p[0],other,"project")
        if preds["short"] is not None and preds["project"]!=preds["short"]:
            raise ValueError("old decision changed")
        for method,pred in preds.items():
            label=p[1]
            if pred is None:
                stats[method]["unmatched_positive" if label else "unmatched_negative"]+=1
            else:
                stats[method][("tp" if label else "fp") if pred else ("fn" if label else "tn")]+=1
    scores={k:finalize(z) for k,z in stats.items()}
    assert all(s["eligible"]+conflict==len(payloads) for s in scores.values())
    return dict(receptions=n,receivers=len(roster),unique=len(payloads),conflicts=conflict,
           ambiguous_self_states=sum(sum(v is None for v in q.values()) for q in own.values()),
           three_or_more=three,scores=scores),set(payloads)

def run(root):
    pinned()
    report=dict(protocol=PROTOCOL,partition="Train",source="https://doi.org/10.5281/zenodo.19665762")
    keys=[]
    for spec,tag in ((URBAN,"braking"),(URBAN_STOP,"stop")):
        q,k=compute(source_rows(root,spec))
        keys.append(k)
        report[tag]=dict(archive=spec.filename,sha256=spec.sha256,**q)
        print(tag,q["receptions"],"receptions,",q["unique"],"keys,",q["conflicts"],"conflicts",flush=True)
        for name,v in q["scores"].items():
            print(name,v["tp"],v["fp"],v["matched"],v["eligible"],v["coverage"],v["matched_recall"],v["all_positive_yield"],flush=True)
    report["shared_keys"]=len(keys[0]&keys[1])
    return report

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data",type=Path,required=True)
    ap.add_argument("--save",type=Path)
    args=ap.parse_args()
    result=run(args.data)
    print("Shared keys",result["shared_keys"])
    if args.save:
        with args.save.open("x") as f:
            f.write(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")
    elif json.loads((HERE/"results/external.json").read_bytes())!=result:
        raise ValueError("external results differ")
    else:
        print("Verified the archived external scores.")
