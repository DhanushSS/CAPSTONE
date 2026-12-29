"""Separate simulated actuator, channel and endpoint evidence.

The reconciler has no access to the policy's requested action or the truth.
Events represent a lab only. These functions never send vehicle traffic.
"""
from .policy import USE_BY_MS, CUTOFF_MS
from .io import number

MODES = {"normal", "loss", "late", "unobserved", "bypass"}


def transport(decision, config):
    mode = config["mode"]
    delay = number(config["delay_ms"], 1, 500)
    if mode not in MODES:
        raise ValueError("unknown channel condition")
    if decision.action == "NO_INPUT" or mode == "unobserved":
        return {"observer": "unavailable", "events": []}
    # 'bypass' is a controlled failure of the simulated actuator. A rejected
    # message that still reaches the receiver must never earn blocking credit.
    stop = decision.action in ("REJECT", "QUARANTINE") and mode != "bypass"
    if stop:
        return {"observer": "complete", "events": [["gate_stop", decision.decision_ms+1]]}
    events = [["forward", decision.decision_ms+1]]
    if mode == "loss":
        events.append(["channel_loss", decision.decision_ms+delay])
    else:
        ts = USE_BY_MS+delay if mode == "late" else decision.decision_ms+delay
        events.append(["receive", ts])
    return {"observer": "complete", "events": events}


def reconcile(record):
    """Partial, inconsistent and contradictory traces are intentionally unresolved."""
    if record.get("observer") != "complete":
        return "unknown"
    events = record.get("events")
    if (not isinstance(events, list) or not events or
            not all(isinstance(x, list) and len(x) == 2 and type(x[1]) is int for x in events)):
        return "unknown"
    kinds = [x[0] for x in events]
    times = [x[1] for x in events]
    if times != sorted(times) or times[0] < CUTOFF_MS:
        return "unknown"
    if kinds == ["gate_stop"] and times[0] <= USE_BY_MS:
        return "blocked"
    if kinds == ["forward", "channel_loss"]:
        return "lost"
    if kinds == ["forward", "receive"]:
        return "received" if times[-1] <= USE_BY_MS else "late"
    return "unknown"
