"""Fresh matched tests of previously trained VerdictTrace models. Offline only."""
from pathlib import Path
import csv, gzip, hashlib, io, json, sys
from random import Random
from unittest.mock import patch
from rules import Packet,vote,calibration3,original_check,SD,SLOTS,RULES
from advisory import predict,read_model,observe,LABELS
from verdicttrace.lab import drives
from verdicttrace.sim import scenes
from external import pinned
import road

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
MODEL=ROOT/"extension/results/model.json.gz"
OBS=ROOT/"extension/results/observers.json"
GROUPS=("changed","route","smooth")
MODES=("independent","one_biased","coupled","half","quarter","target_only","sudden","drifting",
       "copy","missing_control","bad_control")
BITS={m:1<<i for i,m in enumerate(MODES)}
COUPLING={"coupled":1.,"half":.5,"quarter":.25,"target_only":0.}
N=120

def prepare():
    pinned()
    for name,expected in [(MODEL,"f80beccc7954da20af4658c412e0162ba59d338a857ba7c5df04c16837f9d546"),
                          (OBS,"4124328effc282b31ec83081915a89a9c0f87f98f68db7afc84298d6bbe29250")]:
        if hashlib.sha256(name.read_bytes()).hexdigest()!=expected:
            raise ValueError("unexpected model or calibration")
    return read_model(MODEL),{3:calibration3(),4:json.loads(OBS.read_bytes())["event_cut"]}

def session(group,i):
    if group not in GROUPS or type(i)!=int or not 0<=i<N:
        raise ValueError("invalid session")
    if group=="route":
        return road.make(30000+i)
    split="transfer" if group=="changed" else "holdout"
    with patch.object(drives,"key",lambda *q:scenes.key("vt-bias-new-v1",*q)),patch.dict(drives.SESSIONS,{split:N}):
        return drives.generate(split,i)

def visible(stream,tick,limit):
    """Reuse the original extractor after enforcing the requested receipt cutoff.

    Normalizing an already received packet's timestamp to the extractor's fixed
    40 ms cap occurs only in a temporary copy. The receive time is not a feature.
    """
    if limit not in (40,50,60,80,100):
        raise ValueError("expected a 40 or 100 ms analysis")
    cap=tick*100+limit
    out=[]
    for q in stream:
        if tick-50<=q.tick<=tick and q.seen_ms<=cap:
            if q.seen_ms<100*q.tick:
                raise ValueError("time reversal")
            out.append(q if q.seen_ms<=tick*100+40 else drives.Reading(q.tick,tick*100+40,q.state,q.rate))
    return drives.present(out,tick)

def channels(d,tick,limit):
    x,y=(visible(s,tick,limit) for s in (d.local,d.radio))
    return x,y,observe(x,y,d.axis,tick)

def streams(left,right,tick):
    a,b=({x.tick:x.state for x in stream} for stream in (left,right))
    if not all(t in a and t in b for t in (tick-2,tick)):
        return None
    past_indices=list(range(tick-20,tick-15))
    past=tuple(.5*(a[t]+b[t]) if t in a and t in b else None for t in past_indices)
    return (a[tick-2],a[tick]),(b[tick-2],b[tick]),past

def samples(d,tick,prim,i):
    """Simulated apparatus. Physical state is used only to construct observations."""
    left,right,hist=prim
    r=Random(f"vt-bias-readings-{d.session}-{tick}")
    sd=SD[d.axis]
    sign=1 if i%4<2 else -1
    magnitude=sign*10*sd
    delays={m:r.randint(4,44) for m in SLOTS}
    err={m:[r.gauss(0,sd) for _ in range(7)] for m in SLOTS}
    aux={m:[r.gauss(0,sd) for _ in range(2)] for m in SLOTS}
    ts=[*range(tick-20,tick-15),tick-2,tick]
    physical=[d.states[t] if t>=0 else 0. for t in ts]
    avg=[q if q is not None else 0. for q in hist]+[(a+b)/2 for a,b in zip(left,right)]
    for mode in MODES:
        packets={}
        for m in SLOTS:
            offset=0.
            seq=physical
            control=0.
            if mode in COUPLING or mode in ("sudden","drifting","copy"):
                seq=avg
                offset=magnitude
                control=COUPLING.get(mode,0.)*offset
            elif mode=="one_biased" and m=="A":
                control=offset=magnitude
            elif mode=="bad_control":
                control=magnitude
            noise=err["A" if mode=="copy" else m]
            values=[]
            for j,(t,v) in enumerate(zip(ts,seq)):
                if mode=="sudden":
                    weight=float(j>=5)
                elif mode=="drifting":
                    weight=(t-tick+20)/20
                else:
                    weight=1.
                values.append(round(v+weight*offset+noise[j],6))
            ref=None if mode=="missing_control" else tuple(round(control+x,6) for x in aux[m])
            packets[m]=Packet(delays[m],tuple(values[5:]),ref,tuple(values[:5]))
        yield mode,packets

def decide(d,i,sec,model,cuts):
    if type(sec)!=int or not 1<=sec<=120:
        raise ValueError("invalid second")
    tick=10*sec
    result=dict(session=d.session,axis=d.axis,second=sec)
    primary=channels(d,tick,40)
    first=predict(model,primary[2])
    result.update(core=first["answer"],reason=first["reason"])
    decisions=dict.fromkeys(RULES,0)
    if first["reason"]=="ambiguous":
        prim=streams(primary[0],primary[1],tick)
        if prim:
            for tag,p in samples(d,tick,prim,i):
                valid=vote(d.axis,*prim,p,40,cuts)
                assert valid["previous"]==original_check(prim[0],prim[1],p,d.axis,cuts[4])
                for key,v in valid.items():
                    if v:
                        decisions[key]|=BITS[tag]
    result.update(decisions)
    result["review_core"]=result["core"]
    result["review_extra"]=decisions["reference"]
    if first["answer"]=="unknown":
        updated=channels(d,tick,100)
        now=first if primary[2]==updated[2] else predict(model,updated[2])
        # A definite early reference answer always wins, even if the later
        # core becomes confident. This is enforced separately per condition.
        result["review_core"]=now["answer"]
        if now["reason"]=="ambiguous":
            prim=streams(updated[0],updated[1],tick)
            if prim:
                for tag,p in samples(d,tick,prim,i):
                    if vote(d.axis,*prim,p,100,cuts)["reference"]:
                        result["review_extra"]|=BITS[tag]
    result["truth"]=d.truth[sec-1]
    return result

def prior_ids():
    known=set()
    for file in (ROOT/"extension/results").glob("*.csv.gz"):
        if file.name=="observer.csv.gz":
            continue
        with gzip.open(file,"rt") as f:
            known.update(row["session"] for row in csv.DictReader(f))
    if len(known)!=720:
        raise ValueError("prior evaluation drive count changed")
    return known

def run(out):
    model,cuts=prepare()
    seen=prior_ids()
    for group in GROUPS:
        rows=[]
        for i in range(N):
            d=session(group,i)
            if d.session in seen:
                raise ValueError("reused drive")
            seen.add(d.session)
            rows.extend(decide(d,i,sec,model,cuts) for sec in range(1,121))
        stream=io.StringIO(newline="")
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        (out/(group+".csv.gz")).write_bytes(gzip.compress(stream.getvalue().encode(),mtime=0))
        print(group,len(rows),"checkpoints",flush=True)
    assert len(seen)==1080
    return cuts

if __name__=="__main__":
    run(Path(sys.argv[1]))
