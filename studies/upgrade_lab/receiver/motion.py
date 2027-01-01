"""Standard-library inference copy of the original 26 feature definitions. See export_model.py."""
import math
from dataclasses import dataclass
from collections import deque
HORIZON = 15_000_000_000

@dataclass(frozen=True)
class Motion:
    received_ns: int
    sent_ns: int
    alias: int
    speed: float
    accel: float
    x: float
    y: float

def motion_features(obs, past):
    """One history map per receiver file. Use a temporary alias only as a cache key."""
    prev = past.get(obs.alias)
    if prev is None or obs.sent_ns > prev.sent_ns:
        past[obs.alias] = obs
    now = (obs.speed, obs.accel)
    dt = (obs.sent_ns-prev.sent_ns)*1e-9 if prev else 0.
    if not .02 <= dt <= 2.5:
        return now + (0, 0., 0., 0.)
    derivative = (obs.speed-prev.speed)/dt
    displacement_speed = math.hypot(obs.x-prev.x, obs.y-prev.y)/dt
    return now + (1, derivative, abs(derivative-obs.accel),
                  abs(displacement_speed - (prev.speed+obs.speed)/2))

def contextual_features(obs, past, peaks):
    """Retain the strongest consistency residual in the last five receive seconds."""
    recent = peaks.setdefault(obs.alias, deque())
    current = motion_features(obs, past)
    if not current[2]:
        recent.clear()
    while recent and obs.received_ns - recent[0][0] > 5_000_000_000:
        recent.popleft()
    while recent and current[4] >= recent[-1][1]:
        recent.pop()
    recent.append((obs.received_ns,current[4]))
    return current + (recent[0][1],)

def features(obs, past, peaks, history):
    base = contextual_features(obs, past, peaks)
    recent = history.setdefault(obs.alias, deque())
    if not base[2]:
        recent.clear()
    while recent and obs.received_ns - recent[0][0] > HORIZON:
        recent.popleft()
    # Only receiver-observed history. Units are seconds, metres and m/s.
    seconds = (obs.received_ns - recent[0][0]) * 1e-9 if recent else 0.0
    drop = max([obs.speed] + [r[1] for r in recent]) - obs.speed
    peak = max([base[4]] + [r[2] for r in recent])
    last = recent[-1] if recent else None
    dt = (obs.sent_ns - last[5]) * 1e-9 if last else 0.0
    moved = math.hypot(obs.x - last[3], obs.y - last[4]) if last else 0.0
    stopped = abs(obs.speed) < .2
    duration = 0.0
    if stopped and last and last[6]:
        duration = min(15., last[7] + dt)
    frozen = 0
    if stopped and last and last[6] and moved < .025:
        frozen = min(10, last[8] + 1)
    recent.append((obs.received_ns, obs.speed, base[4], obs.x, obs.y,
                   obs.sent_ns, stopped, duration, frozen))
    counts = tuple(sum(r[0] >= obs.received_ns - window for r in recent)
                   for window in (1_000_000_000, 5_000_000_000))
    return base + (seconds, drop, peak, duration, dt, moved, frozen, *counts)

def get_features(obs, past, peaks, history, dwell):
    x = features(obs,past,peaks,history)
    seq = dwell.setdefault(obs.alias,deque())
    if obs.speed>=.2 or not x[2]:
        seq.clear()
    while seq and obs.received_ns-seq[0][0]>HORIZON:
        seq.popleft()
    if obs.speed<.2:
        seq.append((obs.received_ns,obs.x,obs.y,x[12] if seq else 0))
    if len(seq)<2:
        return x+(0.,)*10
    _,xs,ys,steps = zip(*seq)
    steps=steps[1:]
    radii = [(s-obs.x)**2 + (t-obs.y)**2 for s,t in zip(xs,ys)]
    return x+(len(seq),max(xs)-min(xs),max(ys)-min(ys),sum(steps)/len(steps),
              max(steps),sum(radii)/len(seq),max(radii),
              *(sum(z<=c for z in steps)/len(steps) for c in (.05,.15,.30)))

