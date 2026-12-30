"""Summarize full-record corrections by cohort, including out-of-model errors."""
import csv
import gzip
import json
import argparse
from collections import Counter,defaultdict
from pathlib import Path
from offset_test import COHORTS, METHODS, HEADER
from drift_summary import bootstrap


def summarize(folder):
    counts = defaultdict(Counter)
    old = defaultdict(Counter)
    sample = {name:[0]*100 for name in ("fixed","two_sides","speed","raw")}
    with gzip.open(folder/"offset.csv.gz","rt",newline="") as src:
        reader = csv.reader(src)
        assert tuple(next(reader))==HEADER
        seq = ((label,str(seed),str(s),scenario) for label,(first,n) in COHORTS.items()
               for seed in range(first,first+n)
               for scenario in ("clean","bias","uniform","burst","coherent")
               for s in range(1,121))
        for row,expected in zip(reader,seq,strict=True):
            assert tuple(row[:4])==expected
            label,seed,second,case,truth,earlier = row[:6]
            key = label,case
            b = old[key]
            b["n"]+=1
            shared = truth=="shared"
            if earlier!="unknown":
                assert row[6:]==["0"]*len(METHODS)
                b["answers"]+=1
                b["errors"]+=earlier!=truth
                continue
            b["remaining"]+=shared
            flags = dict(zip(METHODS,row[6:],strict=True))
            for name,value in flags.items():
                if value=="1":
                    counts[key,name]["ok" if shared else "wrong"]+=1
            if shared and label=="sumo_offset" and case=="clean":
                for m,deltas in sample.items():
                    deltas[int(seed)-658000]+=int(flags["corrected"])-int(flags[m])
    with (folder/"benchmarks.csv").open() as src:
        prev = {(r["cohort"],r["condition"],r["method"]):r for r in csv.DictReader(src)
                if r["link"]=="busy"}
    totals = []
    crosschecks = 0
    for (label,case),b in old.items():
        assert b["n"]==COHORTS[label][1]*120
        for name in METHODS:
            c = counts[(label,case),name]
            ok,bad = c["ok"],c["wrong"]
            n = b["answers"]+ok+bad
            totals.append([label,case,name,b["n"],b["remaining"],ok,bad,n,b["errors"]+bad,
                           round(100*n/b["n"],5),b["n"]-n])
            if not label.endswith("_offset") and name in ("fixed","two_sides","speed","raw") and case in ("clean","bias","coherent"):
                trial = {"clean":"block_glitch","bias":"distance_drift","coherent":"all_drift"}[case]
                r = prev[label,trial,("combined" if name=="raw" else name)]
                assert (ok,bad,n)==tuple(int(r[k]) for k in ("correct","wrong","answered"))
                crosschecks+=1
    assert len(totals)==180 and crosschecks==48
    with (folder/"offset_summary.csv").open("x",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["cohort","condition","method","checkpoints","open_shared","correct",
                    "wrong","answered","all_errors","coverage_pct","unanswered"])
        w.writerows(totals)
    with (folder/"offset_pairs.json").open("x") as f:
        obj = {"corrected minus "+name:dict(net=sum(d),paired_95=bootstrap(d),n_drives=100)
               for name,d in sample.items()}
        json.dump(obj,f,indent=2,sort_keys=True)
        f.write("\n")
    print(len(totals),"rows,",crosschecks,"overlapping controls matched")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    summarize(p.parse_args().folder)
