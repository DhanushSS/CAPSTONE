"""Matched counterfactuals from software trajectories, with disjoint seed namespaces."""
import hashlib
from math import ceil
from random import Random
from dataclasses import dataclass
from ..policy import EVENT_MS
from ..io import number
from .motion import Sample, AXES, visible, discrepancy, MIN_RATE

# Order, validity, unreliable input layer. These fields never enter motion.decide.
FAMILIES = {
    "genuine":       ("valid","none"),
    "abrupt":        ("valid","none"),
    "faster_local":  ("valid","none"),
    "local_drift":   ("valid","local"),
    "other_actor":   ("valid","none"),
    "local_blind":   ("valid","local"),
    "local_missing": ("valid","none"),
    "radio_late":    ("valid","none"),
    "sensor_error":  ("fault","radio"),
    "distortion":    ("misleading","radio"),
    "radio_only":    ("misleading","radio"),
    "shared_error":  ("misleading","shared"),
    "local_late":    ("misleading","radio"),
    "history_gap":   ("misleading","radio")
}
CHANNELS = ("normal","normal","late","bypass","loss","unobserved")
PROFILES = ("nominal","stress")
CAL_GROUPS = 160
CAL_Q = 0.98


def key(*items):
    return hashlib.sha256("/".join(map(str,items)).encode("ascii")).hexdigest()[:24]


def rng(*items):
    return Random(int(key(*items),16))


@dataclass(frozen=True)
class Scene:
    event: str
    axis: str
    local: tuple
    radio: tuple
    peers: tuple
    channel: dict
    truth: dict


