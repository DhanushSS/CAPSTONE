"""Read the raw per-checkpoint tables, verify legacy counts, and compute paired intervals."""
from collections import Counter, defaultdict
import argparse
import csv
import gzip
import json
from pathlib import Path
import random
import statistics
from replay_study import BATCHES, CHECK, HEADER, DELAYS, METHODS, MAIN, CASES

COLS = ("cohort","condition","link","method","checkpoints","open_shared","correct","wrong",
        "answered","all_errors","coverage_pct","unanswered","median_extra_ms","max_extra_ms")
CONTRASTS = (("speed","bounded"),("combined","fixed"),("speed","fixed"),
             ("combined","two_sides"),("combined","fixed_late"),("combined","speed"))


def bootstrap(values):
    g = random.Random(654200)
    n = len(values)
    estimates = sorted(sum(g.choices(values,k=n)) for _ in range(5000))
    return [estimates[124],estimates[4874]]


def analyze(folder, label):
    elig = defaultdict(Counter)
    counts = defaultdict(Counter)
    waits = defaultdict(list)
    first, size = BATCHES[label]
    diff = {p:[0]*size for p in CONTRASTS}
    crossed = defaultdict(Counter)
    with gzip.open(folder/(label+".csv.gz"),"rt",newline="") as f:
        src = csv.reader(f)
        assert tuple(next(src))==HEADER
        sequence = ((seed,t,kind,radio) for seed in range(first,first+size)
                    for kind in CASES for radio in (("busy","clear") if kind==MAIN else ("busy",))
                    for t in range(1,121))
        for row, expected in zip(src,sequence,strict=True):
            seed,t,case,link,truth,prior = row[:6]
            assert (int(seed),int(t),case,link)==expected
            k = case,link
            eligible = prior=="unknown"
            fault = truth=="shared"
            base = elig[k]
            base["n"] += 1
            base["answers"] += not eligible
            base["errors"] += not eligible and prior!=truth
            base["shared"] += eligible and fault
            flags = dict(zip(METHODS,row[6:6+len(METHODS)],strict=True))
            assert set(flags.values()) <= {"0","1"}
            if not eligible:
                assert "1" not in flags.values()
                continue
            for method,bit in flags.items():
                if bit=="1":
                    counts[k,method]["ok" if fault else "wrong"] += 1
            if fault and k==(MAIN,"busy"):
                for p in CONTRASTS:
                    a,b = p
                    x = int(flags[a])-int(flags[b])
                    diff[p][int(seed)-first] += x
                    crossed[p][x] += 1
            for method,ms in zip(DELAYS,row[6+len(METHODS):-2],strict=True):
                if flags[method]=="1":
                    waits[k,method].append(int(ms))
                else:
                    assert not int(ms)
            for method in ("fixed","bounded","veto"):
                if flags[method]=="1":
                    waits[k,method].append(((-int(t))%5)*1000)
    output = []
    for k,b in elig.items():
        assert b["n"]==size*120
        for m in ("earlier",*METHODS):
            ok = counts[k,m]["ok"]
            bad = counts[k,m]["wrong"]
            ans = b["answers"]+ok+bad
            errors = b["errors"]+bad
            delay = waits[k,m]
            median = statistics.median(delay) if delay else ""
            output.append(dict(zip(COLS,(label,*k,m,b["n"],b["shared"],ok,bad,
                ans,errors,round(100*ans/b["n"],5),b["n"]-ans,median,max(delay,default="")),strict=True)))
    ci = {}
    for p,values in diff.items():
        a,b = p
        plus,minus = crossed[p][1],crossed[p][-1]
        assert sum(values)==plus-minus
        ci[a+" minus "+b] = dict(net=sum(values),new_only=plus,old_only=minus,
                                   paired_95=bootstrap(values),n_drives=size)
    return output,ci


def legacy(records):
    with (CHECK/"benchmarks.csv").open() as inp:
        saved = {(r["drive_set"],r["condition"],r["link"],r["method"]):r
                 for r in csv.DictReader(inp)}
    comparisons = 0
    for r in records:
        batch = {"sumo_reused":"standard","stops_reused":"stop_start"}.get(r["cohort"])
        if not batch or r["condition"] in ("distance_drift","all_drift"):
            continue
        m = r["method"]
        if m=="fixed_late" and r["condition"]==MAIN:
            obj = json.loads((CHECK/"results"/batch/"followup.json").read_text())
            old = obj["standard_offsets/"+r["link"]]
            assert (r["correct"],r["wrong"])==(old["wait_radio_correct"],old["wait_radio_wrong"])
            comparisons += 1
        if m not in ("earlier","bounded","fixed","veto","two_sides"):
            continue
        prior = saved[batch,r["condition"],r["link"],"calibrated" if m=="fixed" else m]
        for key,field in (("correct","correct_speed"),("wrong","wrong_speed"),("answered","answered"),
                          ("all_errors","all_errors"),("open_shared","shared_left_after_journal")):
            assert r[key]==int(prior[field]), (r,prior)
        comparisons += 1
    assert comparisons==74
    return comparisons


def summarize(folder):
    if not __debug__:
        raise ValueError("Enable assertions")
    records = []
    details = {}
    for batch in BATCHES:
        group, details[batch] = analyze(folder,batch)
        records.extend(group)
    n = legacy(records)
    assert len(records)==504
    with (folder/"benchmarks.csv").open("x",newline="") as f:
        w = csv.DictWriter(f,fieldnames=COLS,lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    with (folder/"comparisons.json").open("x") as f:
        json.dump(details,f,indent=2,sort_keys=True)
        f.write("\n")
    print(len(records),"rows,",n,"legacy comparisons matched")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    summarize(p.parse_args().folder)
