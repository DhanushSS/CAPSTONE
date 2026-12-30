"""Separate reconstruction of the original busy-link comparison. No detector imports."""
import argparse
import csv
import gzip
import json
import random
from pathlib import Path
from zipfile import ZipFile
from functools import lru_cache

HERE = Path(__file__).resolve().parent


@lru_cache(None)
def source(seed):
    for folder in (HERE,HERE.parent/"records"):
        for p in folder.glob("??????-??????.zip"):
            a,b = map(int,p.stem.split("-"))
            if a<=seed<=b:
                with ZipFile(p) as z:
                    return json.loads(gzip.decompress(z.read(str(seed)+".json.gz")))
    raise ValueError(seed)


def raw(d,late):
    seed = d["seed"]
    lag = random.Random(f"vt-evidence-v1/{seed}/lag")
    lag.random()
    shifts = random.Random(f"vt-position-v1/{seed}/review-block-glitch")
    bias = [shifts.choice([-1000000,1000000]) if shifts.random()<.01 else 0
            for _ in range(24)]
    samples = [[] for _ in range(1201)]
    primary = {}
    for k,obs in enumerate(d["events"][1:],1):
        l_at,l,_,r,z_at,z,_,r_at = obs
        stamp = k-int(lag.random()<.5)
        if k*100<=z_at<=k*100+100:
            v = d["speeds"][stamp][0]+z-d["speeds"][k][0]+bias[(k-1)//50]
            samples[stamp].append(v)
        if (0<=l_at<=k*100+100 and 0<=r_at<=k*100+(1100 if late else 100)
                and abs(l-r)<=240000 and min(l,r)>=-120000):
            primary[k] = (max(0,max(l,r)-120000),min(l,r)+120000)
    out = []
    for k,(a,b) in primary.items():
        possibilities = [(z,1200000+450001*abs(k-t))
                         for t in range(max(0,k-3),min(1200,k+3)+1) for z in samples[t]]
        if not possibilities:
            continue
        lower = max([0]+[z-e for z,e in possibilities])
        upper = min(z+e for z,e in possibilities)
        assert lower<=upper
        if b<lower or a>upper:
            out.append((k,k))
    return out


def distance(d,series):
    out = []
    for i,item in enumerate(series,1):
        if not item:
            continue
        rows = d["events"][10*i-9:10*i+1]
        if any(q[0]<0 for q in rows):
            continue
        lo = sum(r[1]-120000 for r in rows)-1200000
        hi = sum(r[1]+120000 for r in rows)+1200000
        if hi<10*(int(item)-200000) or lo>10*(int(item)+200000):
            out.append((10*i-9,10*i))
    return out


def literal(items,t,gap):
    if (t,t) in items:
        return True
    l = [i for i,j in items if t-30<=i<=j<=t]
    r = [j for i,j in items if t<=i<=j<=t+30]
    return any(j-i<=gap for i in l for j in r)


def audit(folder):
    checks = active = 0
    for label,n in (("sumo_reused",300),("stops_reused",200),("sumo_new",200),("stops_new",100)):
        with (folder/(label+"_drives.csv")).open() as inp:
            recorded = {int(q["seed"]):q["one_second_travel"].split("|") for q in csv.DictReader(inp)}
        assert len(recorded)==n
        last = None
        with gzip.open(folder/(label+".csv.gz"),"rt",newline="") as f:
            for line in csv.DictReader(f):
                if line["case"]!="block_glitch" or line["link"]!="busy":
                    continue
                seed,t = int(line["seed"]),10*int(line["second"])
                if seed!=last:
                    d = source(seed)
                    speed,late,travel = raw(d,False),raw(d,True),distance(d,recorded[seed])
                    last = seed
                eligible = line["earlier"]=="unknown"
                active+=eligible
                for m,values,g in (("point",speed,0),("speed",speed,50),("distance",travel,50),
                         ("combined",speed+travel,50),("speed_late",late,50),
                         ("combined_late",late+travel,50),("combined_gap10",speed+travel,10),
                         ("combined_gap20",speed+travel,20)):
                    claim = eligible and literal(values,t,g)
                    assert int(line[m])==int(claim),(seed,t,m)
                    checks+=1
        source.cache_clear()
    assert checks==768000
    stats = dict(checkpoints=checks//8,eligible=active,matched_flags=checks)
    print(stats)
    with (folder/"audit.json").open("x") as f:
        json.dump(stats,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    audit(p.parse_args().folder)
