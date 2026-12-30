"""Causal feature extraction. Only timed sensor windows enter this module."""
from math import isfinite, sqrt
from statistics import fmean
from verdicttrace.lab.drives import features, present, AXES

SCALES={"brake":1.0, "turn":1.7}
BASE=["local_abs","local_res","local_span","local_density","radio_abs","radio_res",
      "radio_span","radio_density","local_now","radio_now","abs_rate_gap",
      "local_abs5","local_res5","local_span5","local_density5","radio_abs5",
      "radio_res5","radio_span5","radio_density5"]
EXTRA=[f"{name}_{n}" for n in (5,10,20,35,50)
       for name in ("local_bias","radio_bias","bias_sum","bias_gap","weak","strong",
                    "local_sd","radio_sd","stream_gap","gap_sd","apart","opposed")]
NAMES=BASE+EXTRA

def center_spread(v):
    if not v:
        return 0.,0.
    m=fmean(v)
    return m,sqrt(max(0.,fmean((z-m)**2 for z in v)))

def drift_trace(data,sign,scale):
    """Integral of stated rate minus observed displacement, indexed by sample tick."""
    if not data:
        return []
    out=[(data[0].tick,0.)]
    total=0.
    for a,b in zip(data,data[1:]):
        total+=b.rate*(b.tick-a.tick)*.1-sign*(b.state-a.state)
        out.append((b.tick,total/scale))
    return out

def slopes(trace,start):
    # Compare integrated residuals at several staggered end points, reducing
    # sensitivity to noise in a single pair of boundary samples.
    tail=[(t,x) for t,x in trace if t>=start]
    if len(tail)<2:
        return 0.,0.
    k=max(1,len(tail)//3)
    return center_spread([(b-a)*10/(j-i) for (i,a),(j,b) in zip(tail[:k],tail[-k:])])

def observe(local,radio,axis,tick):
    if axis not in AXES or type(tick) is not int or tick<0:
        raise ValueError("invalid checkpoint")
    left,right=present(local,tick),present(radio,tick)
    for stream in (left,right):
        if any(x.seen_ms<x.tick*100 or not isfinite(x.rate) or not isfinite(x.state) for x in stream):
            raise ValueError("inconsistent observation")
    base=features(left,right,axis)
    scale=SCALES[axis]
    sign=-1 if axis=="brake" else 1
    a,b=(drift_trace(z,sign,scale) for z in (left,right))
    r={x.tick:x.rate for x in right}
    gaps=[(x.tick,(x.rate-r[x.tick])/scale) for x in left if x.tick in r]
    extra=[]
    for n in (5,10,20,35,50):
        u,s=slopes(a,tick-n)
        v,t=slopes(b,tick-n)
        d,e=center_spread([q for j,q in gaps if j>tick-n])
        extra.extend((abs(u),abs(v),abs(u+v),abs(u-v),min(abs(u),abs(v)),max(abs(u),abs(v)),
                      s,t,abs(d),e,abs(d-u+v),float(u*v<0)))
    return tuple(base)+tuple(round(v,5) for v in extra)
