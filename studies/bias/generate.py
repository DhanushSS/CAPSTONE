"""Optional reconstruction. The archived input stream supports a full offline replay."""
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json,gzip,hashlib,argparse,io,csv

SETS = {"sumo":710000, "stops":712000}

def nearby(seed):
    """Two synthetic parallel cars share a speed trend with a small relative speed."""
    import math, random
    r = random.Random('vt-nearby-1/%d'%seed)
    mean = r.uniform(12,24)
    base = r.uniform(1.5,3.0)
    diff = r.uniform(0.15,1.50)
    period = r.uniform(14,26)
    cycle = r.uniform(5,13)
    p1,p2=[r.uniform(0,math.tau) for _ in range(2)]
    x = [5000000,5000000+r.randint(-2000000,2000000)]
    trace,positions=[],[]
    prev=None
    for k in range(1201):
        v=mean+base*math.sin(math.tau*k/10/period+p1)
        speeds=[round(j*1e6) for j in (v,v+diff*math.sin(math.tau*k/10/cycle+p2))]
        if prev is None: prev=speeds
        acc=[(s-p)/1e5 for s,p in zip(speeds,prev)]
        if k:
            x=[a+s//10 for a,s in zip(x,speeds)]
        assert abs(speeds[1]-speeds[0])<=1500001 and abs(x[1]-x[0])<8500000
        trace.append((k,speeds[0]/1e6,acc[0],speeds[1]/1e6,acc[1]))
        positions.append(list(x))
        prev=speeds
    return trace,positions

def close_one(seed):
    import generate_drives as gd
    save=gd.separate
    try:
        gd.separate=nearby
        return gd.one((None,'close',seed))
    finally:
        gd.separate=save

def make_close(folder,jobs):
    path=folder/'close'
    path.mkdir()
    with ProcessPoolExecutor(jobs) as pool:
        for j,(seed,raw) in enumerate(pool.map(close_one,range(714000,714100)),1):
            assert seed==713999+j
            (path/f'{seed}.json.gz').write_bytes(gzip.compress(raw,compresslevel=4,mtime=0))
            if j%25==0: print('close',j,'of 100',flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("studies","local","raw","data"):
        p.add_argument(name,type=Path)
    p.add_argument("--jobs",type=int,default=4)
    a=p.parse_args()
    sys.path[:0]=[str(a.local.resolve()),str(a.studies.resolve()/"drift")]
    import prepare,extract_holdout,generate_inputs
    generate_inputs.FRESH={k:(("standard" if k=="sumo" else "stop_start"),start,200) for k,start in SETS.items()}
    generate_inputs.generate_fresh(a.raw,a.jobs)
    make_close(a.raw,a.jobs)
    SETS["close"]=714000
    a.data.mkdir(exist_ok=False,parents=True)
    tasks=[("holdout_"+k,s) for k,start in SETS.items() for s in range(start,start+(100 if k=="close" else 200))]
    with ProcessPoolExecutor(a.jobs,initializer=prepare.initialize,
                             initargs=(a.studies.resolve(),a.raw.resolve())) as pool:
        prepare.save(a.data,"drives",pool.map(extract_holdout.extract,tasks))
    with gzip.open(a.data/"drives.jsonl.gz","rt") as saved,(a.data/"truth.csv.gz").open("xb") as out, \
         gzip.GzipFile(filename="",mode="wb",fileobj=out,mtime=0) as z,io.TextIOWrapper(z,newline="") as dst:
        writer=csv.writer(dst,lineterminator="\n")
        writer.writerow(["seed","second","target_um_s","other_um_s"])
        for line,(label,seed) in zip(saved,tasks,strict=True):
            raw=gzip.decompress((a.raw/label[8:]/f"{seed}.json.gz").read_bytes())
            s,_,digest,*_=json.loads(line)
            assert seed==s and hashlib.sha256(raw).hexdigest()==digest
            d=json.loads(raw)
            writer.writerows((seed,t,*d["speeds"][t*10]) for t in range(1,121))
