"""Bounded rules for one simulated braking window. No label or post-deadline API."""
from dataclasses import dataclass
from typing import Optional

EVENT_MS = 1000
CUTOFF_MS = 1040
USE_BY_MS = 1100
METHODS = ("v2x_only", "time_only", "event_match")
# All cutoffs are lab choices. They have no road-safety interpretation.
MAX_SKEW = 30
MAX_OFFSET_CM = 180
MAX_DELTA = 180
MAX_ACCEL = 1300


@dataclass(frozen=True)
class Signal:
    status: str
    accel: Optional[int]
    period_ms: Optional[int]
    inputs: tuple


def window(rows):
    """Select the latest timed history, without trusting row order or late duplicates."""
    ready = sorted((r for r in rows if r.seen_ms <= CUTOFF_MS and r.tx_ms <= EVENT_MS),
                   key=lambda r: (r.tx_ms, r.seen_ms))
    if not ready or EVENT_MS - ready[-1].tx_ms > MAX_SKEW:
        return ()
    current = ready[-1]
    if any(r.tx_ms == current.tx_ms and r != current for r in ready[:-1]):
        return ()
    series = [r for r in ready if (r.actor, r.lane) == (current.actor, current.lane)
              and EVENT_MS-r.tx_ms <= 300]
    if len({r.tx_ms for r in series}) != len(series):
        return ()
    return tuple(series[-3:])


def assess(series):
    """Independent speed/acceleration residual for each stream."""
    if not series:
        return Signal("missing", None, None, ())
    last = series[-1]
    acc = last.accel_cmps2
    ids = tuple(x.tx_ms for x in series)
    if abs(acc) > MAX_ACCEL:
        return Signal("outside_envelope", acc, None, ids)
    if len(series) < 2:
        return Signal("short_history", acc, None, ids)
    prev = series[-2]
    period = last.tx_ms - prev.tx_ms
    if period > 150:
        return Signal("short_history", acc, period, ids)
    observed = (last.speed_cms - prev.speed_cms) * 1000 / period
    status = "conflict" if abs(observed-acc) > MAX_DELTA else "consistent"
    return Signal(status, acc, period, ids)


@dataclass(frozen=True)
class Decision:
    method: str
    can: Signal
    v2x: Signal
    joined: bool
    pattern: str
    hypothesis: str
    action: str
    reason: str
    decision_ms: int = CUTOFF_MS


def decide(can_rows, v2x_rows, method="event_match"):
    if method not in METHODS:
        raise ValueError("unknown policy")
    left = window(can_rows) if method != "v2x_only" else ()
    right = window(v2x_rows)
    c, v = assess(left), assess(right)
    joined = False
    if left and right:
        a, b = left[-1], right[-1]
        timely = abs(a.tx_ms - b.tx_ms) <= MAX_SKEW
        related = a.actor == b.actor and a.lane == b.lane and abs(a.x_cm-b.x_cm) <= MAX_OFFSET_CM
        joined = timely and (method == "time_only" or related)

    def answer(pattern, cause, action, reason):
        return Decision(method, c, v, joined, pattern, cause, action, reason)

    if v.status == "missing":
        return answer("no_input", "unknown", "NO_INPUT", "No fresh V2X observation by cutoff.")
    if v.status == "outside_envelope":
        return answer("outside_envelope", "external_anomaly", "REJECT",
                      "The reported acceleration exceeds the lab envelope. Intent is unproven.")
    if v.status == "short_history":
        return answer("short_history", "unknown", "ALLOW",
                      "Insufficient history for a cause. Preserve the simulated warning.")
    if v.status == "conflict":
        return answer("external_conflict", "unknown", "QUARANTINE",
                      "Speed history contradicts reported braking. Fault and manipulation look alike.")
    if not joined:
        return answer("unpaired", "unknown", "ALLOW",
                      "V2X is plausible. No eligible second observation was used.")
    if c.status == "consistent" and abs(c.accel-v.accel) > MAX_DELTA:
        return answer("disagreement", "unknown", "QUARANTINE",
                      "The joined tracks disagree about braking. Hold for review in this replay.")
    if c.status in ("conflict", "outside_envelope"):
        return answer("local_conflict", "local_anomaly", "ALLOW",
                      "The local track conflicts with its own speed history. Preserve the warning.")
    if c.status != "consistent" or abs(c.accel-v.accel) > MAX_DELTA:
        return answer("disagreement", "unknown", "ALLOW",
                      "The observations cannot establish a common cause.")
    if c.period_ms == 50:
        return answer("cadence_change", "timing_change", "ALLOW",
                      "The local report period changed to 50 ms. Motion remains consistent.")
    return answer("consistent", "plausible_motion", "ALLOW",
                  "Both tracks support braking. Agreement cannot exclude a shared error.")
