"""Conditional offline review at 10 Hz. No labels, generator state or position tracks."""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from typing import NamedTuple

# Distances in micrometres. Speeds in micrometres per second.
LOCAL = 120_000
REF = 1_200_000
ACC = 450_001
LANE = 1_500_000
DISTANCE = 200_000
TRAVEL = 120_000
RADIUS = 30
GAP = 50
UNKNOWN = "unknown"
SHARED = "shared"


class Reference(NamedTuple):
    slot: int
    stamp: int
    lateral: int
    speed: int


class Support(NamedTuple):
    start: int
    end: int
    kind: str


class Review(NamedTuple):
    label: str
    reason: str
    evidence: tuple
    wait_ms: int


@dataclass(frozen=True)
class Assumptions:
    # The caller must independently establish each enabled premise.
    local_bounds_and_sources: bool = False
    radio_and_reference_bounds: bool = False
    acquisition_and_pairing: bool = False
    separate_distance_bound: bool = False
    healthy_gap_ticks: int = 0


def received(stream, deadline):
    """One entry per tick, indexed from one. Arrival times are absolute milliseconds."""
    if deadline not in (100, 1100):
        raise ValueError("Unsupported deadline")
    values = [None]
    for tick, (value, arrival) in enumerate(stream, 1):
        if type(arrival) is not int or (value is not None and type(value) is not int):
            raise ValueError("Expected integer time and measurement")
        if 0 <= arrival < 100*tick:
            raise ValueError("Arrival precedes sample")
        values.append(value if 0 <= arrival <= 100*tick+deadline else None)
    return tuple(values)


def reference_bounds(reports, n):
    """Use a local time window so a future report cannot extend the delay indefinitely."""
    low = [0]*(n+1)
    high = [None]*(n+1)
    seen = set()
    same_tick = {}
    for slot, stamp, lateral, speed in reports:
        if any(type(x) is not int for x in (slot, stamp, lateral, speed)):
            raise ValueError("Non-integral reference")
        if slot in seen or not 1 <= slot <= n or not max(0, slot-3) <= stamp <= slot:
            raise ValueError("Duplicate, out-of-range or unpaired reference")
        seen.add(slot)
        if abs(lateral) > LANE:
            continue
        lo, hi = same_tick.get(stamp, (speed, speed))
        same_tick[stamp] = min(lo, speed), max(hi, speed)
        for tick in range(max(1, stamp-3), min(n, stamp+3)+1):
            half = REF + ACC*abs(stamp-tick)
            low[tick] = max(low[tick], speed-half)
            upper = speed+half
            if high[tick] is None or upper < high[tick]:
                high[tick] = upper
    # Two disjoint measurements of the same instant stay contradictory
    # even where their projected bounds overlap. Withhold in that window.
    for stamp, (lo, hi) in same_tick.items():
        if hi-lo > 2*REF:
            for tick in range(max(1, stamp-3), min(n, stamp+3)+1):
                high[tick] = None
    return low, high


def speed_support(local, radio, bounds):
    """A point contradiction needs both primary samples from the same tick."""
    low, high = bounds
    if not len(low) == len(high) == len(local) == len(radio):
        raise ValueError("Streams must share their tick index")
    out = []
    for t in range(1, len(local)):
        a, b, top = local[t], radio[t], high[t]
        if a is None or b is None or top is None or low[t] > top:
            continue
        if type(a) is not int or type(b) is not int:
            raise ValueError("Non-integral primary reading")
        left = max(0, max(a,b)-LOCAL)
        right = min(a,b)+LOCAL
        if left <= right and (right < low[t] or left > top):
            out.append(Support(t, t, "speed"))
    return tuple(out)


def distance_support(local, travel):
    """A mismatch locates at least one wrong source somewhere within ten ticks."""
    out = []
    for end, distance in travel.items():
        if type(end) is not int or not 10 <= end < len(local) or end % 10:
            raise ValueError("Distance must close a full second")
        if distance is None:
            continue
        if type(distance) is not int or distance < -DISTANCE:
            raise ValueError("Invalid distance")
        values = local[end-9:end+1]
        if None in values:
            continue
        if any(type(x) is not int for x in values):
            raise ValueError("Non-integral local reading")
        if min(values) < -LOCAL:
            continue
        # Multiply the displacement comparison by 10, retaining integer arithmetic.
        if abs(sum(values) - 10*distance) > 10*(DISTANCE + TRAVEL + LOCAL):
            out.append(Support(end-9, end, "distance"))
    return tuple(out)


class Index:
    """Look up the most recent left start and earliest right end for each point."""
    def __init__(self, support, late=False):
        self.late = late
        self.direct = {}
        ends = sorted(support, key=lambda q: (q.end, q.start))
        self.ends = [q.end for q in ends]
        self.left = []
        best = None
        for q in ends:
            if q.kind not in ("speed", "distance") or q.start < 1 or q.end < q.start:
                raise ValueError("Invalid evidence")
            if q.start == q.end:
                self.direct[q.end] = q
            if best is None or q.start > best.start:
                best = q
            self.left.append(best)
        starts = sorted(ends, key=lambda q: q.start)
        self.starts = [q.start for q in starts]
        self.right = []
        best = None
        for q in reversed(starts):
            if best is None or q.end < best.end:
                best = q
            self.right.append(best)
        self.right.reverse()

    def check(self, t, gap):
        if type(t) is not int or t < 1 or type(gap) is not int or gap < 0:
            raise ValueError("Nonnegative integer gap and positive tick required")
        if t in self.direct:
            return (self.direct[t],)
        if gap == 0:
            return ()
        i = bisect_right(self.ends, t)-1
        j = bisect_left(self.starts, t)
        if i < 0 or j == len(self.starts):
            return ()
        a, b = self.left[i], self.right[j]
        if max(t-a.start, b.end-t) <= RADIUS and b.end-a.start <= gap:
            return a, b
        return ()

    def review(self, previous, t, gap):
        if previous != UNKNOWN:
            return Review(previous, "earlier", (), 0)
        evidence = self.check(t, gap)
        if not evidence:
            return Review(UNKNOWN, "insufficient", (), 0)
        # Reference acquisition +/-3 ticks, lag up to three slots. Each source
        # must arrive within its specified deadline. Budget beyond the first 100 ms.
        wait = max([0]+[(e.end-t)*100 + ((1000 if self.late else 600)
                                          if e.kind == "speed" else 0) for e in evidence])
        return Review(SHARED, "point" if len(evidence)==1 else "bracket", evidence, wait)


def inspect(previous, tick, local_stream, radio_stream, reports, travel, *,
            contract=Assumptions(), late=False):
    """Public entry point. Reference and distance inputs must be timely log entries.

    local_stream and radio_stream contain (measurement, absolute arrival ms) pairs
    from tick 1. Each reference is a Reference. travel maps closing ticks to the
    one-second distance or None. Unsupported sources are ignored.
    """
    if previous != UNKNOWN:
        return Review(previous, "earlier", (), 0)
    if not contract.local_bounds_and_sources:
        return Review(UNKNOWN, "unsupported", (), 0)
    local = received(local_stream, 100)
    if not 1 <= tick < len(local):
        raise ValueError("Checkpoint outside recording")
    items = ()
    if contract.radio_and_reference_bounds and contract.acquisition_and_pairing:
        radio = received(radio_stream, 1100 if late else 100)
        items = speed_support(local, radio, reference_bounds(reports, len(local)-1))
    if contract.separate_distance_bound:
        items += distance_support(local, travel)
    return Index(items, late).review(previous, tick, contract.healthy_gap_ticks)
