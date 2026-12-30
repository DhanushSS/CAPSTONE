"""Observable tracks and deterministic, lab-only decisions.

This module never imports the scene generator, outcomes, witness votes or answer keys.
All values are expressed in SI units except heading (degrees) and times (ms).
"""
from dataclasses import dataclass
from math import isfinite
from ..policy import EVENT_MS, CUTOFF_MS

AXES = ("brake", "turn")
METHODS = ("radio", "clock", "track")
SIGN = {"brake": -1., "turn": 1.}
MIN_RATE = {"brake": 2.25, "turn": 3.0}


@dataclass(frozen=True)
class Sample:
    t: int
    seen: int
    actor: int
    lane: int
    position: float
    state: float
    rate: float

    def __post_init__(self):
        if not (all(type(x) is int for x in (self.t, self.seen, self.actor, self.lane))
                and 0 <= self.t <= self.seen <= 10000 and self.actor >= 0 and self.lane > 0
                and all(type(x) in (int,float) and isfinite(x) and abs(x) < 1e6
                        for x in (self.position, self.state, self.rate))):
            raise ValueError("invalid observation")


@dataclass(frozen=True)
class View:
    series: tuple
    residual: float | None
    status: str


@dataclass(frozen=True)
class Decision:
    action: str
    joined: bool
    reason: str
    layer: str
    decision_ms: int = CUTOFF_MS


def visible(rows):
    """Take only a continuous trailing segment for one actor, up to the deadline."""
    by_t = {}
    for row in rows:
        if row.t <= EVENT_MS and row.seen <= CUTOFF_MS:
            if row.t in by_t and row != by_t[row.t]:
                return ()
            by_t[row.t] = row
    if not by_t or max(by_t) != EVENT_MS:
        return ()
    ordered = [by_t[t] for t in sorted(by_t, reverse=True)]
    tail = [ordered[0]]
    for row in ordered[1:]:
        prev = tail[-1]
        if (row.actor, row.lane) != (prev.actor, prev.lane) or prev.t-row.t > 150:
            break
        tail.append(row)
    return tuple(reversed(tail))


def discrepancy(series, axis):
    """Compare actual state change with the integral of the reported rates.

    A rate describes the mean over the interval ending at that sample.
    The short and long windows probe brief errors and progressive bias.
    """
    direction = SIGN[axis]
    if not series or series[-1].t-series[0].t < 200:
        return None
    vals = []
    for span in (200, 600, 1000):
        chosen = [x for x in series if x.t >= series[-1].t-span]
        if chosen[-1].t-chosen[0].t != span:
            continue
        area = sum(b.rate*(b.t-a.t)/1000 for a, b in zip(chosen,chosen[1:]))
        motion = direction * (chosen[-1].state-chosen[0].state)
        vals.append(abs(area-motion)*1000/span)
    return round(max(vals),6) if vals else None


def evaluate(rows, axis, cutoff):
    if axis not in AXES or not isfinite(cutoff) or cutoff <= 0:
        raise ValueError("invalid model parameters")
    series = visible(rows)
    score = discrepancy(series,axis)
    status = ("missing" if not series else "short" if score is None else
              "inconsistent" if score > cutoff else "consistent")
    return View(series,score,status)


def decide(local, radio, method, disagreement):
    """Compare policies. No other input (including fleet reports) is accepted."""
    if method not in METHODS or not isfinite(disagreement) or disagreement <= 0:
        raise ValueError("invalid policy")
    joined = False
    if radio.series and local.series and method != "radio":
        l, r = local.series[-1], radio.series[-1]
        joined = l.t == r.t and (method == "clock" or
                 ((l.actor,l.lane)==(r.actor,r.lane) and abs(l.position-r.position) <= 1.8))

    def result(action,reason,layer="unknown"):
        return Decision(action,joined,reason,layer)
    if radio.status == "missing":
        return result("NO_INPUT","no_report")
    if radio.status == "short":
        return result("ALLOW","short_history")
    if radio.status == "inconsistent":
        layer = "unknown" if joined and local.status == "inconsistent" else "radio"
        return result("QUARANTINE","radio_mismatch",layer)
    if method == "radio":
        return result("ALLOW","radio_plausible")
    if not joined:
        return result("ALLOW","no_match")
    if local.status == "inconsistent":
        return result("ALLOW","local_mismatch","local")
    if local.status != "consistent":
        return result("ALLOW","short_history")
    if abs(local.series[-1].rate-radio.series[-1].rate) > disagreement:
        return result("QUARANTINE","disagree")
    return result("ALLOW","consistent")
