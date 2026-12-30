"""History can inform a simulated review. It never acquires a new timestamp."""
from dataclasses import dataclass
from . import motion
from .followup import cautious

LIMITS = (100, 200, 300)
METHODS = ("current", "last", *(str(n) for n in LIMITS))


@dataclass(frozen=True)
class Prior:
    series: tuple = ()
    # An aligned history can still support the warning or be inconclusive.
    reason: str = "absent"
    contradicts: bool = False

    @property
    def age(self):
        return motion.EVENT_MS - self.series[-1].t if self.series else None

    def eligible(self, limit):
        return self.reason == "aligned" and 0 < self.age <= limit


def past_tail(rows):
    """Take a past-only, unambiguous trailing segment. Refuse any current input."""
    by_time = {}
    for s in rows:
        if s.seen > motion.CUTOFF_MS or s.t > motion.EVENT_MS:
            continue
        if s.t == motion.EVENT_MS or (s.t in by_time and s != by_time[s.t]):
            return ()
        by_time[s.t] = s
    out = []
    for t in sorted(by_time, reverse=True):
        s = by_time[t]
        if out:
            prev = out[-1]
            if (prev.actor, prev.lane) != (s.actor, s.lane) or prev.t - t > 150:
                break
        out.append(s)
    return tuple(reversed(out))


def conflicts(l, r, axis, gap):
    return l.rate < motion.MIN_RATE[axis] <= r.rate and r.rate - l.rate > gap


def inspect(local, radio_view, axis, cuts):
    """Input is sensor data only. Clock offset and true gap are never supplied."""
    tail = past_tail(local)
    if not tail or not radio_view.series:
        return Prior()
    last = tail[-1]
    now = radio_view.series[-1]
    if (last.actor, last.lane) != (now.actor, now.lane):
        return Prior(tail, "identity")
    score = motion.discrepancy(tail, axis)
    if score is None or score > cuts["local"]:
        return Prior(tail, "unstable")
    left = {s.t: s for s in tail}
    right = {s.t: s for s in radio_view.series}
    against = True
    for t in (last.t - 100, last.t):
        l, r = left.get(t), right.get(t)
        if not l or not r:
            return Prior(tail, "unaligned")
        if abs(l.position - r.position) > 1.8:
            return Prior(tail, "position")
        against &= conflicts(l, r, axis, cuts["gap"])
    return Prior(tail, "aligned", against)


def decide(local, radio, axis, cuts):
    """Freeze every request before running the simulated gate and channel."""
    left = motion.evaluate(local, axis, cuts["local"])
    right = motion.evaluate(radio, axis, cuts["radio"])
    base = cautious(left, right, axis, cuts["gap"])
    predictions = {m: base for m in METHODS}
    if left.series or not right.series:
        return predictions, Prior(reason="current" if left.series else "no_radio")
    prior = inspect(local, right, axis, cuts)
    if (base[0].action != "ALLOW" or right.status != "inconsistent"
            or right.series[-1].rate < motion.MIN_RATE[axis]):
        return predictions, prior
    if (prior.reason in ("aligned", "position", "unaligned")
            and conflicts(prior.series[-1], right.series[-1], axis, cuts["gap"])):
        predictions["last"] = (motion.Decision("QUARANTINE", False, "last_value", "unknown"), False)
    for limit in LIMITS:
        if prior.eligible(limit) and prior.contradicts:
            predictions[str(limit)] = (
                motion.Decision("QUARANTINE", False, "prior_disagreement", "unknown"), False)
    return predictions, prior
