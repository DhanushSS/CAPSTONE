"""Seed-separated test of jump handling and optional simulated odometry."""
import csv
import gzip
import json
import random
import sys
from pathlib import Path
import numpy as np

from path_bounds import distance_path, report_limits, forward_motion
from intervals import inertial_bounds, budget_flags
from drift import Support, primary, flags, references, project, AMP, INF, Q
from series import observations, schedule
from reset import jump, union_models, decide


def perturb(seed, mode):
    if mode == 'double':
        return jump(seed,'two_jumps')
    rand = random.Random(f'vt-independent-jumps-{seed}')
    cuts = sorted(rand.sample(range(1,120), int(mode)))
    sign = rand.choice((-1,1))
    size = rand.randint(550000,850000)
    phase = rand.randrange(20)
    return [sign*size*(-1)**sum(t>=cut for cut in cuts)+150000-30000*abs((t+phase)%20-10)
            for t in range(120)]


def simulate_increments(folder, rows):
    """Sensor simulator only. The interval test never reads motion truth or seed."""
    increments, alternate, noise, present, truth = [],[],[],[],[]
    for row in rows:
        seed = row[0]
        group = {910:'sumo',912:'stops',914:'close',930:'sumo',932:'stops'}[seed//1000]
        with gzip.open(folder/'raw'/group/f'{seed}.json.gz') as f:
            raw = json.load(f)
        assert raw['motion_sha']==row[1]
        speed = np.asarray(raw['speeds'], dtype=np.int64)
        change = np.diff(speed,axis=0)
        increments.append(change[:,0].reshape(120,10))
        alternate.append(change[:,1].reshape(120,10))
        truth.append(speed[10::10,0])
        rng = np.random.default_rng(6000000+seed)
        noise.append(rng.uniform(-1,1,(120,10)))
        present.append(rng.random(120) >= .10)
    return tuple(np.array(a) for a in (increments,alternate,noise,present,truth))


def one_jump(base,aux,pair,opened):
    hits = np.zeros_like(opened)
    for start in range(0,len(aux),32):
        part = slice(start,start+32)
        def subset(x):
            return Support(x.low[part],x.high[part],x.ok[part])
        model = union_models(subset(base),aux[part])
        hits[part],_ = decide(model,subset(pair),opened[part])
    return hits


def summarize(group,mode,rows,baseline,all_flags,opened,shared,output,per_drive):
    positive = opened & shared
    negative = opened & ~shared
    rng = np.random.default_rng(551717)
    strata = np.array([r[0]//1000 for r in rows])
    ids = [np.flatnonzero(strata==s) for s in np.unique(strata)]
    samples = np.hstack([rng.choice(i,(5000,len(i))) for i in ids])
    denominator = positive.sum(1)[samples].sum(1)
    for name,(found,valid) in all_flags.items():
        assert not (found & ~opened).any()
        right = (found & positive).sum(1)
        wrong = (found & negative).sum(1)
        difference = right-(baseline & positive).sum(1)
        low,high = np.percentile(100*difference[samples].sum(1)/denominator,[2.5,97.5])
        output.append(dict(group=group,case=mode,method=name,drives=len(rows),
            faults=int(positive.sum()),correct=int(right.sum()),other=int(negative.sum()),
            false=int(wrong.sum()),recovery=round(100*right.sum()/positive.sum(),4),
            delta_pp_vs_wide=round(100*difference.sum()/positive.sum(),4),
            low=round(low,4),high=round(high,4),unsupported_drives=int((~valid).sum()),
            drives_with_false=int((wrong>0).sum())))
        for i,r in enumerate(rows):
            per_drive.append(dict(group=group,case=mode,method=name,seed=r[0],
                faults=int(positive[i].sum()),correct=int(right[i]),other=int(negative[i].sum()),
                false=int(wrong[i]),supported=int(valid[i])))


def run(folder, result):
    with gzip.open(folder/'data/drives.jsonl.gz','rt') as f:
        data = [json.loads(line) for line in f]
    assert [r[0] for r in data] == [start+i for start,n in ((910000,200),(912000,200),(914000,100)) for i in range(n)]
    assert len({r[1] for r in data}) == 500
    scores,drives = [],[]
    for group,rows in [('main',data[:400]),('close',data[400:])]:
        increments,other,noise,present,truth = simulate_increments(folder,rows)
        travel = np.asarray([[v if v is not None else INF for v in r[5]] for r in rows])
        seq,opened,shared,_ = schedule(rows,'long')
        pair = primary(seq,400)
        for mode in ('constant','1','double','2','3','common'):
            ref,aux,ideal = observations(rows,'common' if mode=='common' else 'joint')
            if mode not in ('constant','common'):
                shift = np.array([perturb(r[0],mode) for r in rows])
                aux = np.where(ideal==INF,INF,ideal+shift)
            base = references(ref)
            unbounded = project(base,aux,2*AMP)
            wide = flags(pair,unbounded,opened)
            old = one_jump(base,aux,pair,opened)
            tested = {'wide':(wide,unbounded.ok[:,0]),'one_plus_fallback':(wide|old,unbounded.ok[:,0]),
                      'two_budget':budget_flags(base,aux,pair,opened)}
            gradual = project(base,aux)
            tested['gradual'] = flags(pair,gradual,opened),gradual.ok[:,0]
            distance_only = inertial_bounds(unbounded,travel,np.zeros_like(increments),np.ones_like(present),Q)
            tested['distance_only'] = flags(pair,distance_only,opened),distance_only.ok[:,0]
            path = distance_path(*report_limits(ref,aux),travel)
            tested['distance_path'] = flags(pair,path,opened),path.ok[:,0]
            past = forward_motion(aux,travel,increments+np.rint(noise*20000).astype(np.int64),present,20000)
            tested['forward_motion'] = flags(pair,past,opened),past.ok[:,-1]
            if mode!='common':
                for m in (past,path):
                    assert m.ok.all() and ((m.low<=truth)&(truth<=m.high)).all()
                    assert not (flags(pair,m,opened) & ~shared).any()
            for name,delta,source_error,bound in (
                ('increment_only',increments,20000,20000),
                ('distance_increment',increments,20000,20000),
                ('larger_noise',increments,50000,50000),
                ('underestimated_noise',increments,100000,20000),
                ('wrong_vehicle',other,20000,20000)):
                values = delta + np.rint(noise*source_error).astype(np.int64)
                distance = np.full_like(travel,INF) if name=='increment_only' else travel
                tightened = inertial_bounds(base,distance,values,present,bound)
                if mode!='common' and source_error==bound and name!='wrong_vehicle':
                    assert tightened.ok.all() and ((tightened.low<=truth)&(truth<=tightened.high)).all()
                tested[name] = budget_flags(tightened,aux,pair,opened)
                if name != 'increment_only':
                    # No assumption on how often the auxiliary bias changes. Apply the
                    # measured motion constraints AFTER unrestricted speed projection.
                    direct = inertial_bounds(unbounded,distance,values,present,bound)
                    key = 'motion_wide' if name == 'distance_increment' else 'wide_'+name
                    tested[key] = flags(pair,direct,opened),direct.ok[:,0]
                    if mode != 'common' and source_error==bound and name!='wrong_vehicle':
                        assert direct.ok.all() and ((direct.low<=truth)&(truth<=direct.high)).all()
                        assert not (tested[key][0] & ~shared).any()
            if mode not in ('3','common'):
                for name in ('wide','two_budget','increment_only','distance_increment','larger_noise'):
                    hit, valid = tested[name]
                    assert valid.all() and not (hit & ~shared).any(), (group,mode,name)
            summarize(group,mode,rows,wide,tested,opened,shared,scores,drives)
            print(group,mode,'finished',flush=True)
    for name,records in [('speed',scores),('drive_scores',drives)]:
        with (result/(name+'.csv')).open('w',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=records[0])
            writer.writeheader()
            writer.writerows(records)


if __name__ == '__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
