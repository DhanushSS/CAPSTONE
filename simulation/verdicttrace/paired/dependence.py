"""Compare time-aligned observations only. No simulator, source IDs, labels or file access."""

from dataclasses import dataclass
from statistics import StatisticsError, correlation

from . import decide, residual


@dataclass(frozen=True)
class Sample:
    actor: str
    lane: int
    tx_ms: int
    seen_ms: int
    value: float


def aligned(event, side, readings):
    visible = residual.visible(event, side)
    selected = {}
    for r in readings:
        if (
            r.actor != event.actor
            or r.lane != event.lane
            or r.tx_ms not in visible
            or not r.tx_ms <= r.seen_ms <= event.tick_ms
        ):
            continue
        if r.tx_ms in selected and selected[r.tx_ms] != r:
            return []
        selected[r.tx_ms] = r
    return [(t, visible[t].accel_cmps2 / 100, selected[t].value) for t in sorted(selected)]


def screen(pairs):
    """Correlated high-frequency fluctuations can suggest shared measurement noise."""
    x, y = [], []
    for a, b, c in zip(pairs, pairs[1:], pairs[2:]):
        step = b[0] - a[0]
        if step != c[0] - b[0] or not 0 < step <= 400:
            continue
        for i, seq in ((1, x), (2, y)):
            seq.append(max(-1.0, min(1.0, c[i] - 2 * b[i] + a[i])))
    rho = None
    if len(x) >= 8:
        try:
            rho = round(correlation(x, y), 6)
        except StatisticsError:
            pass
    return {"triples": len(x), "rho": rho, "warning": None if rho is None else rho >= 0.60}


def inspect(event, row, readings):
    # Only one upstream value can cross this interface. The legacy extractor's
    # two slots receive the same value, so it cannot peek at an alternative.
    refs = {
        s: [
            residual.Reading(a.actor, a.lane, a.tx_ms, a.seen_ms, a.value, a.value)
            for a in readings.get(s, ())
        ]
        for s in decide.LAYERS
    }
    evidence = residual.features(event, row, refs)
    for s in decide.LAYERS:
        evidence[s].pop("common")
        pairs = aligned(event, s, readings.get(s, ())) if row[s] is not None else []
        evidence[s].update(screen(pairs))
    return evidence


def decision(record, evidence, limits):
    """Only add a risk alert. Diagnostic leads always require human interpretation."""
    base = residual.assess(limits, evidence, record, "tap")
    scores = record["signals"]
    missing = any(scores[s] is None for s in decide.LAYERS)
    warned = [s for s in decide.LAYERS if evidence[s]["warning"] is True]
    fallback = [] if missing else [s for s in warned if scores[s] > 0.5]
    final = "suspicious" if fallback else base
    can = evidence["can"]
    diagnostic = (
        not missing
        and final == "unknown"
        and can["warning"] is False
        and scores["can"] > 0.5
        and scores["v2x"] <= 0.5
        and can["residual"] is not None
        and can["residual"] >= 0.25
        and can["tap"] is not None
        and can["tap"] <= 0.15
    )
    if missing:
        reason = "incomplete_pair"
    elif fallback and base != "suspicious":
        reason = "possible_copy"
    elif base == "suspicious":
        reason = "measurement_gap"
    elif diagnostic:
        reason = "sensor_check"
    elif base == "benign":
        reason = "below_cutoff"
    else:
        reason = "unresolved"
    return {
        "verdict": final,
        "baseline": base,
        "reason": reason,
        "warned": warned,
        "fallback": fallback,
        "sensor_lead": diagnostic,
    }
