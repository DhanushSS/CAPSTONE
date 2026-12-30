"""Recount model errors from the checkpoint predictions without scikit-learn. Run with python, no -O."""
from collections import Counter, defaultdict
import gzip,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(name):
    return json.loads((HERE/name).read_bytes())
def main():
    if not __debug__:raise RuntimeError("use Python with assertions enabled")
    metrics=read("additional.json")
    groups=defaultdict(list)
    with gzip.open(HERE/"predictions.jsonl.gz") as f:
        for line in f:
            r=json.loads(line)
            groups[r["split"]].append(r)
    assert set(groups)==set(metrics["comparisons"])
    seen=set()
    output={}
    for split,rows in groups.items():
        ids=Counter(r["session"] for r in rows)
        assert set(ids.values())=={120} and not seen.intersection(ids)
        seen.update(ids)
        assert sorted(r['tie'] for r in rows)==list(range(len(rows)))
        assert len({(r["session"],r["second"]) for r in rows})==len(rows)
        out={}
        exp=metrics["comparisons"][split]
        for name,results in exp["metrics"].items():
            valid=[x for x in rows if x['eligible']]
            keep=[x for x in valid if x["pred"][name][1]>=.8]
            rank=sorted(valid,key=lambda x:(-x["pred"][name][1],x["tie"]))[:len(rows)//4]
            def wrong(r):return r["pred"][name][0]!=r["truth"]
            assert (len(keep),sum(map(wrong,keep)))==(results["answered"],results["errors"])
            assert (len(rank),sum(map(wrong,rank)))==(results["equal_n"],results["equal_errors"])
            labels=metrics["label_order"]
            confusion=Counter((r["truth"],r["pred"][name][0]) for r in rows)
            assert [[confusion[y,g] for g in labels] for y in labels]==results["confusion"]
            f1=sum((2*confusion[c,c])/sum(confusion[c,m]+confusion[m,c] for m in labels) for c in labels)/len(labels)
            assert abs(f1-results["macro_f1"])<1e-6
            out[name]={}
            for cls in labels:
                accepted=[x for x in keep if x["truth"]==cls]
                out[name][cls]=dict(n=sum(r["truth"]==cls for r in rows),
                                    answers=len(accepted),errors=sum(map(wrong,accepted)))
        cells={}
        for mask in ('both','vt_only','rf_only','neither'):
            flags=dict(both=(True,True),vt_only=(True,False),rf_only=(False,True),neither=(False,False))[mask]
            cell=[r for r in rows if tuple(r["eligible"] and r["pred"][m][1]>=.8 for m in ("V5","RF"))==flags]
            cells[mask]=dict(n=len(cell),vt_error=sum(x["pred"]["V5"][0]!=x["truth"] for x in cell) if flags[0] else None,
                              rf_error=sum(x["pred"]["RF"][0]!=x["truth"] for x in cell) if flags[1] else None)
        assert sum(x["n"] for x in cells.values())==len(rows)
        assert exp["common_accepted"]["RF"]["n"]==cells["both"]["n"]
        output[split]=dict(selective=out,overlap=cells)
    assert len(seen)==240
    for condition,results in metrics["observer"].items():
        for row in results.values():
            assert row["pairs"]*2==row["n"]==row["answered"]+row["abstained"]
            assert row["resolved"]*2<=row["answered"]-row["wrong"]
    for v in read("onset.json").values():
        assert len(set(c["wrong_identity"] for c in v.values()))==1
        for r in v.values():
            assert r["wrong"]==r["false_support"]+r["missed_active"]
    file=HERE/"recount.json"
    if file.exists():
        assert json.loads(file.read_bytes())==output
    else:
        file.write_text(json.dumps(output,sort_keys=True,indent=2)+'\n')
    print("Checked 28,800 evaluation checkpoints for seven methods across 240 drives. All counts agree.")
if __name__=="__main__":main()
