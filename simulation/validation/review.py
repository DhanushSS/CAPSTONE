"""Separate participant view from the verified labels. Aggregate optional responses."""
from pathlib import Path
from statistics import median
from hashlib import sha256
import argparse
import json
import re
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
IDS=(37,187,19,45,12,54,226,28,50,15)
KEYS={"received","blocked","unknown","lost","late"}
PIN="c6feff0d722ca1787223a62bb154d8025cbdb141d892508426c65a0e836bae6a"


def records():
    raw=(ROOT/"simulation_reference/records.json").read_bytes()
    if sha256(raw).hexdigest()!=PIN:
        raise ValueError("unexpected example")
    items=json.loads(raw)
    return [items[j] for j in IDS]


def render():
    cases=[]
    phrases={"forward":"Forwarded","receive":"Receiver logged message",
             "gate_stop":"Recorded gate stop","channel_loss":"Channel loss logged"}
    for n,r in enumerate(records(),1):
        log=r["trace"]
        gate=r["gate"]
        head=f"{gate['decision_ms']} ms   request = {gate['action']}"
        data=[head,"observer = "+log["observer"],"events = "+json.dumps(log["events"])]
        guide=[head,"Log "+log["observer"]]+[f"{t} ms   {phrases[k]}" for k,t in log["events"]]
        if not log["events"]:
            guide.append("No recorded events")
        cases.append(dict(id=n,raw="\n".join(data),guided="\n".join(guide)))
    page=(HERE/"review.template").read_text(encoding="utf-8")
    return page.replace("@@CASES@@",json.dumps(cases).replace("<","\\u003c")).encode()


def score(data,rows):
    if set(data)!={"id","protocol","arm","answers"} or data["protocol"]!="vt-review-1":
        raise ValueError("unexpected response data")
    token=data["id"]
    if not isinstance(token,str) or not re.fullmatch("[a-f0-9]{24}",token):
        raise ValueError("invalid session identifier")
    if type(data["arm"]) is not int or data["arm"]!=int(token[:2],16)%2:
        raise ValueError("wrong assignment")
    if not isinstance(data["answers"],list) or len(data["answers"])!=len(IDS):
        raise ValueError("incomplete session")
    out=[]
    for i,(trial,r) in enumerate(zip(data["answers"],rows,strict=True)):
        fmt=("raw","guided")[(i+data["arm"])%2]
        if (set(trial)!={"case","choice","format","ms"} or type(trial["case"]) is not int or
            trial["case"]!=i+1 or trial["choice"] not in KEYS or trial["format"]!=fmt or
            type(trial["ms"]) is not int or trial["ms"]<0):
            raise ValueError("invalid response")
        out.append((fmt,r["outcome"],trial["choice"],trial["ms"]))
    return out


def aggregate(sessions):
    ids=set()
    rows=records()
    entries=[]
    arms=[0,0]
    for s in sessions:
        items=score(s,rows)
        if s["id"] in ids:
            raise ValueError("duplicate session")
        ids.add(s["id"])
        entries.extend(items)
        arms[s["arm"]]+=1
    if not ids:
        raise ValueError("no completed reviews")
    results=dict(sessions=len(ids),arm_counts=arms)
    for name in ("raw","guided"):
        a=[(y,p,t) for f,y,p,t in entries if f==name]
        results[name]=dict(trials=len(a),correct=sum(y==p for y,p,t in a),
                           unresolved_correct=sum(y==p=="unknown" for y,p,t in a),
                           unresolved_total=sum(y=="unknown" for y,p,t in a),
                           median_seconds=median(t for y,p,t in a)/1000)
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--responses",type=Path,nargs="+")
    args=parser.parse_args()
    try:
        if args.responses:
            files=[]
            for f in args.responses:
                if f.stat().st_size>32768:
                    raise ValueError("oversized review")
                files.append(json.loads(f.read_bytes()))
            print(json.dumps(aggregate(files),indent=2))
        elif (HERE/"VerdictTrace_Reviewer.html").read_bytes()!=render():
            sys.exit("reviewer page differs")
        else:
            print("Reviewer form matches the pinned example. No human results computed.")
    except (KeyError,TypeError,ValueError,OSError) as err:
        sys.exit(f"Check failed • {err}")
