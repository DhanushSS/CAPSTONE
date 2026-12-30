"""Regenerate a follow-up checkpoint, vary the observers and compare the saved record."""
from pathlib import Path
import argparse, csv, gzip, json
from followup import session, primary, extra, BOOK, TEST
from advisory import HERE, infer, read_model
from witness import check, add_evidence

def inspect(group,drive,second):
    if group not in TEST or not 1<=drive<=120 or not 1<=second<=120:
        raise ValueError("use a valid group and 1 to 120 for drive and second")
    i=drive-1
    d=session(group,i)
    tick=second*10
    core=infer(read_model(),d.local,d.radio,d.axis,tick)
    folder=HERE/"results"
    cut=json.loads((folder/"observers.json").read_bytes())["event_cut"]
    left,right=primary(d.local,tick),primary(d.radio,tick)
    out=dict(group=group,drive=drive,second=second,axis=d.axis,core=core,conditions={})
    if left and right and core["reason"]=="ambiguous":
        for mode,packets in extra(d,tick,left,right,1 if i%4<2 else -1):
            v=check(left,right,packets,d.axis,cut)
            v["answer"]=add_evidence(core,left,right,packets,d.axis,cut)
            out["conditions"][mode]=v
    with gzip.open(folder/("witness_"+group+".csv.gz"),"rt",encoding="utf-8") as f:
        row=next(r for r in csv.DictReader(f) if r["session"]==d.session and int(r["second"])==second)
    if row["core"]!=core["answer"] or row["reason"]!=core["reason"] or row["truth"]!=d.truth[second-1]:
        raise ValueError("checkpoint disagrees with saved output")
    for key in ("one","quorum","checked"):
        bits=sum(BOOK[mode] for mode,q in out["conditions"].items() if q[key])
        if bits!=int(row[key]):
            raise ValueError("supplementary votes disagree with recorded results")
    out["truth"]=row["truth"]
    return out

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--group",choices=TEST,default="changed")
    ap.add_argument("--drive",type=int,default=1)
    ap.add_argument("--second",type=int,default=62)
    ap.add_argument("--json",action="store_true")
    args=ap.parse_args()
    q=inspect(args.group,args.drive,args.second)
    if args.json:
        print(json.dumps(q,indent=2))
        return
    print("Simulated",args.group,"drive",args.drive,"at second",args.second)
    print("Two streams",q["core"]["answer"],"("+q["core"]["reason"]+")")
    if q["conditions"]:
        for k,v in q["conditions"].items():
            print(f'{k:15}  {v["timely"]} timely  {v["answer"]:8}  scatter {v["score"]}')
    else:
        print("No additional evidence requested at this checkpoint.")
    print("Recorded label",q["truth"],"after scoring. All stored votes match.")

if __name__=="__main__":
    main()
