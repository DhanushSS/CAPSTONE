"""Read signed simulation records and show a separate late-evidence assessment."""
from pathlib import Path
import argparse, json
from later import review,prepare,HERE,drives
from verdicttrace.lab import study
from verdicttrace import endpoint
from verdicttrace_lab import PIN

def run(folder):
    model,_=prepare()
    records,_=study.load(study.REFERENCE,PIN)
    original=json.dumps(records,sort_keys=True)
    drives_by_id={d.session:d for group in ("holdout","transfer") for i in range(6) for d in [drives.generate(group,i)]}
    earlier=json.loads((HERE.parent/"extension/results/replay.json").read_bytes())
    rows=[]
    for record,base in zip(records[1:-1],earlier["windows"],strict=True):
        d=drives_by_id[record["session"]]
        x=review(model,d.local,d.radio,d.axis,record["second"]*10)
        if base["event"]!=record["event"] or base["new"]!=x[40]["answer"]:
            raise ValueError("40 ms baseline changed")
        if record["outcome"]!=endpoint.reconcile(record["trace"]):
            raise ValueError("receiver discrepancy")
        rows.append(dict(window=base["index"],event=record["event"],ms40=x[40]["answer"],reason40=x[40]["reason"],
            ms100=x[100]["answer"],reason100=x[100]["reason"],action=record["gate"]["action"],
            outcome=record["outcome"],witness_context=base["event_vote"]))
    if json.dumps(records,sort_keys=True)!=original or len(rows)!=288:
        raise ValueError("evidence changed")
    for row in rows:
        row["truth"]=records[-1]["answers"][row["event"]]["pattern"]
    stats=dict(n=len(rows),unknown_outcome=sum(r["outcome"]=="unknown" for r in rows))
    for key in ("ms40","ms100"):
        stats[key]=dict(answers=sum(r[key]!="unknown" for r in rows),
                        wrong=sum(r[key] not in ("unknown",r["truth"]) for r in rows))
    results=dict(summary=stats,windows=rows)
    if folder:
        (folder/"archive.json").write_text(json.dumps(results,indent=2,sort_keys=True)+"\n")
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--window",type=int,metavar="1..288")
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    results=run(args.out)
    if not args.out and results!=json.loads((HERE/"results/archive.json").read_bytes()):
        raise ValueError("replay mismatch")
    if args.window is not None and not 1<=args.window<=288:
        p.error("use a window from 1 through 288")
    print(json.dumps(results["windows"][args.window-1] if args.window else results["summary"],indent=2))
