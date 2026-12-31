"""Optional reconstruction. The archived input stream supports a full offline replay."""
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json,gzip,hashlib,argparse,io,csv

SETS = {"sumo":720000, "stops":722000}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("studies","local","raw","data"):
        p.add_argument(name,type=Path)
    p.add_argument("--jobs",type=int,default=4)
    p.add_argument('--historical',action='store_true')
    a=p.parse_args()
    if a.historical: SETS={'sumo':690000,'stops':692000}
    sys.path[:0]=[str(a.local.resolve()),str(a.studies.resolve()/"drift")]
    import prepare,extract_holdout,generate_inputs
    generate_inputs.FRESH={k:(("standard" if k=="sumo" else "stop_start"),start,100) for k,start in SETS.items()}
    generate_inputs.generate_fresh(a.raw,a.jobs)
    a.data.mkdir(exist_ok=False,parents=True)
    tasks=[("holdout_"+k,s) for k,start in SETS.items() for s in range(start,start+100)]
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
