"""Isolated gap falsification. Reuse the original 100 trajectories and their paired noise."""
import csv
import random
from pathlib import Path
import argparse
import evidence as ev
from replay_study import read
from recurrence import observations, fixture

GAPS = (1, 10, 20, 40, 49, 50, 51, 60, 99)
CASES = tuple("gap_"+str(k) for k in GAPS) + ("one_tick_fault", "continuous")
METHODS = ("point", "speed", "distance", "combined", "combined_gap10", "combined_gap20")


def trial(d, t):
    obs = observations(d,t)
    ref = [ev.Reference(i,i,0,obs[i][4]) for i in range(1,101)]
    bounds = ev.reference_bounds(ref,100)
    gen = random.Random(f"vt-distance-gaps/{d['seed']}/{t}")
    pos = d["positions"]
    travel = {}
    for end in range(10,101,10):
        k = t-50+end
        noise = gen.randint(-200000,200000)
        if gen.random() >= .1:
            travel[end] = pos[k][0]-pos[k-10][0]+noise
    for name in CASES:
        span, _ = fixture(obs,name)
        local = [None] + [v.speed for v in span[1:]]
        radio = [None] + [local[i]-obs[i][2]+obs[i][3] for i in range(1,101)]
        s = ev.speed_support(local,radio,bounds)
        a = ev.distance_support(local,travel)
        speed, distance, both = ev.Index(s),ev.Index(a),ev.Index(s+a)
        bits = [bool(m.check(50,g)) for m,g in (
            (speed,0),(speed,50),(distance,50),(both,50),(both,10),(both,20))]
        if name.startswith("gap_"):
            gap = int(name.split("_")[-1])
            assert not bits[0]
            if gap >= 50:
                assert not any(bits)
            if gap >= 20:
                assert not bits[5]
            if gap >= 10:
                assert not bits[4]
        yield [d["seed"],t//10,name,int(not name.startswith("gap_")),*map(int,bits)]


def run(dest):
    dest.mkdir(exist_ok=True,parents=True)
    counts = {k:[0 for _ in METHODS] for k in CASES}
    with (dest/"timing_cases.csv").open("x",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["seed","second","case","shared",*METHODS])
        for seed in range(646000,646100):
            data,_ = read(seed)
            for t in range(100,1001,100):
                for row in trial(data,t):
                    writer.writerow(row)
                    for j,value in enumerate(row[4:]):
                        counts[row[2]][j] += value
    with (dest/"timing.csv").open("x",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(["case","n","measure",*METHODS])
        for key,values in counts.items():
            writer.writerow([key,1000,"false" if key.startswith("gap_") else "detected",*values])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dest",type=Path)
    run(p.parse_args().dest)
