"""Independent motion and sensor implementation for the local stress test.
Only the public output record types are shared with the reference generator.
"""
from math import exp, tan, sin, pi, degrees
from random import Random
from verdicttrace.lab.drives import Reading, Drive

def bound(z,lo,hi):
    return max(lo,min(hi,z))

def path(random):
    # Synthetic follower and lead car. A speed controller with a gap term,
    # limited jerk, and a single-track yaw model integrate at 20 Hz.
    dt=.05
    v=random.uniform(11.,21.)
    lead=v+random.uniform(-1.,1.)
    gap=6.+1.45*v
    accel=steer=heading=0.
    speed=[v]
    turn=[heading]
    next_change=0
    for j in range(2400):
        if j>=next_change:
            next_change=j+random.randint(26,112)
            target=random.uniform(6.,29.)
            bend=random.uniform(-.023,.023)
        lead+=bound((target-lead)*.95,-4.3,2.7)*dt
        gap+=(lead-v)*dt
        desired=bound(.22*(gap-5.-1.45*v)+.9*(lead-v),-5.2,3.1)
        accel+=bound(desired-accel,-4.*dt,4.*dt)
        v=bound(v+accel*dt,2.5,33.)
        steer+=bound((bend-steer)*2.2,-.045,.045)*dt
        heading+=degrees(v*tan(steer)/2.72)*dt
        if j%2:
            speed.append(v)
            turn.append(heading)
    return speed,turn

def make(idx):
    token=f"route-follow-2026-{idx:04d}"
    mr=Random(token+"-vehicle")
    rng=Random(token+"-schedule")
    axis="brake" if idx%2==0 else "turn"
    state=path(mr)[idx%2]
    factor=1. if axis=="brake" else 1.7
    sign=-1 if axis=="brake" else 1
    order=["normal","normal","cadence","local","external","dual","shared","outage"]
    rng.shuffle(order)
    # Each pair of block durations sums to 30 s. Change order between drives.
    sizes=[]
    for _ in range(4):
        n=rng.randint(8,22)
        sizes.extend([n,30-n])
    rng.shuffle(sizes)
    labels=[]
    truth=list(state)
    profile=[]
    for mode,n in zip(order,sizes):
        drift=rng.uniform(1.05,3.15)*factor*rng.choice([-1,1])
        cross=rng.uniform(.62,1.35)*rng.choice([-1,1])
        ramp_time=rng.uniform(1.4,5.4)
        labels.extend([mode]*n)
        for j in range(1,n*10+1):
            weight=1-exp(-.1*j/ramp_time)
            profile.append((mode,weight*drift,cross))
            if mode=="shared":
                truth[len(profile)]+=drift*sin(pi*j/(n*10))**2
    # Two streams with autocorrelated measurement errors and independent delays.
    streams=[]
    for side in (0,1):
        stream=[]
        r=Random(token+f"-sensor-{side}")
        h=q=0.
        scale=r.uniform(.8,1.35)*factor
        for tick,(mode,bias,cross) in enumerate([("normal",0.,1.)]+profile):
            h=.72*h+r.gauss(0,.045*scale)
            q=.55*q+r.gauss(0,.205*scale)
            delay=round(bound(r.gauss(27.+side*2,10.),3.,72.))
            drop=r.random()<.018
            if tick and ((mode=="outage" and side) or (mode=="cadence" and tick%2) or drop):
                continue
            prev=stream[-1].tick if stream and tick-stream[-1].tick<=2 else max(0,tick-1)
            rate=sign*(state[tick]-state[prev])*10/max(1,tick-prev)
            if mode in (("local","dual") if not side else ("external","dual")):
                rate+=bias*(cross if mode=="dual" and side else 1.)
            stream.append(Reading(tick,tick*100+delay,round(state[tick]+h,3),round(rate+q,3)))
        streams.append(tuple(stream))
    assert len(labels)==120 and len(truth)==1201
    return Drive(token,axis,*streams,tuple(labels),tuple(truth))