class Drive:
    """One base motion, observed under related alternatives with matched noise."""
    def __init__(self, seed, group, axis, profile="nominal", phase="evaluation"):
        number(seed,0,2**31-1)
        number(group,0,100000)
        if axis not in AXES or profile not in PROFILES or phase not in ("calibration","evaluation"):
            raise ValueError("bad scene parameters")
        self.base = key("vt03",phase,seed,group,axis)
        self.axis = axis
        self.profile = profile
        self.group = group
        self.scale = 1 if profile=="nominal" else 2.5
        r = rng(self.base,"geometry")
        self.v0 = r.uniform(13,24)
        self.h0 = r.uniform(-20,20)
        self.pos0 = r.uniform(50,160)
        self.rate = r.uniform(3.0,7.6) if axis=="brake" else r.uniform(4,9.5)
        self.onset = r.choice([200,300,400,500,600])
        self.actor = r.randint(3,99999)
        self.lane = r.randint(1,3)
        self.delay = r.randint(6,46)
        self.calmbase = r.uniform(-0.25,0.25)
        self.trajectories = {k:self._trace(k) for k in ("active","abrupt","calm")}

    def _trace(self, kind):
        """Integrate speed, along-path distance and heading every 50 ms."""
        velocity, x, angle = self.v0, self.pos0, self.h0
        rows = []
        for t in range(0, EVENT_MS+1, 50):
            if kind=="calm":
                rate = self.calmbase
            elif kind=="abrupt":
                rate = self.rate if t>900 else self.calmbase
            else:
                ramp = max(0,min(1,(t-self.onset)/200))
                rate = (1-ramp)*self.calmbase+ramp*self.rate
            if t:
                next_v = velocity - (rate*.05 if self.axis=="brake" else 0)
                x += (velocity+next_v)*.025
                velocity = next_v
                angle += rate*.05 if self.axis=="turn" else 0
            rows.append((t,x,velocity if self.axis=="brake" else angle,rate))
        return rows

    def stream(self, kind, source, effect="", *, other=False, step=100):
        trace = self.trajectories[kind]
        rows = []
        # Common random numbers across all alternatives for the same sensor and tick.
        for i,(t,x,state,rate) in enumerate(trace):
            if t%step:
                continue
            r = rng(self.base,source,t)
            if i and step==100:
                rate = (rate+trace[i-1][3])/2
            if effect=="drift":
                rate -= self.rate*.82*max(0,(t-300)/700)
            if effect=="bad_rate" and t>=800:
                rate = self.rate
            state_noise = .028 if self.axis=="brake" else .054
            rate_noise = .12 if self.axis=="brake" else .23
            # Abrupt histories can have incomplete final coverage.
            lag = r.randint(3,18) if source=="local" else r.randint(8,30)
            if effect=="late" and t==EVENT_MS:
                lag += 60
            if effect=="gap" and 600 <= t < 1000:
                continue
            rows.append(Sample(t,t+lag,self.actor+int(other),self.lane,
                        round(x+r.gauss(0,.13*self.scale),4),
                        round(state+r.gauss(0,state_noise*self.scale),5),
                        round(rate+r.gauss(0,rate_noise*self.scale),5)))
        return tuple(rows)

    def scenes(self):
        # Schedule varies across drives and is identical in each matched comparison.
        axis_offset = 0 if self.axis=="brake" else 3
        channel = dict(mode=CHANNELS[(self.group+axis_offset)%len(CHANNELS)], delay_ms=self.delay)
        active_l, active_r = self.stream("active","local"), self.stream("active","radio")
        quiet_l = self.stream("calm","local")
        bad_r = self.stream("calm","radio","bad_rate")
        pairs = {
            "genuine": (active_l,active_r),
            "abrupt": (self.stream("abrupt","local"),self.stream("abrupt","radio")),
            "faster_local": (self.stream("active","local",step=50),active_r),
            "local_drift": (self.stream("active","local","drift"),active_r),
            "other_actor": (self.stream("calm","local",other=True),active_r),
            "local_blind": (quiet_l,active_r),
            "local_missing": ((),active_r),
            "radio_late": (active_l,self.stream("active","radio","late")),
            "sensor_error": (quiet_l,bad_r),
            "distortion": (quiet_l,bad_r),
            "radio_only": (quiet_l,active_r),
            "shared_error": (active_l,active_r),
            "local_late": (self.stream("calm","local","late"),active_r),
            "history_gap": (quiet_l,self.stream("calm","radio","gap")),
        }
        for case,(validity,layer) in FAMILIES.items():
            loc,rad = pairs[case]
            truth_kind = ("abrupt" if case=="abrupt" else
                          "active" if validity=="valid" else "calm")
            # In the common-mode negative control all observers inherit a wrong input.
            observed_kind = "active" if case=="shared_error" else truth_kind
            rate = self.trajectories[observed_kind][-1][3]
            peers = tuple(round(rate+rng(self.base,"peer",j).gauss(0,.17*self.scale),4)
                          for j in range(4))
            actual = self.trajectories[truth_kind][-1][3]
            assert (actual >= MIN_RATE[self.axis]) == (validity=="valid")
            yield Scene(key(self.base,case),self.axis,loc,rad,peers,channel,
                        dict(family=case,validity=validity,layer=layer,actual=round(actual,5)))


def quantile(xs):
    return sorted(xs)[ceil(len(xs)*CAL_Q)-1]


def calibrate(seed):
    """Separate synthetic normal sessions only. No selection using test outcomes."""
    cuts = {}
    for axis in AXES:
        left, right, gap = [], [], []
        for n in range(CAL_GROUPS):
            d = Drive(seed,n,axis,phase="calibration")
            kind = ("active","calm","abrupt")[n%3]
            a,b = visible(d.stream(kind,"local")), visible(d.stream(kind,"radio"))
            left.append(discrepancy(a,axis))
            right.append(discrepancy(b,axis))
            gap.append(round(abs(a[-1].rate-b[-1].rate),6))
        cuts[axis] = dict(local=quantile(left),radio=quantile(right),gap=quantile(gap))
    return dict(groups_per_axis=CAL_GROUPS, quantile=CAL_Q, cuts=cuts)
