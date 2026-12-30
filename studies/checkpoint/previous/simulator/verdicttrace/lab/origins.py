"""Pre-event similarity check for registered observers, with failure controls.

Only the simulator knows which inputs were copied. The diagnostic sees four
prior traces and their per-axis nominal sensor scales, never a mode or answer.
"""
from itertools import combinations
from math import sqrt
from ..sim import fleet, motion, scenes, corroboration

MODES=("separate","copy","near_copy","three","correlated","sudden_common","late")
SD={"brake":.08,"turn":.13}
HISTORY=12


def distance(x,y,sd):
    if len(x)!=HISTORY or len(y)!=HISTORY or sd<=0:
        raise ValueError("invalid trace length or scale")
    return sqrt(sum((a-b)**2 for a,b in zip(x,y,strict=True))/HISTORY)/sd


def calibration():
    # Lower 1% of the minimum distance in each four-source calibration group.
    vals=[]
    for i in range(600):
        r=scenes.rng("similarity-cal-1",i)
        profiles=[[r.gauss(0,1) for _ in range(HISTORY)] for _ in fleet.SLOTS]
        vals.append(min(distance(a,b,1.) for a,b in combinations(profiles,2)))
    return round(sorted(vals)[5],6)


def origins(history,axis,cut):
    if set(history)!=set(fleet.SLOTS) or axis not in SD or not 0<cut<5:
        raise ValueError("incomplete observer history")
    groups={m:m for m in fleet.SLOTS}
    for a,b in combinations(fleet.SLOTS,2):
        if distance(history[a],history[b],SD[axis])<=cut:
            old,new=sorted((groups[a],groups[b]),reverse=True)
            groups={m:(new if k==old else k) for m,k in groups.items()}
    return groups


def draw(seed,states,axis,mode):
    """Twelve past samples ending 300 ms before the observed event, plus two new ones."""
    if len(states)!=HISTORY+2 or mode not in MODES:
        raise ValueError("bad sensor design")
    sd=SD[axis]
    r=scenes.rng("motion-witness",seed)
    common=[r.gauss(0,sd) for _ in states]
    result={}
    for m in fleet.SLOTS:
        vals=[]
        for i,s in enumerate(states):
            err=r.gauss(0,sd)
            if (mode=="copy" or (mode=="three" and m!="D")
                    or (mode=="sudden_common" and i>=HISTORY)):
                err=common[i]
            elif mode=="near_copy":
                err=common[i]+.12*err
            elif mode=="correlated":
                err=.9*common[i]+sqrt(.19)*err
            # A transient shared observation error is invisible in past samples.
            if i==HISTORY+1 and (mode in ("copy","near_copy","sudden_common")
                                  or (mode=="three" and m!="D")):
                err+=motion.SIGN[axis]*.2*motion.MIN_RATE[axis]*2
            vals.append(round(s+err,6))
        result[m]=vals
    return result


def summarize_observations(readings,axis,cut):
    history={m:v[:HISTORY] for m,v in readings.items()}
    mapping=origins(history,axis,cut)
    claims={m:motion.SIGN[axis]*(v[-1]-v[-2])/.2>=motion.MIN_RATE[axis]
            for m,v in readings.items()}
    return mapping,claims


def control_study(cut):
    """Independent held-out simulated clips, matched across all conditions."""
    stats={}
    for mode in MODES:
        counts=dict(clips=0, flagged=0, fewer_than_three=0, identity_wrong=0,
                    effective_wrong=0, effective_abstain=0)
        for i in range(400):
            axis=motion.AXES[i%2]
            r=scenes.rng("origin-holdout",i)
            active=bool(i%4<2)
            rate=(r.uniform(1.2,2.2) if active else r.uniform(-.15,.15))*motion.MIN_RATE[axis]
            states=[15+motion.SIGN[axis]*rate*t/10 for t in [*range(-14,-2),-2,0]]
            readings=draw(("holdout",i),states,axis,mode)
            assignment,claims=summarize_observations(readings,axis,cut)
            if mode=="late":
                claims={k:v for k,v in claims.items() if k in "AB"}
            expected="support" if active else "oppose"
            before=corroboration.origin_verdict(claims,dict(zip(fleet.SLOTS,fleet.SLOTS)))["status"]
            after=corroboration.origin_verdict(claims,assignment)["status"]
            counts["clips"]+=1
            counts["flagged"]+=len(set(assignment.values()))<4
            counts["fewer_than_three"]+=len(set(assignment.values()))<3
            counts["identity_wrong"]+=before in ("support","oppose") and before!=expected
            counts["effective_wrong"]+=after in ("support","oppose") and after!=expected
            counts["effective_abstain"]+=after in ("split","insufficient")
        stats[mode]=counts
    return stats
