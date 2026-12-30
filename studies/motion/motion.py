"""Observation-only timing evidence. Inputs are integer micrometres and micrometres/s."""
from typing import NamedTuple

SPEED = 120_000
POSITION = 1_500_000
TRAVEL = 120_000
FIXED = 10*(2*POSITION + TRAVEL)
MAX_TICKS = 50
U, S = 'unknown', 'shared'


class Reading(NamedTuple):
    x: int | None
    speed: int | None


class Conflict(NamedTuple):
    width: int
    start: int
    stop: int
    excess: int    # signed direction removed, in tenths of a micrometre


def first_conflict(history, t, direction, limit=MAX_TICKS):
    """Return the smallest outward radius with an inconsistent interval.

    End-of-tick speeds on (start,stop] are summed. Positions at both ends
    bound the displacement. The first available observation is at index 0.
    No access outside the clipped radius is necessary.
    """
    if direction not in (-1,1) or not 0 <= t < len(history) or not 1 <= limit <= MAX_TICKS:
        raise ValueError('Invalid decision time, direction or horizon')
    cap = min(limit, t if direction == -1 else len(history)-1-t)
    lo = hi = None
    total = 0
    for d in range(cap+1):
        k = t+direction*d
        if d:
            v = history[k if direction == 1 else k+1].speed
            if v is None:
                lo = hi = None
                total = 0
            else:
                total += direction*v
        x = history[k].x
        if x is None:
            continue
        r = 10*x-total
        # Compare every older endpoint in this complete speed run via two extrema.
        small, large = r-SPEED*d, r+SPEED*d
        if lo is not None:
            upward = small-lo[0]
            downward = hi[0]-large
            delta = max(upward, downward)-FIXED
            if delta > 0:
                j = lo[1] if upward >= downward else hi[1]
                return Conflict(d, min(k,j), max(k,j), delta)
        if lo is None or small < lo[0]:
            lo = (small, k)
        if hi is None or large > hi[0]:
            hi = (large, k)
    return None


def minimum_gap(left, right):
    """A non-shared run at t could contain at most L+R-2 intervening ticks."""
    if left is None or right is None:
        return None
    return left.width + right.width - 1


def adjudicate(journal, original, guarded, history, t, *, reliable_motion=False,
               minimum_healthy_ticks=None, limit=MAX_TICKS):
    """Conservative interface. Caller must first validate the upstream decisions.

    Time index t refers to a zero-based array of observations. Returns label and
    extra evidence delay in ticks relative to the original receive allowance.
    No recovered value is issued without an independently justified gap.
    """
    if journal != U:
        return journal, 0
    if guarded != U or original != S or not reliable_motion or minimum_healthy_ticks is None:
        return guarded, 0
    left = first_conflict(history,t,-1,limit)
    if left is None:
        return guarded, 0
    right = first_conflict(history,t,1,limit)
    need = minimum_gap(left,right)
    if need is None or minimum_healthy_ticks < need:
        return guarded, 0
    return S, right.width
