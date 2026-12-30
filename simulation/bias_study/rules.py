"""Evidence filters for simulated post-event suggestions only.

Inputs contain state readings, arrival delays and calibration values only.
No drive generator, truth, labels, network or vehicle action is accessible here.
"""
from dataclasses import dataclass
from itertools import combinations
from math import isfinite
from random import Random
from statistics import median
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"extension"))
from witness import check as old_check, direction
from advisory import SLOTS, SD, min_scatter

RULES=("previous","three","reference","history","combined")
@dataclass(frozen=True)
class Packet:
    delay: int
    target: tuple
    control: tuple | None
    past: tuple

def dispersion(pairs):
    if len(pairs)==4:
        return min_scatter(pairs)
    if len(pairs)!=3:
        raise ValueError("use three or four readings")
    return sum((a[j]-b[j])**2/3. for a,b in combinations(pairs,2) for j in (0,1))

def calibration3():
    rng=Random("vt-scatter-three-20261229")
    return sorted(dispersion([(rng.gauss(0,1),rng.gauss(0,1)) for i in range(3)]) for j in range(10000))[99]

def packet_ok(p):
    if type(p.delay)!=int or p.delay<0:
        return False
    def ok(q,n):
        return isinstance(q,tuple) and len(q)==n and all(type(x) in (int,float) and isfinite(x) for x in q)
    return ok(p.target,2) and ok(p.past,5) and (p.control is None or ok(p.control,2))

def vote(axis,left,right,hist,packets,limit,cuts):
    """hist is the mean of both primary readings at five times, with gaps allowed."""
    if (axis not in SD or limit not in (40,100) or not set(packets)<=set(SLOTS)
        or len(hist)!=5 or any(x is not None and not isfinite(x) for x in hist)
        or not all(packet_ok(p) for p in packets.values())):
        raise ValueError("invalid evidence")
    if any(len(v)!=2 or not all(isfinite(x) for x in v) for v in (left,right)):
        raise ValueError("bad primary readings")
    live=[m for m in SLOTS if m in packets and packets[m].delay<=limit]
    ok=dict.fromkeys(RULES,False)
    if len(live)<3:
        return ok
    sd=SD[axis]
    val=dispersion([tuple(x/sd for x in packets[m].target) for m in live])
    if not 0<cuts[len(live)]<10:
        raise ValueError("invalid cutoff")
    if val<=cuts[len(live)]:
        return ok
    signs={m:direction(left,right,packets[m].target,5.*sd) for m in live}
    for side in (-1,1):
        supporters=[m for m in live if signs[m]==side]
        if len(supporters)<3:
            continue
        ok["three"]=True
        ok["previous"]=len(live)==4
        ref=set()
        trend=set()
        for m in supporters:
            p=packets[m]
            if p.control is not None and max(abs(x) for x in p.control)<=3.*sd:
                ref.add(m)
            past=[s-x for s,x in zip(p.past,hist) if x is not None]
            now=[s-(a+b)*.5 for s,a,b in zip(p.target,left,right,strict=True)]
            if len(past)>=3 and abs(median(now)-median(past))>4.*sd:
                trend.add(m)
        ok.update(reference=len(ref)>=3,history=len(trend)>=3,combined=len(ref&trend)>=3)
        break
    return ok

def original_check(left,right,packets,axis,cut):
    return old_check(left,right,{m:(p.delay,p.target) for m,p in packets.items()},axis,cut)["checked"]
