"""Retrospective single-tick speed checks. Only measured values enter these functions.

Time is in 100 ms ticks. Speed and displacement are in integer SI microunits.
The caller supplies paired, lane-filtered reference packets for one five-second
reporting block. No assumption is made about how often primary sources switch.
"""
from dataclasses import dataclass

TICKS = (10,20,30,40,50)
STEP = 450_001
REFERENCE = 200_000
OFFSET = 1_000_000
PRIMARY = 120_000
ANCHOR = 200_000
TRAVEL = 320_000
UNKNOWN = "unknown"
SHARED = "shared"


@dataclass(frozen=True)
class Assumptions:
    simulated_fault_catalogue: bool = False
    paired_and_timed: bool = False
    reference_bounds: bool = False
    fixed_offset: bool = False
    speed_anchor: bool = False
    travel_bound: bool = False
    max_bad_anchors: int = 0


@dataclass(frozen=True)
class Review:
    answer: str
    reason: str
    intervals: tuple = ()
    extra_ms: int = 0


def envelope(reports, constant):
    """Propagate reference ranges in both directions. Index j represents tick j-2."""
    seen = set()
    lower = [-OFFSET if constant else 0]*53
    upper = [10**18]*53
    radius = REFERENCE if constant else REFERENCE+OFFSET
    for slot,tick,value in reports:
        if (any(type(x) is not int for x in (slot,tick,value)) or
                slot in seen or not 1<=slot<=50 or not slot-3<=tick<=slot):
            raise ValueError("Invalid time, duplicate packet or non-integral speed")
        seen.add(slot)
        j = tick+2
        lower[j] = max(lower[j],value-radius)
        upper[j] = min(upper[j],value+radius)
    if not seen:
        return None
    for delta,indices in ((1,range(1,53)),(-1,range(51,-1,-1))):
        for j in indices:
            lower[j] = max(lower[j],lower[j-delta]-STEP)
            upper[j] = min(upper[j],upper[j-delta]+STEP)
    if any(a>b for a,b in zip(lower,upper)):
        return None
    return lower,upper


def primary(local,radio):
    if type(local) is not int or type(radio) is not int:
        return None
    a,b = max(0,max(local,radio)-PRIMARY),min(local,radio)+PRIMARY
    return (a,b) if a<=b else None


def outside(pair,ranges):
    """Withhold if *any* supported speed could explain both primary readings."""
    return (pair is not None and bool(ranges) and
            all(pair[1]<a or pair[0]>b for a,b in ranges))


def at_tick(bounds,k,observation=None):
    """One auxiliary measurement at k only. Offset may change on each reference packet."""
    if bounds is None:
        return ()
    a,b = bounds[0][k+2],bounds[1][k+2]
    if observation is not None:
        if type(observation) is not int:
            raise ValueError("Non-integral auxiliary speed")
        a = max(a,observation-ANCHOR)
        b = min(b,observation+ANCHOR)
    return ((a,b),) if a<=b else ()


def _check(values):
    if len(values)!=5 or any(x is not None and type(x) is not int for x in values):
        raise ValueError("Supply five integer measurements or None for missing observations")


def travel_ranges(bounds,distances):
    """One integrated displacement per second. Assume a common reference bias."""
    _check(distances)
    if bounds is None:
        return ((),)*5
    lower,upper = bounds
    low,high = -OFFSET,min(OFFSET,min(upper))
    for k,d in zip(TICKS,distances):
        if d is None:
            continue
        a = sum(lower[k-7:k+3])-10*(d+TRAVEL)
        b = sum(upper[k-7:k+3])-10*(d-TRAVEL)
        low,high = max(low,a//10),min(high,-((-b)//10))
    if low>high:
        return ((),)*5
    return tuple(((max(0,lower[k+2]-high),upper[k+2]-low),) for k in TICKS)


def calibrated(bounds,anchors,allow_one=False):
    """Union over admissible anchor deletions. Never keep just a preferred hypothesis."""
    _check(anchors)
    if bounds is None:
        return ((),)*5
    lower,upper = bounds
    observations = [(k,z) for k,z in zip(TICKS,anchors) if z is not None]
    # Deleting one retained observation also covers the case where none are wrong.
    omit = [k for k,z in observations] if allow_one and observations else [None]
    support = [set() for _ in TICKS]
    for exclude in omit:
        low,high = -OFFSET,min(OFFSET,min(upper))
        use = [(k,z) for k,z in observations if k!=exclude]
        for t,z in use:
            low = max(low,lower[t+2]-z-ANCHOR)
            high = min(high,upper[t+2]-z+ANCHOR)
        if low>high:
            continue
        ranges = []
        for k in TICKS:
            a,b = max(0,lower[k+2]-high),upper[k+2]-low
            for t,z in use:
                radius = ANCHOR+abs(t-k)*STEP
                a,b = max(a,z-radius),min(b,z+radius)
            if a>b:
                break
            ranges.append((a,b))
        if len(ranges)==5:
            for dest,span in zip(support,ranges):
                dest.add(span)
    return tuple(tuple(sorted(item)) for item in support)


def inspect(earlier,local,radio,arrival_ms,packets,tick,*,assumptions=Assumptions(),
            anchors=(None,)*5,distances=(None,)*5,late=False):
    """Public interface. Arrival is relative to this tick. Assume a closed reference log.

    Missing evidence does not unlock an inference. Preserves previous definite answers.
    An enabled auxiliary input must have arrived by its own deadline. The five
    measurements correspond to ticks 10, 20, 30, 40, 50, respectively.
    """
    if earlier!=UNKNOWN:
        return Review(earlier,"earlier")
    a = assumptions
    if not (a.simulated_fault_catalogue and a.paired_and_timed and a.reference_bounds):
        return Review(UNKNOWN,"unsupported")
    if type(tick) is not int or tick not in TICKS:
        raise ValueError("Bad checkpoint")
    if type(arrival_ms) is not int or not 0<=arrival_ms<=(1100 if late else 100):
        return Review(UNKNOWN,"unavailable")
    pair = primary(local,radio)
    if pair is None:
        return Review(UNKNOWN,"incompatible_or_missing")
    if a.travel_bound and (a.speed_anchor or not a.fixed_offset):
        raise ValueError("Choose one auxiliary type. Travel needs the fixed-offset premise.")
    if (type(a.max_bad_anchors) is not int or a.max_bad_anchors not in (0,1)
            or a.max_bad_anchors and not (a.fixed_offset and a.speed_anchor)):
        raise ValueError("The one-error option needs a block with speed anchors")
    i = TICKS.index(tick)
    bounds = envelope(packets,a.fixed_offset)
    if a.travel_bound:
        ranges = travel_ranges(bounds,distances)[i]
    elif a.fixed_offset:
        ranges = calibrated(bounds,anchors if a.speed_anchor else (None,)*5,a.max_bad_anchors==1)[i]
    elif a.speed_anchor:
        _check(anchors)
        ranges = at_tick(bounds,tick,anchors[i])
    else:
        ranges = at_tick(bounds,tick)
    wait = max((50-tick)*100,arrival_ms-100)
    if outside(pair,ranges):
        return Review(SHARED,"disjoint",ranges,wait)
    return Review(UNKNOWN,"overlap" if ranges else "inconsistent_or_missing",ranges,wait)
