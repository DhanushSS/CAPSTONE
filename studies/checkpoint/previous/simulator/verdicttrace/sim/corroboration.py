"""Count independent origins after authenticating observations in the simulator.

This module has no dependency on the scenario generator, hidden labels or delivery.
The experimental alternative never replaces the original gate.
"""
from collections import defaultdict
from . import fleet, motion


def origin_verdict(admitted, origins):
    """One consistent vote per known source, even if several identities repeat it."""
    if (set(origins) != set(fleet.SLOTS)
            or not all(type(s) is str and s.strip() for s in origins.values())):
        raise ValueError("expected one known source per registered member")
    by_source = defaultdict(set)
    for member, answer in admitted.items():
        if member not in origins or type(answer) is not bool:
            raise ValueError("malformed admitted vote")
        by_source[origins[member]].add(answer)
    counted = {s: next(iter(v)) for s, v in by_source.items() if len(v) == 1}
    conflicts = sorted(s for s, v in by_source.items() if len(v) > 1)
    yes = sum(counted.values())
    no = len(counted) - yes
    if max(yes, no) >= fleet.QUORUM:
        status = "support" if yes > no else "oppose"
    elif len(counted) >= fleet.QUORUM:
        status = "split"
    else:
        status = "insufficient"
    return dict(status=status, yes=yes, no=no, counted=counted, conflicts=conflicts)


def assess(book, epoch, event, axis, envelopes, origins):
    """The only source information used here is a registry fixed before the trial."""
    members = fleet.tally(book, epoch, event, axis, envelopes)
    sources = origin_verdict(members["admitted"], origins)
    return {"members": members, "sources": sources}


def alternative(base, review, status):
    """A hold can be proposed only for an unresolved pass with opposing evidence."""
    if status not in ("support", "oppose", "split", "insufficient"):
        raise ValueError("invalid corroboration status")
    if status == "oppose" and base.action == "ALLOW" and review:
        return motion.Decision("QUARANTINE", base.joined, "observer_opposition", "unknown"), False
    return base, review
