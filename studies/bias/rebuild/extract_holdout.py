"""Create paired records from raw simulated motion. Source labels stay in the generator."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import random
import argparse
import prepare

SAMPLES = (("holdout_sumo",666000),("holdout_stops",668000))
CUTS = (100,400)


def schedule(seed):
    rng = random.Random(f"vt-new-mixed-schedule/{seed}")
    episode = rng.choice((False,True))
    states = []
    lengths = (1,2,4,8,10,20,30,40,50,60)
    while len(states)<1300:
        states.extend([episode]*rng.choice(lengths))
        episode = not episode
    phase = rng.randrange(60)
    return [False]+states[phase:phase+1200]


def rewrite(data,states):
    result = [data["events"][0]]
    for k,row in enumerate(data["events"][1:],1):
        current = list(row)
        original = data["base"]["busy"][(k-1)//10][1]=="shared"
        initial = data["speeds"][k][int(original)]
        selected = data["speeds"][k][int(states[k])]
        for j in (1,3):
            if row[j]!="":
                noise = row[j]-initial
                assert abs(noise)<=120000
                current[j] = selected+noise
        result.append(current)
    return result


def extract(job):
    label,seed = job
    d,digest = prepare.load(label.replace("holdout","fresh"),seed)
    prior,ev,old = prepare.prior,prepare.ev,prepare.old
    old.old.check_motion(d)
    assert max(abs(x[0]-y[0]) for x,y in zip(d["speeds"],d["speeds"][1:]))<=450001
    block,window,_,_,_ = old.measurements(d)
    travel = prior.travel_channel(d)
    rand = random.Random(f"local-point/anchor/{seed}")
    anchors = {t:d["speeds"][t][0]+rand.randint(-200000,200000) for t in travel}
    _,blocks,refs,_ = prior.inputs(d,block,prior.MAIN,travel)
    bounds = ev.reference_bounds(refs,1200)
    states = schedule(seed)
    alternate = rewrite(d,states)
    packed = []
    for mode,events in (("long",d["events"]),("mixed",alternate)):
        local = ev.received([(r[1] if r[1]!="" else None,r[0]) for r in events[1:]],100)
        dist = ev.distance_support(local,travel)
        baselines = {}
        for cutoff in CUTS:
            radio = [None]+[r[3] if 0<=r[7]<=100*k+cutoff else None
                            for k,r in enumerate(events[1:],1)]
            if cutoff==100:
                assert tuple(radio)==ev.received([(r[3] if r[3]!="" else None,r[7])
                                                   for r in events[1:]],100)
            support = ev.speed_support(local,radio,bounds)+dist
            baselines[cutoff] = ev.Index(support)
        records = []
        for sec in range(1,121):
            t = sec*10
            lag = events[t][7]-100*t if events[t][7]>=0 else -1
            candidate = events[t][3] if 0<=lag<=400 else None
            result = [int(bool(baselines[due].check(t,50))) for due in CUTS]
            if mode=="long":
                start,y = d["base"]["busy"][sec-1]
                previous = old.old.decisions(start,*window(prior.MAIN,sec,"busy"))[0]
            else:
                previous,y = "unknown","shared" if states[t] else "healthy"
            records.append([local[t],candidate,lag,previous,y,*result])
        packed.append(records)
    projections = [prepare.brief(b[0]) for b in blocks]
    return [seed,d["motion_sha"],digest,projections,
            [anchors.get(t) for t in range(10,1201,10)],
            [travel.get(t) for t in range(10,1201,10)],packed]


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("studies",type=Path)
    p.add_argument("fresh",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("--jobs",type=int,default=4)
    args = p.parse_args()
    with ProcessPoolExecutor(args.jobs,initializer=prepare.initialize,
            initargs=(args.studies.resolve(),args.fresh.resolve())) as pool:
        for label,start in SAMPLES:
            prepare.save(args.dest,label,pool.map(extract,((label,i) for i in range(start,start+100))))
