"""Regenerate the paired review records. Python 3.12, standard library, offline."""
import argparse
import csv
import gzip
import hashlib
import io
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import random
import sys
from zipfile import ZipFile

import evidence as ev

ROOT = Path(__file__).resolve().parent
CHECK = ROOT.parent / "checkpoint"
sys.path.insert(0, str(CHECK))
import benchmark as prev
from checkpoint import prepare, decide, U, S

BATCHES = {"sumo_reused": (648000, 300), "stops_reused": (650000, 200),
           "sumo_new": (654000, 200), "stops_new": (656000, 100)}
MAIN = "block_glitch"
CASES = (MAIN, "coherent_both", "continuous", "step", "split",
         "time_error", "distance_drift", "all_drift")
METHODS = ("two_sides", "bounded", "fixed", "veto", "fixed_late",
           "point", "speed", "distance", "combined", "speed_late", "combined_late",
           "combined_gap10", "combined_gap20")
DELAYS = ("speed", "combined", "speed_late", "combined_late")
HEADER = ("seed", "second", "case", "link", "truth", "earlier", *METHODS,
          *(m+"_ms" for m in DELAYS), "left", "right")
META = ("seed", "motion_sha", "input_sha", "peak_tenths", "max_step",
        "available_distances", "glitch_blocks", "swap_blocks", "one_second_travel")


def check_files():
    prev.verify()
    for manifest in ("plan.sha256", "inputs.sha256"):
        for line in (ROOT/manifest).read_text().splitlines():
            expected, name = line.split("  ", 1)
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:
                raise ValueError("Changed study file "+name)


@lru_cache(None)
def archives():
    answer = {}
    for folder in (ROOT, ROOT.parent/"records"):
        for z in folder.glob("??????-??????.zip"):
            lo, hi = map(int, z.stem.split("-"))
            for k in range(lo, hi+1):
                if k in answer:
                    raise ValueError("Overlapping archive ranges")
                answer[k] = z
    return answer


def read(seed):
    with ZipFile(archives()[seed]) as z:
        raw = gzip.decompress(z.read(str(seed)+".json.gz"))
    data = json.loads(raw)
    assert data["seed"] == seed
    return data, hashlib.sha256(raw).hexdigest()


def travel_channel(data):
    # Extra observable, distinct from the reference. Neither vehicle identity
    # nor shared-source labels select the simulated noise or availability.
    rng = random.Random("vt-distance-v1/"+str(data["seed"]))
    measured = {}
    x = data["positions"]
    for t in range(10,1201,10):
        noise = rng.randint(-ev.DISTANCE, ev.DISTANCE)
        if rng.random() >= .1:
            measured[t] = x[t][0]-x[t-10][0]+noise
    return measured


def inputs(data, block, case, travel):
    # Only this adapter has access to the injection name.
    name = {"distance_drift":MAIN, "all_drift":"coherent_both"}.get(case, case)
    blocks = [block(name,b) for b in range(24)]
    packets = [ev.Reference(b*50+p.slot, b*50+p.stamp, p.y, p.speed)
               for b,(group,_,_) in enumerate(blocks) for p in group]
    shift = 1_000_000 if case in ("distance_drift","all_drift") else 0
    series = {k:a+shift for k,a in travel.items()}
    return name, blocks, packets, series


def streams(data, link):
    events = data["events"][1:]
    column = 7 if link=="busy" else 6
    loc = [(r[1] if r[1]!="" else None,r[0]) for r in events]
    radio = [(r[3] if r[3]!="" else None,r[column]) for r in events]
    return ev.received(loc,100), ev.received(radio,100), ev.received(radio,1100)


def indices(local, radio, late, bounds, travel):
    speed = ev.speed_support(local,radio,bounds)
    delayed = ev.speed_support(local,late,bounds)
    distance = ev.distance_support(local,travel)
    return (ev.Index(speed), ev.Index(distance), ev.Index(speed+distance),
            ev.Index(delayed,True), ev.Index(delayed+distance,True))


