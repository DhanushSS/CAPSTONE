"""Frozen seven-pattern classifier on synthetic sensors driven by urban simulation speeds."""
import argparse
from bisect import bisect_left
from collections import defaultdict
from math import pi, sin
from pathlib import Path
from verdicttrace.bench.data import cam_files, URBAN, URBAN_STOP, STOP, VEREMI
from verdicttrace.lab import study, attribution, drives
from verdicttrace.io import canonical, write_json
from verdicttrace.ghosttrace import digest
from verdicttrace.sim.scenes import rng, key
from verdicttrace_lab import PIN

NS = 10**9
LIMIT = 200


def clip(samples):
    """First interpolable five seconds with at least 1 m/s of speed variation."""
    times = sorted(samples)
    for start,t in enumerate(times):
        stop = bisect_left(times,t+5*NS,lo=start)
        if stop==len(times):
            return None
        if any(times[j]-times[j-1]>NS for j in range(start+1,stop+1)):
            continue
        values = [samples[t]]
        for j in range(1,51):
            target = t+j*(NS//10)
            end = bisect_left(times,target,lo=start+1)
            a,b = times[end-1],times[end]
            values.append(round(samples[a]+(samples[b]-samples[a])*(target-a)/(b-a),6))
        if max(values)-min(values)>=1.:
            return values
    return None


def external_motion(folder):
    seen = set()
    for source in (VEREMI,STOP,URBAN,URBAN_STOP):
        parts = ("Validation","Test") if source in (URBAN,URBAN_STOP) else ("Train","Validation","Test")
        for part in parts:
            for batch in cam_files(folder/source.filename,part,source):
                seen.update(k for x,y,k in batch)
    speeds, bad, keys, overlap = defaultdict(dict),set(),set(),set()
    total = 0
    for batch in cam_files(folder/URBAN.filename,"Train",URBAN):
        for x,positive,k in batch:
            total += 1
            user = k[0]
            keys.add(k)
            if positive:
                bad.add(user)
            if k in seen:
                overlap.add(k)
                bad.add(user)
            old = speeds[user].setdefault(x.sent_ns,x.speed)
            if old!=x.speed:
                bad.add(user)
    usable = []
    for user in sorted(set(speeds)-bad):
        seq = clip(speeds[user])
        if seq is not None:
            usable.append(seq)
    counts = dict(receptions=total,broadcasts=len(keys),total_senders=len(speeds),excluded_senders=len(bad),
                  eligible_clips=len(usable),prior_keys=len(seen),overlapping_keys=len(overlap),used=min(LIMIT,len(usable)))
    if not usable:
        raise ValueError("no eligible urban trajectories")
    return usable[:LIMIT],counts


def paired(sequence,index):
    if len(sequence)!=51:
        raise ValueError("need exactly five seconds")
    token = key("urban-trajectory-v1",index)
    noise = rng(token,"observation")
    sign = noise.choice((-1,1))
    slope = sign*noise.uniform(1.6,3.8)
    deviations = [[(noise.gauss(0,.045),noise.gauss(0,.16),noise.randint(4,36))
                   for tick in range(51)] for sensor in range(2)]
    for label in drives.CAUSES:
        sensors = []
        for side in range(2):
            track = []
            if not (side==1 and label=="outage"):
                for tick,speed in enumerate(sequence):
                    if label=="cadence" and tick%2:
                        continue
                    prev = track[-1].tick if track else 0
                    rate = (sequence[prev]-speed)*10/max(1,tick-prev)
                    if label==("external" if side else "local") or label=="dual":
                        rate += slope*(tick/50)*(-1 if side else 1)
                    ds,dr,lag = deviations[side][tick]
                    track.append(drives.Reading(tick,tick*100+lag,round(speed+ds,6),round(rate+dr,6)))
            sensors.append(drives.present(track,50))
        # The physical change is never shown to either sensor in the shared-error control.
        truth = [v+sign*1.5*sin(pi*t/50)**2 if label=="shared" else v for t,v in enumerate(sequence)]
        yield dict(session=token,axis="brake",second=5,truth=label,x=drives.features(*sensors,"brake")),truth


def run(folder):
    records, _ = study.load(study.REFERENCE,PIN)
    model = records[0]["models"]["five_seconds"]
    motions,counts = external_motion(folder)
    examples = []
    for i,seq in enumerate(motions):
        batch = {d["truth"]:(d,t) for d,t in paired(seq,i)}
        normal, shared = batch["normal"],batch["shared"]
        if normal[0]["x"]!=shared[0]["x"] or normal[1]==shared[1]:
            raise ValueError("invalid ambiguity control")
        examples.extend(row for row,t in batch.values())
    metrics,predictions,_ = attribution.score(model,examples)
    twins = defaultdict(dict)
    for p in predictions:
        twins[p["session"]][p["truth"]] = p["answer"]
    jointly_right = sum(v["normal"]=="normal" and v["shared"]=="shared" for v in twins.values())
    return dict(source=URBAN.filename,sha256=URBAN.sha256,partition="Train",model=digest(canonical(model)),
                counts=counts,metrics=metrics,identical_pairs=len(twins),both_correct=jointly_right,
                predictions_digest=digest(canonical(predictions)))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=study.ROOT/"data/raw")
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("choose a new output file")
    obj = run(args.data)
    write_json(args.out,obj)
    print(obj["counts"],obj["metrics"]["primary"],obj["metrics"]["forced_macro_f1"])
