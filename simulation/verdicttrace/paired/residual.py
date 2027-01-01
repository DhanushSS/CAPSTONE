"""Two independent layer tests with optional, explicitly simulated upstream readings."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from statistics import mean

from ..sim.scenes import rng
from . import decide


@dataclass(frozen=True)
class Reading:
    actor: str
    lane: int
    tx_ms: int
    seen_ms: int
    upstream: float
    common: float


class Recorder:
    """Simulation only. Real exports have no access to the generator's physical state."""

    def __init__(self):
        self.samples = defaultdict(lambda: defaultdict(list))
        self.sources = {}

    def __call__(self, event_id, layer, received, upstream, gain):
        group = event_id, layer
        if group not in self.sources:
            source = rng("readout-v1", *group)
            self.sources[group] = (source, source.random() < 0.15)
        source, unavailable = self.sources[group]
        if unavailable or source.random() < 0.08:
            return
        extra = source.gauss(0, 0.11 * gain)
        self.samples[event_id][layer].append(
            Reading(
                received.actor,
                received.lane,
                received.tx_ms,
                received.tx_ms + source.randint(8, 240),
                round(upstream + extra, 2),
                round(received.accel_cmps2 / 100 + extra, 2),
            )
        )


def visible(event, layer):
    by_time = {}
    for obs in getattr(event, layer):
        if (
            obs.actor == event.actor
            and obs.lane == event.lane
            and event.tick_ms - 6120 < obs.tx_ms <= obs.seen_ms <= event.tick_ms
        ):
            if obs.tx_ms in by_time and by_time[obs.tx_ms] != obs:
                return {}
            by_time[obs.tx_ms] = obs
    return by_time


def sustained(seq):
    """Average signed changes before taking magnitude. Units are metres per second²."""
    if len(seq) < 8:
        return None
    offsets = []
    for a in seq[:3]:
        for b in seq[-3:]:
            span = (b.tx_ms - a.tx_ms) / 1000
            if span < 1.5:
                continue
            changes = [(x, y) for x, y in pairwise(seq) if a.tx_ms <= x.tx_ms < y.tx_ms <= b.tx_ms]
            if any(y.tx_ms - x.tx_ms > 650 for x, y in changes):
                continue
            area = sum((y.tx_ms - x.tx_ms) * y.accel_cmps2 / 100000 for x, y in changes)
            offsets.append((area - (b.speed_cms - a.speed_cms) / 100) / span)
    return round(abs(mean(offsets)), 7) if len(offsets) >= 3 else None


def features(event, row, readings):
    result = {}
    for side in decide.LAYERS:
        seq = visible(event, side) if row[side] is not None else {}
        recent = [seq[t] for t in sorted(seq) if t > event.tick_ms - 3120]
        ref = {}
        for r in readings.get(side, ()):
            if (
                r.actor == event.actor
                and r.lane == event.lane
                and r.tx_ms in seq
                and r.tx_ms <= r.seen_ms <= event.tick_ms
            ):
                if r.tx_ms in ref and ref[r.tx_ms] != r:
                    ref.clear()
                    break
                ref[r.tx_ms] = r
        pairs = [o for o in recent if o.tx_ms in ref]
        item = {"residual": sustained(recent), "tap": None, "common": None}
        if len(pairs) >= 6 and pairs[-1].tx_ms - pairs[0].tx_ms >= 1500:
            for key, field in [("tap", "upstream"), ("common", "common")]:
                item[key] = round(
                    abs(mean(o.accel_cmps2 / 100 - getattr(ref[o.tx_ms], field) for o in pairs)), 7
                )
        result[side] = item
    return result


def calibrate(examples):
    """Only benign calibration windows with both layers eligible enter this function."""
    limits = {}
    for side in decide.LAYERS:
        limits[side] = {}
        for key, floor in [("residual", 0.65 if side == "can" else 0.27), ("tap", 0.25)]:
            values = [x[side][key] for x in examples if x[side][key] is not None]
            if len(values) < 12:
                raise ValueError("not enough complete calibration examples")
            limits[side][key] = {
                "n": len(values),
                "threshold": max(floor, decide._quantile(values, 0.975)),
            }
    return limits


def assess(limits, values, record, arm):
    if arm not in ("residual", "tap", "common"):
        raise ValueError("unknown readout arm")
    if None in record["signals"].values():
        return "unknown"
    incomplete = False
    for side in decide.LAYERS:
        source = arm if values[side][arm] is not None else "residual"
        v = values[side][source]
        key = "residual" if source == "residual" else "tap"
        if v is None:
            incomplete = True
        elif v > limits[side][key]["threshold"]:
            return "suspicious"
    # No extra automatic clearances. Suspicious scores left below threshold go to review.
    if not incomplete and record["assessment"]["verdict"] == "benign":
        return "benign"
    return "unknown"
