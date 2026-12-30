"""Local comparisons of sender state and receiver-side self state. Read only."""
from bisect import bisect_right
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from math import isfinite
from pathlib import Path
import argparse
import re
from zipfile import ZipFile

BASE = Path(__file__).resolve().parent
SOURCES = {
    "feignedBraking":"57771389d5e0c555be03c51e89a890c4bd3f01b5e2d68c00c3647565690a5993",
    "suddenStop":"5e86de83e0b221ef1fd23083675dccbecd829435d8b1b742a0365372d3f8653c"
}
PLAN = "2bd66f3a763e458af6f8c7d744372d88907f4ba4d8cf67a7ab1b8460496296ae"


def checksum(path):
    h=sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def source_rows(path,spec):
    if checksum(path)!=spec:
        raise ValueError("archive mismatch")
    with ZipFile(path) as outer:
        dataset, = [p for p in outer.namelist() if "/Validation/" in p and p.endswith(".zip")]
        with ZipFile(BytesIO(outer.read(dataset))) as inner:
            names=set()
            for p in sorted(inner.namelist()):
                if not p.endswith(".json"):
                    continue
                owner=Path(p).stem
                if not re.fullmatch(r"veh_\d+",owner) or owner in names:
                    raise ValueError("invalid receiver")
                names.add(owner)
                for row in json.loads(inner.read(p)):
                    yield owner,row


def state(v):
    speed,accel=v["spd"],v["acl"]
    if any(type(q) not in (int,float) or not isfinite(q) for q in (speed,accel)):
        raise ValueError("unexpected measurement")
    return speed,accel


def asof(table,actor,stamp,ms):
    if actor not in table:
        return None
    times,values=table[actor]
    idx=bisect_right(times,stamp)-1
    if idx<0 or stamp-times[idx]>ms*1_000_000:
        return None
    return values[times[idx]]


def discrepancy(a,b):
    return abs(a[0]-b[0])>2 or abs(a[1]-b[1])>2


def ratio(n,d):
    return round(n/d,6) if d else None


def evaluate(messages,table,rename,ms):
    stats=dict(tp=0,fp=0,tn=0,fn=0,unmatched_positive=0,unmatched_negative=0)
    examples=0
    for (actor,mid,t), (payload,recipients) in messages.items():
        if len(payload)!=1:
            continue
        examples+=1
        own=asof(table,rename.get(actor,actor),t,ms)
        (sent,label), = payload
        if own is None:
            k="unmatched_positive" if label else "unmatched_negative"
        else:
            flagged=discrepancy(own,sent)
            k=("tp" if label else "fp") if flagged else ("fn" if label else "tn")
        stats[k]+=1
    tp,fp,tn,fn=(stats[k] for k in ("tp","fp","tn","fn"))
    paired=tp+fp+tn+fn
    return dict(**stats,paired=paired,eligible=examples,
                coverage=ratio(paired,examples),recall_on_matched=ratio(tp,tp+fn),
                false_positive_rate_on_matched=ratio(fp,fp+tn),
                positive_coverage=ratio(tp+fn,tp+fn+stats["unmatched_positive"]),
                negative_coverage=ratio(tn+fp,tn+fp+stats["unmatched_negative"]))


def audit(rows):
    local=defaultdict(dict)
    messages=defaultdict(lambda:(set(),set()))
    receipts=0
    for owner,row in rows:
        receipts+=1
        t,u,num,label=(row[k] for k in ("sendTime","rcvTime","messageID","attacker"))
        if any(type(q) is not int or q<0 for q in (t,u,num,label)) or label>1 or t>u:
            raise ValueError("bad timing or label")
        key=(row["sender_id"],num,t)
        data,files=messages[key]
        data.add((state(row["sender"]),label))
        files.add(owner)
        own=state(row["receiver"])
        if local[owner].setdefault(u,own)!=own:
            local[owner][u]=None
    table={k:(sorted(values),values) for k,values in local.items()}
    roster=sorted(table)
    if len(roster)<2:
        raise ValueError("insufficient receivers for control")
    rotated=dict(zip(roster,roster[1:]+roster[:1]))
    count=Counter(len(files) for _,files in messages.values())
    groups=[p for p,f in messages.values() if len(f)>=3]
    label_inconsistent=sum(len({v[1] for v in p})>1 for p,_ in messages.values())
    return dict(receptions=receipts,receiver_logs=len(roster),broadcasts=len(messages),
                repeated_beyond_first=receipts-len(messages),
                conflicting_self_timestamps=sum(v is None for data in local.values() for v in data.values()),
                conflicting_broadcasts=sum(len(p)!=1 for p,f in messages.values()),
                conflicting_labels=label_inconsistent,
                distinct_recipients_histogram={str(n):value for n,value in count.items()},
                three_plus=len(groups),
                three_plus_same_state=sum(len({v[0] for v in p})==1 for p in groups),
                same_actor={str(ms):evaluate(messages,table,{},ms) for ms in (40,100,200)},
                different_actor_control={str(ms):evaluate(messages,table,rotated,ms) for ms in (40,100,200)})


def run(folder):
    if checksum(BASE/"PLAN.md")!=PLAN:
        raise ValueError("changed plan")
    return {name:audit(source_rows(folder/("InTAS_urban_2_"+name+".zip"),spec))
            for name,spec in SOURCES.items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--save",type=Path)
    args=parser.parse_args()
    results=run(args.data)
    if args.save:
        with args.save.open("x") as f:
            json.dump(results,f,indent=2,sort_keys=True)
    elif results!=json.loads((BASE/"paired_results.json").read_bytes()):
        raise SystemExit("different results")
    for k,r in results.items():
        print(k,r["three_plus"],r["three_plus_same_state"],r["same_actor"]["100"])
