"""Optional extraction from the frozen studies. No network access or writes to the source tree."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import random
import sys

GROUPS = {"repeat_sumo":(654000,200),"repeat_stops":(656000,100),
          "fresh_sumo":(662000,200),"fresh_stops":(664000,100)}
TICKS = (10,20,30,40,50)


def initialize(source, folder):
    global prior, ev, old, chk, gaps, sample, fresh
    sys.path.insert(0,str(source/"drift"))
    import replay_study as prior
    import evidence as ev
    import benchmark as old
    import checkpoint as chk
    import timing as gaps
    import recurrence as sample
    old.verify()
    fresh = folder


def load(group,seed):
    if group.startswith("fresh"):
        b = group.split("_")[1]
        raw = gzip.decompress((fresh/b/(str(seed)+".json.gz")).read_bytes())
        data = json.loads(raw)
        assert data["seed"]==seed
        return data,hashlib.sha256(raw).hexdigest()
    return prior.read(seed)


def brief(packets):
    return [[p.slot,p.stamp,p.speed] for p in packets if abs(p.y)<=1_500_000]


def one(job):
    group,seed = job
    d,sha = load(group,seed)
    old.old.check_motion(d)
    assert max(abs(v[0]-w[0]) for v,w in zip(d["speeds"],d["speeds"][1:]))<=450001
    block,window,_,_,_ = old.measurements(d)
    travel = prior.travel_channel(d)
    local,radio,late = prior.streams(d,"busy")
    rs = random.Random(f"local-point/anchor/{seed}")
    speed = {t:d["speeds"][t][0]+rs.randint(-200000,200000) for t in travel}
    out = []
    _,base,refs,_ = prior.inputs(d,block,prior.MAIN,travel)
    _,moving,refs_moving,_ = prior.inputs(d,block,"coherent_both",travel)
    def combined(items):
        return prior.indices(local,radio,late,ev.reference_bounds(items,1200),travel)[2]
    combo,combo_moving = combined(refs),combined(refs_moving)
    for b in range(24):
        packets,_,shift = base[b]
        other = block("split",b)[0]
        m = moving[b][0]
        # Old classifiers see the same inputs, including their absolute positions.
        fixed = chk.prepare(packets)
        moved = chk.prepare(m)
        bounded = chk.prepare(packets,"bounded")
        q = []
        for k in TICKS:
            t = 50*b+k
            sec = t//10
            points,lat = window(prior.MAIN,sec,"busy")
            earlier = old.old.decisions(d["base"]["busy"][sec-1][0],points,lat)[0]
            assert (points[-1].local,points[-1].radio)==(local[t],radio[t])
            def hit(table,channel):
                return int(earlier==chk.U and chk.decide(earlier,local[t],channel[t],table[k])==chk.S)
            control = [hit(fixed,radio),hit(fixed,late),hit(bounded,radio),
                       int(earlier==chk.U and bool(combo.check(t,50))),
                       hit(moved,radio),int(earlier==chk.U and bool(combo_moving.check(t,50))),
                       hit(moved,late)]
            q.append([local[t],radio[t],late[t],travel.get(t),speed.get(t),
                      earlier,d["base"]["busy"][sec-1][1],control])
        brief_base = brief(packets)
        unshifted = [[sl,st,z-shift] for sl,st,z in brief_base]
        assert [[sl,st,z+1000000] for sl,st,z in unshifted]==brief(m)
        out.append([brief_base,shift,brief(other) if brief(other)!=unshifted else None,q])
    return [seed,d["motion_sha"],sha,out]


def isolated(job):
    group,seed = job
    d,_ = load(group,seed)
    trials = []
    for t in range(100,1001,100):
        previous = {(row[1],row[2]):row[7] for row in gaps.trial(d,t)}
        values = sample.observations(d,t)
        packets = [chk.Packet(i,i,values[i][-1],0,values[i][4]) for i in range(1,51)]
        base = chk.prepare(packets)[50]
        rand = random.Random(f"local-point/timing/{seed}/{t}")
        distance_rng = random.Random(f"vt-distance-gaps/{seed}/{t}")
        anchors,travel = [],[]
        for i in TICKS:
            tick = t-50+i
            noise = distance_rng.randint(-200000,200000)
            available = distance_rng.random()>=.1
            anchors.append(values[i][0]+rand.randint(-200000,200000) if available else None)
            travel.append(d["positions"][tick][0]-d["positions"][tick-10][0]+noise if available else None)
        examples = []
        for case in gaps.CASES:
            _,rows = sample.fixture(values,case)
            a,r = rows[-1]["local"],rows[-1]["radio"]
            fixed = int(chk.decide(chk.U,a,r,base)==chk.S)
            examples.append([case,a,r,int(case in ("one_tick_fault","continuous")),
                             fixed,previous[t//10,case]])
        trials.append([t//10,brief(packets),travel,anchors,examples])
    return [seed,trials]


def save(folder,tag,rows):
    with (folder/(tag+".jsonl.gz")).open("xb") as raw, gzip.GzipFile(
            filename="",mode="wb",fileobj=raw,compresslevel=5,mtime=0) as target:
        for i,record in enumerate(rows,1):
            target.write((json.dumps(record,separators=(",",":"))+"\n").encode())
            if i%50==0:
                print(tag,i,flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studies",type=Path)
    parser.add_argument("fresh",type=Path)
    parser.add_argument("dest",type=Path)
    parser.add_argument("--jobs",type=int,default=4,choices=range(1,13))
    o = parser.parse_args()
    o.dest.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(o.jobs,initializer=initialize,initargs=(o.studies.resolve(),o.fresh.resolve())) as pool:
        for name,(first,n) in GROUPS.items():
            save(o.dest,name,pool.map(one,((name,s) for s in range(first,first+n))))
        for tag,group,start in (("timing_previous","previous",646000),("timing_fresh","fresh_sumo",662000)):
            save(o.dest,tag,pool.map(isolated,((group,s) for s in range(start,start+100))))


if __name__=="__main__":
    main()