def score(seed):
    data, digest = read(seed)
    peak, _, _, _ = prev.old.check_motion(data)
    v = data["speeds"]
    step = max(abs(a[0]-b[0]) for a,b in zip(v,v[1:]))
    assert step <= ev.ACC
    block, window, old_motion, glitches, swaps = prev.measurements(data)
    travel = travel_channel(data)
    actual = {link: streams(data,link) for link in ("busy","clear")}
    rows = []
    for case in CASES:
        name, blocks, reports, series = inputs(data,block,case,travel)
        bound = ev.reference_bounds(reports,1200)
        refs = []
        for packets, track, _ in blocks:
            refs.append((prepare(packets,"bounded"),prepare(packets),prepare(packets,track=track)))
        for link in (("busy","clear") if case==MAIN else ("busy",)):
            local, radio, late = actual[link]
            speed, dist, both, s_late, b_late = indices(local,radio,late,bound,series)
            for t in range(10,1201,10):
                sec = t//10
                b, k = divmod(t-1,50)
                start = data["base"][link][sec-1][0]
                points, lat = window(name,sec,link)
                assert (points[-1].local,points[-1].radio)==(local[t],radio[t])
                prior, nominal, guard = prev.old.decisions(start,points,lat)
                if prior != U:
                    calls = [False]*len(METHODS)
                    waits = [0]*len(DELAYS)
                    left = right = ""
                else:
                    old = guard==S or (nominal==S and old_motion(name,t))
                    bounded,fixed,veto = [a[k+1] for a in refs[b]]
                    base = [decide(U,local[t],r,e)==S for r,e in (
                        (radio[t],bounded),(radio[t],fixed),(radio[t],veto),(late[t],fixed))]
                    reviews = [idx.review(U,t,ev.GAP) for idx in (speed,dist,both,s_late,b_late)]
                    calls = [old,*base,bool(speed.check(t,0)),*(q.label==S for q in reviews),
                             bool(both.check(t,10)),bool(both.check(t,20))]
                    waits = [reviews[j].wait_ms for j in (0,2,3,4)]
                    pair = reviews[2].evidence
                    left = pair[0].start if pair else ""
                    right = pair[-1].end if pair else ""
                    assert max(waits)<=4000
                    assert calls[5]<=calls[6]<=calls[8]<=calls[10]
                    assert calls[6]<=calls[9] and calls[7]<=calls[8] and calls[11]<=calls[12]<=calls[8]
                # Truth is used only after all the rules have returned.
                y = data["base"][link][sec-1][1]
                if y!=S:
                    if case not in ("time_error","split"):
                        assert not any(calls[i] for i in (5,6,9)), (seed,case,t)
                    if case not in ("distance_drift","all_drift"):
                        assert not calls[7]
                    if case in (MAIN,"coherent_both","continuous","step"):
                        assert not any(calls[5:])
                rows.append((seed,sec,case,link,y,prior,*map(int,calls),*waits,left,right))
    assert len(rows)==1080 and all(len(row)==len(HEADER) for row in rows)
    values = "|".join(str(travel.get(i,"")) for i in range(10,1201,10))
    return (seed,data["motion_sha"],digest,peak,step,len(travel),glitches,swaps,values),rows


def main(path, jobs):
    check_files()
    path.mkdir(parents=True,exist_ok=False)
    seen = set()
    with ProcessPoolExecutor(jobs) as pool:
        for batch,(start,n) in BATCHES.items():
            with (path/(batch+".csv.gz")).open("xb") as raw, gzip.GzipFile(
                    fileobj=raw,filename="",mtime=0,mode="wb",compresslevel=6) as z, \
                    io.TextIOWrapper(z,newline="") as txt, \
                    (path/(batch+"_drives.csv")).open("x",newline="") as meta:
                w = csv.writer(txt,lineterminator="\n")
                dw = csv.writer(meta,lineterminator="\n")
                w.writerow(HEADER)
                dw.writerow(META)
                for i,(record,rows) in enumerate(pool.map(score,range(start,start+n)),1):
                    assert record[0]==start+i-1 and record[1] not in seen
                    seen.add(record[1])
                    w.writerows(rows)
                    dw.writerow(record)
                    if i%25==0:
                        print(batch,i,"of",n,flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest",type=Path)
    p.add_argument("--jobs",type=int,choices=range(1,13),default=4)
    a = p.parse_args()
    main(a.dest,a.jobs)
