"""Local simulation and verification launcher for the bias and timing experiments."""
import argparse,json,tempfile
from pathlib import Path
from bias_audit import HERE,recount,load,manifest
RESULTS=HERE/"results"

def status():
    w=load(RESULTS,"summary")["groups"]["changed"]
    print("VerdictTrace | offline research only | original gate unchanged")
    print("\nWrong suggestions on 14,400 changed-motion checkpoints")
    print("Scenario          Previous   Three     Reference    History   Both")
    for key in ("independent","coupled","quarter","target_only","sudden","drifting"):
        row=w[key]["scores"]
        print(f"{key:16}"+''.join(f"{row[p]['wrong']:10}" for p in ("previous","three","reference","history","combined")))
    print("\nTwo-stream late review on a fresh set of drives")
    for k,vals in load(RESULTS,"review")["groups"].items():
        a,b=vals["40"],vals["100"]
        print(f"{k:10} {a['answers']} to {b['answers']} answers, {b['extra']} additional and {b['new_wrong']} wrong among additions")
    print("\nUse --window 157 to recompute a signed example or --rerun to regenerate the local results.")

def rerun(folder,raw):
    import bias_simulation,score,later,retrospective,archive_review,external
    folder.mkdir(parents=True,exist_ok=False)
    bias_simulation.run(folder)
    score.calculate(folder)
    later.run(folder)
    retrospective.run(folder)
    archive_review.run(folder)
    if raw:
        result=external.run(raw)
        (folder/"external.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    expected={p.name for p in RESULTS.iterdir() if not p.name.startswith(".")}
    if not raw:
        expected.remove("external.json")
    if {p.name for p in folder.iterdir()}!=expected:
        raise ValueError("result inventory changed")
    import gzip
    for name in sorted(expected):
        a=(folder/name).read_bytes()
        b=(RESULTS/name).read_bytes()
        if name.endswith(".gz"):
            a,b=gzip.decompress(a),gzip.decompress(b)
        if a!=b:
            raise ValueError(f"result differs in {name}")
    print(len(expected),"outputs were reproduced.")
    if not raw:
        print("Raw external archives were omitted. Supply --data to replay those as well.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    opts=p.add_mutually_exclusive_group()
    opts.add_argument("--audit",action="store_true")
    opts.add_argument("--window",type=int)
    opts.add_argument("--rerun",action="store_true")
    opts.add_argument("--case",nargs=3,metavar=("GROUP","DRIVE","SECOND"))
    p.add_argument("--out",type=Path)
    p.add_argument("--data",type=Path)
    args=p.parse_args()
    if not __debug__:
        raise SystemExit("run Python without optimization")
    if (args.out or args.data) and not args.rerun:
        p.error("--out and --data apply only to --rerun")
    if args.audit:
        manifest()
        recount(RESULTS)
    elif args.window is not None:
        if not 1<=args.window<=288:
            p.error("window must be in 1..288")
        import archive_review
        obj=archive_review.run(None)
        if obj!=load(RESULTS,"archive"):
            raise ValueError("replay mismatch")
        print(json.dumps(obj["windows"][args.window-1],indent=2))
    elif args.case:
        import later
        from bias_audit import read
        group,i,s=args.case
        if group not in later.TEST or not 1<=int(i)<=120 or not 1<=int(s)<=120:
            p.error("group changed or route, drive and second in 1..120")
        d=later.session(group,int(i)-1)
        m,_=later.prepare()
        y=later.review(m,d.local,d.radio,d.axis,int(s)*10,later.LIMITS)
        row=read(RESULTS,"review_"+group)[(int(i)-1)*120+int(s)-1]
        assert all(row[f"ms{ms}"]==q["answer"] for ms,q in y.items())
        print(json.dumps(dict(budgets=y,injected_pattern=d.truth[int(s)-1]),indent=2))
    elif args.rerun:
        with tempfile.TemporaryDirectory() as t:
            rerun(args.out or Path(t)/"recomputed",args.data)
    else:
        status()

if __name__=="__main__":
    main()
