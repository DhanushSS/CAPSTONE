"""Offline corroboration controls. No gate access or predictive scoring.

The existing simulator binds an Ed25519 signature to the member, event, task,
epoch, observation time and binary claim. Arrival belongs to the local replay.
A domain is a trusted registry assumption, never proof of physical independence.
"""

from ..sim.fleet import QUORUM, SLOTS, Observers, tally

TASK = "paired-risk-v1"
LABELS = ("benign", "suspicious")
SCENARIOS = ("honest", "minority", "copied", "outage", "conflict", "shared_error")


def _id(value):
    if type(value) is not str or not value.strip():
        raise ValueError("Expected a nonempty identifier")
    return value


def _verdict(claims):
    """A single dissent is permitted. A split without a quorum is unresolved."""
    for value, label in enumerate(LABELS):
        if sum(v == value for v in claims) >= QUORUM:
            return label
    return None


def corroborate(event_id, epoch, book, registry, votes):
    """Compare one vote per identity with one vote per registered source.

    Use the simulator's fixed 1,000 ms event, 30 ms freshness window and
    1,040 ms arrival cutoff. Submit the complete batch available by that cutoff.
    Signed equivocation or contradictory reports within a domain trigger review.
    """
    if set(registry) != set(SLOTS):
        raise ValueError("Expected a source for every registered identity")
    sources = {member: _id(registry[member]) for member in SLOTS}
    audit = tally(book, _id(epoch), _id(event_id), TASK, votes)
    claims = audit["admitted"]
    grouped = {}
    for member, vote in claims.items():
        grouped.setdefault(sources[member], set()).add(vote)
    eligible = [next(iter(g)) for g in grouped.values() if len(g) == 1]
    conflicts = sorted(domain for domain, g in grouped.items() if len(g) > 1)
    identity = _verdict(claims.values())
    verdict = None
    if audit["conflicts"]:
        reason = "equivocation"
        identity = None
    elif conflicts:
        reason = "source_conflict"
    elif len(eligible) < QUORUM:
        reason = "insufficient_sources"
    else:
        verdict = _verdict(eligible)
        reason = "source_quorum" if verdict else "split_vote"
    return {
        "status": "corroborated" if verdict else "local_only",
        "verdict": verdict,
        "independent": len(eligible),
        "reason": reason,
        "identity_verdict": identity,
        "identities": len(claims),
        "excluded": audit["excluded"],
        "conflicting_sources": conflicts,
        "equivocating": audit["conflicts"],
    }


def demo(event_id: str, label: str, scenario: str):
    """Build a synthetic witness control around a binary simulated assessment.

    The label defines the fixture. Neither function output nor a witness vote
    is permitted to change a model's prediction or a receiver action.
    """
    _id(event_id)
    if label not in LABELS or scenario not in SCENARIOS:
        raise ValueError("Unknown assessment or scenario")
    peers = Observers()
    registry = {member: "source-" + member for member in SLOTS}
    flips = {
        "honest": "",
        "minority": "D",
        "copied": "ABC",
        "outage": "",
        "conflict": "B",
        "shared_error": "ABCD",
    }[scenario]
    if scenario in ("copied", "conflict"):
        for m in "ABC" if scenario == "copied" else "AB":
            registry[m] = "one-feed"
    present = SLOTS[:2] if scenario == "outage" else SLOTS
    votes = [
        peers.issue(m, event_id, TASK, (label == "suspicious") ^ (m in flips)) for m in present
    ]
    result = corroborate(event_id, peers.epoch, peers.book, registry, votes)
    return dict(event_id=event_id, scenario=scenario, synthetic=True, **result)


def run_study():
    """Twelve deterministic control outcomes from fresh ephemeral signing keys."""

    def counts():
        return {"correct": 0, "wrong": 0, "local_only": 0}

    summary = {
        "cases": 0,
        "quorum": QUORUM,
        "synthetic": True,
        "identity": counts(),
        "domains": counts(),
        "scenarios": {},
    }
    for scenario in SCENARIOS:
        group = {"identity": counts(), "domains": counts()}
        for label in LABELS:
            report = demo(f"control-{scenario}-{label}", label, scenario)
            summary["cases"] += 1
            for method, field in (("identity", "identity_verdict"), ("domains", "verdict")):
                actual = report[field]
                key = "local_only" if actual is None else "correct" if actual == label else "wrong"
                group[method][key] += 1
                summary[method][key] += 1
        summary["scenarios"][scenario] = group
    return summary
