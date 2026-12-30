"""Replay the existing changed test before adding synthetic reference checks."""
from random import Random
import gzip,csv,json,sys
from collections import Counter
from pathlib import Path
from bias_simulation import prepare, RULES, SD, SLOTS, ROOT, Packet, vote,streams,drives
import followup
from witness import check

def run(folder):
    _,cuts=prepare()
    counts={name:Counter() for name in ("previous","fully_shared","target_only","one_quarter")}
    with gzip.open(ROOT/"extension/results/witness_changed.csv.gz","rt") as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==14400
    bit=followup.BOOK["common_bias"]
    for i in range(120):
        d=followup.session("changed",i)
        sd=SD[d.axis]
        sign=1 if i%4<2 else -1
        for sec in range(1,121):
            row=rows[i*120+sec-1]
            t=10*sec
            assert (row["session"],int(row["second"]),row["truth"])==(d.session,sec,d.truth[sec-1])
            old=bool(int(row["checked"])&bit)
            if row["reason"]!="ambiguous" or int(row["timely"])<0:
                assert not old
                continue
            l,r=(drives.present(s,t) for s in (d.local,d.radio))
            x,y,hist=streams(l,r,t)
            p=dict(followup.extra(d,t,x,y,sign))["common_bias"]
            assert old==check(x,y,p,d.axis,cuts[4])["checked"]
            if not old:
                continue
            assert all(v[0]<=40 for v in p.values())
            rng=Random(f"late-control-{d.session}-{sec}")
            noise={m:tuple(rng.gauss(0,sd) for _ in range(2)) for m in SLOTS}
            accepted={"previous":True}
            for name,f in (("fully_shared",1.),("target_only",0.),("one_quarter",.25)):
                # No historical sensor trace was supplied by the older study.
                # Only the reference flag below is consumed.
                packets={k:Packet(delay,pair,tuple(round(z+sign*10*sd*f,6) for z in noise[k]),(0.,)*5)
                         for k,(delay,pair) in p.items()}
                a=vote(d.axis,x,y,(None,)*5,packets,40,cuts)
                assert a["previous"]
                accepted[name]=a["reference"]
            for name,ok in accepted.items():
                counts[name].update(added=int(ok),wrong=int(ok and row["truth"]!="shared"),
                    correct=int(ok and row["truth"]=="shared"),withheld=int(not ok))
    assert (counts["previous"]["added"],counts["previous"]["wrong"])==(2453,1669)
    result={k:dict(v) for k,v in counts.items()}
    (folder/"retrospective.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(result,flush=True)
    return result

if __name__=="__main__":
    run(Path(sys.argv[1]))
