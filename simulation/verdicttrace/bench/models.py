"""Transparent research baselines. These models never drive the simulated gate."""
from bisect import bisect_left
from collections import Counter, deque
import math

# Fixed before any scoring. The first two features are current message only.
FEATURES = ("speed_mps", "acceleration_mps2", "has_history",
            "speed_derivative_mps2", "acceleration_residual", "position_residual_mps")
EXTENDED = FEATURES + ("recent_peak_residual_5s",)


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


class ByteModel:
    """Learn separate byte marginals for each observed channel on normal frames."""
    def __init__(self, frames):
        if not frames:
            raise ValueError("empty training input")
        tables = {}
        for frame in frames:
            if len(frame.payload) != 8:
                raise ValueError("expected eight bytes")
            if frame.channel not in tables:
                tables[frame.channel] = [Counter() for _ in range(8)]
            for b, value in enumerate(frame.payload):
                tables[frame.channel][b][value] += 1
        self.bits = {
            key: [[-math.log2((c[v]+1)/(sum(c.values())+256)) for v in range(256)]
                  for c in tables[key]] for key in tables}
        # Reserve a score beyond any known channel, including a channel seen just once.
        self.unknown = max(sum(max(z) for z in bits) for bits in self.bits.values()) + 1.

    def score(self, frame):
        bits = self.bits.get(frame.channel)
        if bits is None:
            return self.unknown
        return sum(b[v] for b,v in zip(bits, frame.payload, strict=True))


def _cuts(values):
    """At most 31 deterministic training quantiles on each continuous field."""
    values = sorted(values)
    return sorted({values[(j*len(values))//32] for j in range(1,32)}-{values[-1]})


def fit_tree(x, y, weights=None, *, depth=4, min_rows=100):
    """Weighted CART-style tree with fixed histogram cuts and Gini impurity."""
    if not x or len(y) != len(x) or set(y) != {0,1} or min_rows < 1 or depth < 0:
        raise ValueError("expected two aligned training classes")
    width = len(x[0])
    if not width or any(len(r)!=width or not all(map(math.isfinite,r)) for r in x):
        raise ValueError("invalid feature matrix")
    w = [1.]*len(y) if weights is None else weights
    if len(w)!=len(y) or any(v<=0 or not math.isfinite(v) for v in w):
        raise ValueError("invalid observation weight")
    cuts = [_cuts(col) for col in zip(*x)]
    bins = [[bisect_left(c, row[j]) for row in x] for j,c in enumerate(cuts)]

    def impurity(p, q):
        return 2*p*q/(p+q) if p+q>0 else 0.

    def grow(indices, remaining):
        positive = sum(w[i] for i in indices if y[i])
        negative = sum(w[i] for i in indices if not y[i])
        leaf = dict(score=positive/(positive+negative), train_rows=len(indices))
        if remaining == 0 or min(positive,negative)==0 or len(indices)<2*min_rows:
            return leaf
        best, loss = None, impurity(positive,negative)
        for j,c in enumerate(cuts):
            if not c:
                continue
            hist = [[0.,0.,0] for _ in range(len(c)+1)]
            for i in indices:
                bucket = hist[bins[j][i]]
                bucket[y[i]] += w[i]
                bucket[2] += 1
            lp=ln=0.
            n=0
            for k,(neg,pos,size) in enumerate(hist[:-1]):
                ln+=neg
                lp+=pos
                n+=size
                if min(n,len(indices)-n)<min_rows:
                    continue
                new_loss = impurity(lp,ln) + impurity(positive-lp,negative-ln)
                if new_loss < loss-1e-9:
                    loss,best = new_loss,(j,k)
        if best is None:
            return leaf
        j,k = best
        left = [i for i in indices if bins[j][i]<=k]
        right = [i for i in indices if bins[j][i]>k]
        return dict(feature=j, cut=cuts[j][k], train_rows=len(indices),
                    low=grow(left,remaining-1), high=grow(right,remaining-1))
    return grow(list(range(len(y))),depth)


def tree_score(model, x):
    while "feature" in model:
        model = model["low" if x[model["feature"]] <= model["cut"] else "high"]
    return model["score"]
