"""Standard-library verification of counts, denominators, rankings and archive integrity."""
from pathlib import Path
from collections import Counter
import gzip,csv,json,hashlib
R=Path(__file__).resolve().parent/"results"

def read(name):
    return json.loads((R/(name+".json")).read_bytes())
def rows(name):
    with gzip.open(R/(name+".csv.gz"),"rt",encoding="utf8") as f:
        return list(csv.DictReader(f))

def compare(answers,truth,values):
    n=sum(p!="unknown" for p in answers)
    err=sum(p!=y and p!="unknown" for p,y in zip(answers,truth,strict=True))
    assert (len(truth),n,err)==(values["n"],values["answers"],values["errors"])
    assert abs(n/len(truth)-values["coverage"])<1e-7
    if n:
        assert abs(err/n-values["risk"])<1e-7
    else:
        assert values["risk"] is None

def recount():
    assert __debug__
    c=read("classification")
    f=read("witness")
    seen=set()
    for k in ("changed","smooth","route"):
        for follow in (False,True):
            rr=rows(("witness_" if follow else "")+k)
            ids={u["session"] for u in rr}
            assert len(rr)==14400 and len(ids)==120 and not ids&seen
            seen.update(ids)
            assert len({(u["session"],int(u["second"])) for u in rr if 1<=int(u["second"])<=120})==14400
            truth=[u["truth"] for u in rr]
            if follow:
                z=f["tests"][k]
                for key,v in z["baselines"].items():
                    compare([u[key] for u in rr],truth,v)
                for mode,bit in f["bit_flags"].items():
                    for key,v in z["conditions"][mode].items():
                        chosen=[u for u in rr if int(u[key])&bit]
                        assert all(u["core"]=="unknown" and u["reason"]=="ambiguous" for u in chosen)
                        if key=="checked":
                            assert all(int(u["timely"])==4 and int(u["quorum"])&bit for u in chosen)
                        assert len(chosen)==v["extra"] and sum(u["truth"]!="shared" for u in chosen)==v["extra_wrong"]
                        outputs=["shared" if int(u[key])&bit else u["core"] for u in rr]
                        compare(outputs,truth,v)
                        assert sum(p==y=="shared" for p,y in zip(outputs,truth))==v["shared_correct"]
            else:
                assert sorted(int(u["tie"]) for u in rr)==list(range(14400))
                matrix=c["labels"]
                for key,v in c["tests"][k]["scores"].items():
                    valid=[]
                    answers=[]
                    for u in rr:
                        p=u[key]
                        allowed=bool(int(u["eligible"])) and not (key in ("mixed_guard","proposed") and p in ("normal","shared"))
                        if allowed:
                            valid.append(u)
                        ok=allowed and int(u[key+"_n"])>=20 and float(u[key+"_reliability"])>=.80
                        assert (u[key+"_reason"]=="answered")==ok
                        answers.append(p if ok else "unknown")
                    compare(answers,truth,v)
                    counts=Counter((z["truth"],z[key]) for z in rr)
                    assert [[counts[i,j] for j in matrix] for i in matrix]==v["confusion"]
                    f1=sum(2*counts[i,i]/sum(counts[i,j]+counts[j,i] for j in matrix) for i in matrix)/7
                    assert abs(f1-v["f1"])<1e-7
                    valid.sort(key=lambda u:(-float(u[key+"_reliability"]),int(u["tie"])))
                    if len(valid)>=3600:
                        assert v["at_25"]["n"]==3600
                        assert sum(u["truth"]!=u[key] for u in valid[:3600])==v["at_25"]["errors"]
                    else:
                        assert v["at_25"] is None
    assert len(seen)==720
    obs=read("observers")
    trial=rows("observer")
    assert len(trial)==48000
    for k,group in obs["conditions"].items():
        sub=[u for u in trial if u["condition"]==k]
        assert sorted(int(z["clip"]) for z in sub)==list(range(4000))
        assert Counter((u["axis"],u["truth"]) for u in sub)=={(a,t):1000 for a in ("brake","turn") for t in ("support","oppose")}
        assert all(z["event"]==("withheld" if int(z["flag"]) else z["history"]) for z in sub)
        for name in ("history","event"):
            answered=[u for u in sub if u[name] in ("support","oppose")]
            assert len(answered)==group[name]["answers"]
            assert sum(u["truth"]!=u[name] for u in answered)==group[name]["wrong"]
    rr=read("replay")
    assert len(set(z["event"] for z in rr["windows"]))==288
    assert Counter(z["outcome"] for z in rr["windows"])==rr["summary"]["receiver"]
    print("Recounted 86,400 checkpoints on 720 test drives, 4,000 clips in 12 conditions and 288 replay windows.")

def verify_manifest():
    base=R.parent
    manifest=base/"MANIFEST.sha256"
    for line in manifest.read_text().splitlines():
        exp,path=line.split("  ",1)
        p=(base/path).resolve()
        if not p.is_relative_to(base) or hashlib.sha256(p.read_bytes()).hexdigest()!=exp:
            raise ValueError("unexpected or changed file "+path)
    print("Supplement file checksums agree.")

if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Use Python without -O.")
    verify_manifest()
    recount()
