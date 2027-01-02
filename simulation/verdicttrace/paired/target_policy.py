"""Blind detection rules for the paired study. No IDs, drive history or answer key."""

from dataclasses import dataclass
from math import fsum, isfinite, sqrt

from . import decide, dependence


@dataclass(frozen=True)
class Layer:
    # Absolute acceleration mismatch against speed and against the sender.
    motion: float
    sender: float | None
    copy_warning: bool


@dataclass(frozen=True)
class Gap:
    count: int
    value: float

    @property
    def significant(self):
        return self.value > max(0.13, 0.38 / sqrt(self.count))


def measurements(row, evidence):
    """Two time scales reduce sensitivity to speed error at a single endpoint."""
    result = {}
    for side in decide.LAYERS:
        if row[side] is None:
            result[side] = None
            continue
        recent = row[side].values[0]
        longer = evidence[side]["residual"]
        motion = recent if longer is None else 0.3 * recent + 0.7 * longer
        result[side] = Layer(motion, evidence[side]["tap"], evidence[side]["warning"] is True)
    return result


def gap(event, side, readings):
    """Use only aligned samples known by the deadline, with adequate recent support."""
    recent = [
        (t, x - y)
        for t, x, y in dependence.aligned(event, side, readings)
        if t > event.tick_ms - 3120
    ]
    if (
        len(recent) < 6
        or recent[-1][0] - recent[0][0] < 1500
        or event.tick_ms - recent[-1][0] > 650
        or any(not isfinite(d) for _, d in recent)
    ):
        return None
    return Gap(len(recent), abs(fsum(d for _, d in recent)) / len(recent))


def comparisons(event, layers, samples):
    return {
        s: gap(event, s, samples.get(s, ())) if layers[s] is not None else None
        for s in decide.LAYERS
    }


def _flag(side, x, capture):
    if capture is not None:
        # Agreement can still hide a common error. Keep a severe motion check.
        return capture.significant or x.motion > (1.0 if side == "can" else 0.38)
    if side == "can":
        # Sensor faults and transport changes overlap. Require stronger motion
        # evidence when the sender is present but adds no corroborating gap.
        cutoff = 0.55 if x.sender is None else (0.77 if x.copy_warning else 0.68)
        return x.motion > cutoff or (x.sender is not None and x.sender > 0.15 and x.motion > 0.12)
    return x.motion > 0.27 or (x.sender is not None and x.sender > 0.30 and x.motion > 0.14)


def classify(layers, prior, captures=None, *, local=False):
    """Only the optional advisory arm can flag one eligible layer in isolation.

    No new clearances. Ambiguous former alerts always become reviews. This
    experiment has no authority to block a message or control a vehicle.
    """
    missing = any(layers[s] is None for s in decide.LAYERS)
    if missing and not local:
        return "unknown"
    for side in decide.LAYERS:
        x = layers[side]
        if x is not None and _flag(side, x, (captures or {}).get(side)):
            return "suspicious"
    if missing or prior != "benign":
        return "unknown"
    return "benign"
