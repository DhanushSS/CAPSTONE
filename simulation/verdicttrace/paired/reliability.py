"""Review-only cross-checks and bounded analyst cases for the paired detector."""

from dataclasses import dataclass
from math import isfinite
from statistics import median

from . import decide, dependence
from . import target_policy as prior


@dataclass(frozen=True)
class Record:
    raw: prior.Gap | None
    cleaned: prior.Gap | None
    isolated: bool


def record(event, side, samples):
    """Exclude at most one isolated extreme from the comparison, retaining the original."""
    samples = tuple(samples)
    raw = prior.gap(event, side, samples)
    if raw is None:
        return Record(None, None, False)
    points = [
        (t, x - y)
        for t, x, y in dependence.aligned(event, side, samples)
        if t > event.tick_ms - 3120
    ]
    center = median(value for _, value in points)
    errors = sorted((abs(v - center), t) for t, v in points)
    size, tx = errors[-1]
    if not isfinite(size) or size < 0.80 or errors[-2][0] > 0.55:
        return Record(raw, raw, False)
    # Recheck all support, freshness and eligibility criteria after removal.
    clean = prior.gap(event, side, (v for v in samples if v.tx_ms != tx))
    return Record(raw, clean, True)


def inspect(event, layers, samples):
    return {
        side: record(event, side, samples.get(side, ()))
        if layers[side] is not None
        else Record(None, None, False)
        for side in decide.LAYERS
    }


def contradiction(side, layer):
    """The sender gap and the receiver's kinematic error must both be substantial."""
    if layer is None or layer.sender is None:
        return False
    motion_floor, tap_floor = (0.15, 0.18) if side == "can" else (0.16, 0.32)
    return layer.motion > motion_floor and layer.sender > max(tap_floor, 0.35 * layer.motion)


def strong_motion(side, layer):
    if layer is None:
        return False
    if side == "v2x":
        return layer.motion > 0.33
    return layer.motion > (0.82 if layer.copy_warning else 0.88)


@dataclass(frozen=True)
class Review:
    verdict: str
    reason: str
    bundle: str | None = None


def compare(layers, earlier_verdict, records):
    """All variants see the same measurements. No timing labels enter the rule."""
    raw = {s: records[s].raw for s in decide.LAYERS}
    cleaned = {s: records[s].cleaned for s in decide.LAYERS}
    original = prior.classify(layers, earlier_verdict, raw)
    missing = [s for s in decide.LAYERS if layers[s] is None]
    isolated = any(records[s].isolated for s in decide.LAYERS)
    disagreement = any(contradiction(s, layers[s]) for s in decide.LAYERS)
    severe = any(strong_motion(s, layers[s]) for s in decide.LAYERS)
    if missing:
        local = prior.classify(layers, earlier_verdict, raw, local=True)
        # Positive local evidence gets an individual review even if a paired
        # verdict is unavailable. Group only repeated requests for the same feed.
        urgent = isolated or disagreement or severe or local == "suspicious"
        key = None if urgent else "missing_" + "_".join(missing)
        review = Review("unknown", "partial_signal" if urgent else "missing_input", key)
        return dict.fromkeys(("prior", "checked", "resilient"), review)

    def base(v):
        if v == "suspicious":
            return Review(v, "paired_alert")
        if isolated:
            return Review("unknown", "isolated_sample")
        if v == "benign":
            return Review(v, "prior_clear")
        return Review("unknown", "paired_uncertainty", "paired_uncertainty")

    original_review = base(original)
    # Keep the exact previous verdict even if we noticed a previously unnoticed
    # outlier. Only the new variants can raise it for additional review.
    if original == "benign":
        original_review = Review("benign", "prior_clear")
    revised = prior.classify(layers, earlier_verdict, cleaned)
    if revised == "benign" and original != "benign":
        revised = "unknown"
    checked = base(revised)
    if checked.verdict != "suspicious" and disagreement:
        checked = Review("suspicious", "sender_and_motion")
    resilient = checked
    if checked.verdict != "suspicious" and severe:
        resilient = Review("suspicious", "strong_motion")
    return {"prior": original_review, "checked": checked, "resilient": resilient}


@dataclass(frozen=True)
class Ticket:
    first_id: str
    opened_ms: int
    events: tuple[str, ...]


class Inbox:
    """Open immediately. Bundle only unresolved requests for the same actor and issue."""

    def __init__(self, lifetime_ms=30_000):
        if type(lifetime_ms) is not int or not 0 <= lifetime_ms <= 30_000:
            raise ValueError("invalid case lifetime")
        self.lifetime_ms = lifetime_ms
        self.open_cases = {}
        self.last = -1

    def close(self, actor, issue, first_id):
        key = actor, issue
        ticket = self.open_cases.get(key)
        if ticket is not None and ticket.first_id == first_id:
            del self.open_cases[key]

    def route(self, actor, time_ms, event_id, review):
        if not actor or not event_id or type(time_ms) is not int or time_ms < max(0, self.last):
            raise ValueError("missing identity or out-of-order observation")
        if review.verdict not in {"benign", "unknown", "suspicious"}:
            raise ValueError("invalid verdict")
        self.last = time_ms
        self.open_cases = {
            key: ticket
            for key, ticket in self.open_cases.items()
            if time_ms - ticket.opened_ms <= self.lifetime_ms
        }
        if review.verdict == "benign":
            return None
        single = Ticket(event_id, time_ms, (event_id,))
        if review.verdict != "unknown" or not review.bundle:
            return single
        key = actor, review.bundle
        current = self.open_cases.get(key)
        if current is None:
            self.open_cases[key] = single
            return single
        if event_id in current.events:
            raise ValueError("duplicate case entry")
        joined = Ticket(current.first_id, current.opened_ms, (*current.events, event_id))
        if len(joined.events) == 3:
            del self.open_cases[key]
        else:
            self.open_cases[key] = joined
        return joined
