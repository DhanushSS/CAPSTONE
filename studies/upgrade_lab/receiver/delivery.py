"""Offline receiver replay. A review is both delivered and queued for inspection.

    stats = run_receiver(["allow", "review", "quarantine"])
    with open("counts.jsonl", "x") as out:
        checkpoint = export_evidence([stats], out)
    # Retain the checkpoint independently of the evidence file.
    with open("counts.jsonl") as source:
        status = verify_evidence(source, checkpoint)

Only aggregate counts enter the evidence stream. A matching hash chain provides
integrity relative to a trusted checkpoint. It cannot authenticate a writer or
establish why evidence is missing. This module has no vehicle or network I/O.
"""
from array import array
from hashlib import sha256
import json
from typing import NamedTuple

_KEYS = ("input", "allowed", "review", "quarantined", "delivered",
         "unexpected_delivery", "unexpected_loss")
_CODES = {"allow": 1, "review": 2, "quarantine": 3}
_GENESIS = sha256(b"VerdictTrace offline receiver aggregates v1").hexdigest()


def _encode(decisions):
    """Store one byte per input even when the source is a one-shot iterator."""
    try:
        return bytearray(_CODES[action] for action in decisions)
    except (KeyError, TypeError) as exc:
        raise ValueError("Expected allow, review or quarantine") from exc


class _Receiver:
    def __init__(self):
        self.receipts = array("Q")
        self.reviews = array("Q")

    def receive(self, trace_id, review):
        self.receipts.append(trace_id)
        if review:
            self.reviews.append(trace_id)


def _audit(policy, receipts):
    allowed, review, quarantined = (policy.count(i) for i in (1, 2, 3))
    seen = bytearray(len(policy))
    total = correct = invalid = duplicates = blocked = disorder = previous = 0
    for receipt in receipts:
        total += 1
        if type(receipt) is not int or not 1 <= receipt <= len(policy):
            invalid += 1
        elif seen[receipt - 1]:
            duplicates += 1
        else:
            seen[receipt - 1] = 1
            if policy[receipt - 1] == 3:
                blocked += 1
            else:
                correct += 1
                disorder += int(receipt < previous)
                previous = receipt
    return dict(input=len(policy), allowed=allowed, review=review,
                quarantined=quarantined, delivered=total,
                unexpected_delivery=total - correct,
                unexpected_loss=allowed + review - correct,
                duplicates=duplicates, invalid_ids=invalid,
                blocked_delivery=blocked, out_of_order=disorder)


def audit_receipts(decisions, receipts):
    """Compare 1-based receipt IDs to input order. Count each extra receipt once.

    out_of_order counts descents among first occurrences of eligible IDs.
    A reordered but complete stream has no losses or extra deliveries.
    """
    return _audit(_encode(decisions), receipts)


def run_receiver(decisions):
    """Replay a gate and audit the receiver's actual receipts and review queue."""
    policy = _encode(decisions)
    receiver = _Receiver()
    for trace_id, code in enumerate(policy, 1):
        if code != 3:
            receiver.receive(trace_id, review=(code == 2))
    counts = _audit(policy, receiver.receipts)
    expected = (i for i, code in enumerate(policy, 1) if code == 2)
    if len(receiver.reviews) != counts["review"] or any(
            a != b for a, b in zip(receiver.reviews, expected, strict=True)):
        raise RuntimeError("Review queue differs from policy")
    if counts["out_of_order"]:
        raise RuntimeError("Receiver delivery order differs from policy")
    return {key: counts[key] for key in _KEYS}


class Checkpoint(NamedTuple):
    count: int
    head: str


def _entry(index, counts, previous):
    if (type(counts) is not dict or counts.keys() != set(_KEYS)
            or any(type(v) is not int or v < 0 for v in counts.values())):
        raise ValueError("Expected exactly the seven nonnegative receiver counts")
    payload = json.dumps([index, counts, previous], sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode("ascii")).hexdigest()


def export_evidence(reports, stream):
    """Write JSON lines to a fresh text stream and return a detached checkpoint."""
    count, head = 0, _GENESIS
    for count, counts in enumerate(reports, 1):
        head = _entry(count, counts, head)
        stream.write(json.dumps([count, counts, head], sort_keys=True) + "\n")
    return Checkpoint(count, head)


def verify_evidence(stream, checkpoint):
    """Return verified, missing, unverified or conflict. None denotes unavailable input."""
    if checkpoint is None:
        return "unverified"
    if stream is None:
        return "missing"
    count, head = 0, _GENESIS
    try:
        for line in stream:
            index, counts, recorded = json.loads(line)
            if type(index) is not int or index <= count or index > checkpoint.count:
                return "conflict"
            if index > count + 1:
                return "missing"
            head = _entry(index, counts, head)
            if head != recorded:
                return "conflict"
            count = index
    except (TypeError, ValueError):
        return "conflict"
    except OSError:
        return "missing"
    if count < checkpoint.count:
        return "missing"
    return "verified" if head == checkpoint.head else "conflict"
