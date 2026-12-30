"""Longitudinal and yaw traces with disjoint motion generators. SI units, 10 Hz."""
from dataclasses import dataclass
from math import sin, pi
from ..sim.scenes import rng, key

SESSIONS = {"train":80,"calibration":40,"holdout":40,"transfer":40}
CAUSES = ("normal","cadence","local","external","dual","shared","outage")
AXES = ("brake","turn")
DURATION = 120
HZ = 10


def harmonic(motion, axis):
    """A smoothly varying speed or heading, with independent random phases."""
    phases = [motion.uniform(0,2*pi) for _ in range(3)]
    periods = [motion.uniform(lo,hi) for lo,hi in ((7,10),(12,18),(33,50))]
    bias = 21 if axis=="brake" else 0
    scale = 1 if axis=="brake" else 2
    return [round(bias+scale*sum(a*sin(2*pi*i/(HZ*p)+phase)
                                   for p,phase,a in zip(periods,phases,(3,2,3))),6)
            for i in range(DURATION*HZ+1)]


def piecewise(motion, axis):
    """Alternative numerical drive. Rate approaches a sequence of new targets."""
    lo, hi = ((7.,35.) if axis=="brake" else (-35.,35.))
    state = (hi+lo)*.5
    values = [state]
    change = 0.
    remaining = 0
    for _ in range(DURATION*HZ):
        if remaining<=0:
            remaining = motion.randint(9,42)
            target = motion.uniform(-5.5,5.5)*(1 if axis=="brake" else 1.8)
        change += (target-change)*.22
        state += change/HZ
        if not lo<=state<=hi:
            state = min(hi,max(lo,state))
            change = 0.
            target *= -1
        values.append(round(state,6))
        remaining -= 1
    return values


@dataclass(frozen=True)
class Reading:
    tick: int
    seen_ms: int
    state: float
    rate: float


@dataclass(frozen=True)
class Drive:
    session: str
    axis: str
    local: tuple
    radio: tuple
    truth: tuple
    states: tuple


def generate(split,index):
    if split not in SESSIONS or type(index) is not int or not 0<=index<SESSIONS[split]:
        raise ValueError("invalid drive")
    token = key("long-drive-1",split,index)
    axis = AXES[index%2]
    motion,setup = rng(token,"motion"),rng(token,"changes")
    transfer = split=="transfer"
    nominal = (piecewise if transfer else harmonic)(motion,axis)
    phases = list(CAUSES[1:])
    setup.shuffle(phases)
    phases = ["normal",*phases,"normal"]
    slope = setup.uniform(1.6,3.8)*(1 if axis=="brake" else 1.7)*setup.choice([-1,1])
    true = list(nominal)
    left,right,labels = [],[],[]
    sign = -1 if axis=="brake" else 1
    jitter = 1.8 if transfer else 1.
    noise = [rng(token,k) for k in ("l","r")]
    for tick in range(DURATION*HZ+1):
        phase = phases[max(0,tick-1)//150]
        at = ((tick-1)%150+1)/150 if tick else 0.
        ramp = min(1,at*1.5)
        if phase=="shared":
            # Both observed streams miss a physical excursion. Sensor data alone
            # cannot distinguish this from the unperturbed world.
            true[tick] = round(nominal[tick]+slope*sin(pi*at)**2,6)
        if tick and tick%HZ==0:
            labels.append(phase)
        for side,out in enumerate((left,right)):
            if (phase=="outage" and side==1) or (phase=="cadence" and tick%2):
                continue
            prev = out[-1].tick if out and tick-out[-1].tick<=2 else max(0,tick-1)
            rate = sign*(nominal[tick]-nominal[prev])*HZ/max(1,tick-prev)
            if (side==0 and phase in ("local","dual")) or (side==1 and phase in ("external","dual")):
                rate += slope*ramp*(-1 if side else 1)
            r = noise[side]
            scale = jitter*(1 if axis=="brake" else 1.7)
            delay = r.randint(4,36 if not transfer else 48)
            out.append(Reading(tick,tick*100+delay,round(nominal[tick]+r.gauss(0,.035*scale),6),
                               round(rate+r.gauss(0,.13*scale),6)))
    return Drive(token,axis,tuple(left),tuple(right),tuple(labels),tuple(true))


def present(stream,tick):
    """Only the last contiguous segment available 40 ms after the decision tick."""
    latest = {}
    for x in stream:
        if not tick-50<=x.tick<=tick or x.seen_ms>tick*100+40:
            continue
        if x.tick in latest and x!=latest[x.tick]:
            return ()
        latest[x.tick]=x
    if tick not in latest:
        return ()
    tail=[]
    for t in sorted(latest,reverse=True):
        if tail and tail[-1].tick-t>2:
            break
        tail.append(latest[t])
    return tuple(reversed(tail))


def stats(rows,sign,span):
    if not rows:
        return (0.,0.,0.,0.)
    part=[a for a in rows if a.tick>=rows[-1].tick-span]
    intervals=[(b.tick-a.tick,b.rate) for a,b in zip(part,part[1:])]
    width=sum(g for g,_ in intervals)
    if not width:
        return (0.,0.,0.,0.)
    expected=sum(g*v for g,v in intervals)/HZ
    actual=sign*(part[-1].state-part[0].state)
    diff=(expected-actual)*HZ/width
    return (abs(diff),diff,width/span,len(intervals)/width)


def features(left,right,axis):
    sign=-1 if axis=="brake" else 1
    short=(*stats(left,sign,10),*stats(right,sign,10),float(bool(left)),float(bool(right)),
           abs(left[-1].rate-right[-1].rate) if left and right else 0.)
    long=(*stats(left,sign,50),*stats(right,sign,50))
    return tuple(round(x,5) for x in (*short,*long))


def windows(d):
    for sec in range(1,DURATION+1):
        tick=sec*HZ
        left,right=(present(x,tick) for x in (d.local,d.radio))
        yield dict(session=d.session,axis=d.axis,second=sec,x=features(left,right,d.axis),
                   complete=bool(left and right),truth=d.truth[sec-1])
