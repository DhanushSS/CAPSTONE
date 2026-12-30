"""Recount all released comparison cells directly from prediction records, using Python only."""
from pathlib import Path
from collections import Counter
import hashlib, gzip, json, csv
HERE=Path(__file__).resolve().parent

def load(folder,k):
    return json.loads((folder/(k+".json")).read_bytes())
def read(folder,k):
    with gzip.open(folder/(k+".csv.gz"),"rt",encoding="utf8") as f:
        return list(csv.DictReader(f))

def recount(folder):
    if not __debug__:
        raise RuntimeError("assertions must be enabled")
    main=load(folder,"summary")
    later=load(folder,"review")
    assert main["protocol"]==hashlib.sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest()
    assert later["protocol"]==hashlib.sha256((HERE/"REVIEW_PLAN.md").read_bytes()).hexdigest()
    with (folder/"comparison.csv").open(newline="") as f:
        table={(t["group"],t["condition"],t["rule"]):t for t in csv.DictReader(f)}
    assert len(table)==231
    seen=set()
    def verify(rr):
        ids=Counter(r["session"] for r in rr)
        assert set(ids.values())=={120} and len(ids)==120 and not set(ids)&seen
        seen.update(ids)
        assert len({(r["session"],int(r["second"])) for r in rr if 1<=int(r["second"])<=120})==14400
    for group,a in main["groups"].items():
        rr=read(folder,group)
        verify(rr)
        for row in rr:
            if row["core"]!="unknown":
                assert row["review_core"]==row["core"]
            masks={key:int(row[key]) for key in ("previous","three","reference","history","combined","review_extra")}
            assert all(0<=v<2048 for v in masks.values())
            assert all(not (masks[k]&~masks["three"]) for k in ("previous","reference","history","combined"))
            assert not (masks["combined"]&~(masks["reference"]&masks["history"]))
            assert not (masks["reference"]&~masks["review_extra"])
            if row["reason"]!="ambiguous":
                assert not masks["three"]
        for name,z in a.items():
            mask=main["mask"][name]
            for method,v in z["scores"].items():
                if method=="core":
                    labels=[item["core"] for item in rr]
                elif method=="review":
                    labels=["shared" if int(item["review_extra"])&mask else item["review_core"] for item in rr]
                else:
                    labels=["shared" if int(item[method])&mask else item["core"] for item in rr]
                outputs=[(p,row) for p,row in zip(labels,rr) if p!="unknown"]
                wrong=sum(p!=row["truth"] for p,row in outputs)
                added=[(p,row) for p,row in outputs if row["core"]=="unknown"]
                add_errors=sum(p!=row["truth"] for p,row in added)
                assert (v["answers"],v["wrong"],v["added"],v["added_wrong"])==(len(outputs),wrong,len(added),add_errors)
                assert v["abstained"]+v["answers"]==14400
                assert abs(v["coverage"]-len(outputs)/14400)<1e-7 and abs(v["risk"]-wrong/len(outputs))<1e-7
                for k in ("answers","wrong","added","added_wrong","abstained"):
                    assert v[k]==int(table[group,name,method][k])
    for group,a in later["groups"].items():
        rr=read(folder,"review_"+group)
        verify(rr)
        for age in (40,50,60,80,100):
            label="ms"+str(age)
            assert all(r[label]==r["ms40"] for r in rr if r["ms40"]!="unknown")
            ok=[r for r in rr if r[label]!="unknown"]
            new=[r for r in ok if r["ms40"]=="unknown"]
            expect=a[str(age)]
            assert (expect["answers"],expect["extra"])==(len(ok),len(new))
            assert sum(r[label]!=r["truth"] for r in ok)==expect["wrong"]
            assert sum(r[label]!=r["truth"] for r in new)==expect["new_wrong"]
            assert sum(x["wrong"] for x in expect["new_by_pattern"].values())==expect["new_wrong"]
    assert len(seen)==600
    for v in main["twins"].values():
        assert v["answers"]==2*v["wrong"] and v["abstentions"]+v["answers"]==2000
    ext=load(folder,"external")
    for key in ("braking","stop"):
        for v in ext[key]["scores"].values():
            assert v["tp"]+v["tn"]+v["fp"]+v["fn"]==v["matched"]
            assert v["matched"]+v["unmatched_positive"]+v["unmatched_negative"]==v["eligible"]
            assert ext[key]["unique"]==v["eligible"]+ext[key]["conflicts"]
    for x in load(folder,"retrospective").values():
        assert x["wrong"]+x["correct"]==x["added"]==2453-x["withheld"]
    archive=load(folder,"archive")
    assert len(archive["windows"])==288
    assert all(r["ms40"]==r["ms100"] for r in archive["windows"] if r["ms40"]!="unknown")
    assert sum(r["outcome"]=="unknown" for r in archive["windows"])==98
    print("Recounted 72,000 checkpoints from 600 distinct drives. All 231 comparison cells and 10 timing rows agree.")
    print("Matched pairs, archival counts and external aggregate identities checked.")

def manifest():
    for line in (HERE/"MANIFEST.sha256").read_text().splitlines():
        expected,name=line.split("  ",1)
        path=(HERE/name).resolve()
        if not path.is_relative_to(HERE) or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError("unexpected or modified item "+name)
    print("Supplement manifest verified.")

if __name__=="__main__":
    manifest()
    recount(HERE/"results")
