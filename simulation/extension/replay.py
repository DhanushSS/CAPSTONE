"""Read-only advisory review of historical simulated windows, using a portable model."""
from pathlib import Path
from collections import Counter
import argparse, json, sys
from advisory import infer,read_model,inspect_votes,observe,predict,HERE
from verdicttrace_lab import PIN
from verdicttrace.lab import study,drives
from verdicttrace.sim import fleet
from verdicttrace import endpoint

def ensure(ok,message):
    if not ok:
        raise ValueError(message)

def replay(folder):
    records,_=study.load(study.REFERENCE,PIN)
    frozen=json.dumps(records,sort_keys=True)
    cfg=records[0]["cfg"]
    cutoff=json.loads((folder/"observers.json").read_bytes())["event_cut"]
    model=read_model(folder/"model.json.gz")
    sources={d.session:d for split in ("holdout","transfer") for i in range(6) for d in [drives.generate(split,i)]}
    out=[]
    for i,row in enumerate(records[1:-1],1):
        drive=sources[row["session"]]
        x=observe(drive.local,drive.radio,drive.axis,10*row["second"])
        ensure(list(x[:19])==row["features"],"input mismatch")
        now=predict(model,x)
        old=row["model"]
        votes=[fleet.Envelope(**v) for v in row["votes"]]
        tally=fleet.tally(cfg["book"],cfg["epoch"],row["event"],row["axis"],votes)
        ensure(tally==row["counts"]["members"],"witness tally mismatch")
        event=inspect_votes(row["observers"],row["axis"],cfg["cut"],cutoff,tally["admitted"])
        if event["checked"]:
            ensure(event["history"]==row["counts"]["sources"]["status"],"history tally mismatch")
        ensure(row["outcome"]==endpoint.reconcile(row["trace"]),"receiver mismatch")
        out.append(dict(index=i,event=row["event"],axis=row["axis"],split=row["split"],second=row["second"],
             gate=row["gate"]["action"],outcome=row["outcome"],timeline=row["trace"]["events"],
             original=old["answer"],new=now["answer"],reason=now["reason"],forced=now["forced"],
             reliability=now["reliability"],history=row["counts"]["sources"]["status"],
             event_vote=event["event"] if event["checked"] else "unavailable",flag=event["flag"]))
    ensure(frozen==json.dumps(records,sort_keys=True) and len(out)==288,"signed data changed")
    for item in out:
        item["truth"]=records[-1]["answers"][item["event"]]["pattern"]
    summary=dict(n=len(out),receiver=dict(Counter(r["outcome"] for r in out)),gate=dict(Counter(r["gate"] for r in out)),
        flagged=sum(r["flag"] for r in out),available=sum(r["event_vote"]!="unavailable" for r in out))
    for name in ("original","new"):
        answers=[r for r in out if r[name]!="unknown"]
        summary[name]=dict(answers=len(answers),errors=sum(r[name]!=r["truth"] for r in answers))
    return dict(summary=summary,windows=out)

def generate_replay(folder):
    obj=replay(folder)
    (folder/"replay.json").write_text(json.dumps(obj,sort_keys=True,allow_nan=False,indent=2)+"\n")
    print(obj["summary"],flush=True)

if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--window",type=int,choices=range(1,289),metavar="1..288")
    opt=args.parse_args()
    folder=HERE/"results"
    result=replay(folder)
    ensure(result==json.loads((folder/"replay.json").read_bytes()),"archived replay differs")
    print(json.dumps(result["windows"][opt.window-1] if opt.window else result["summary"],indent=2))
