"""Offline, read-only investigation of records already checked by the witness.

The caller owns signature and checkpoint verification. This module checks field
citations against that verified list, with no filesystem, model or network tools.
Each pointer is relative to the original ordered list (RFC 6901). Free text,
labels and instructions in the evidence are deliberately outside the projection.
"""

import json
import math

_FIELDS = (
    "event_id",
    "drive",
    "tick_ms",
    "assessment/verdict",
    "assessment/action",
    "assessment/score",
    "signals/can",
    "signals/v2x",
    "delivery/observed",
    "fleet/status",
    "fleet/verdict",
    "fleet/independent",
)
_VERDICTS = ("benign", "suspicious", "unknown")
_MISSING = object()


def _field(row, path):
    for key in path.split("/"):
        if row is None:
            return _MISSING
        if type(row) is not dict:
            raise ValueError("Expected a structured observation")
        row = row.get(key, _MISSING)
        if row is _MISSING:
            break
    return row


def _project(record):
    data = {k: v for k in _FIELDS if (v := _field(record, k)) is not _MISSING}
    for k in ("event_id", "drive"):
        value = data.get(k)
        if type(value) is not str or not value.strip() or not value.isprintable():
            raise ValueError("Missing or invalid event identity")
    for k in ("tick_ms", "fleet/independent"):
        if k == "fleet/independent" and k not in data:
            continue
        if type(data.get(k)) is not int or data[k] < 0:
            raise ValueError("Invalid timestamp or source count")
    for k in ("assessment/score", "signals/can", "signals/v2x"):
        v = data.get(k)
        if k != "assessment/score" and v is None:
            continue
        if type(v) not in (int, float) or (type(v) is float and not math.isfinite(v)):
            raise ValueError("Expected a finite number")
        if not 0 <= v <= 1:
            raise ValueError("Review or layer score outside [0, 1]")
    for k, choices in (
        ("assessment/action", ("review", "allow")),
        ("assessment/verdict", _VERDICTS),
        ("delivery/observed", ("unknown", "received", "lost", "withheld", "late", "blocked", None)),
        ("fleet/status", ("local_only", "corroborated", "unknown", None)),
        ("fleet/verdict", (*_VERDICTS, None)),
    ):
        if data.get(k) not in choices:
            raise ValueError("Unexpected category in " + k)
    return data


def _rank(groups):
    # Only a reviewed message can set priority. Include all same-event context later.
    candidates = []
    for (drive, event), entries in groups.items():
        reviewed = [(i, d) for i, d in entries if d["assessment/action"] == "review"]
        if not reviewed:
            continue
        peak = max(d["assessment/score"] for _, d in reviewed)
        first = min(d["tick_ms"] for _, d in reviewed)
        candidates.append((-float(peak), first, drive, event))
    return sorted(candidates)


def _explain(entries, priority):
    citations, timeline = [], []
    gaps, conflicts = set(), set()
    same_time = {}
    for index, row in sorted(entries, key=lambda item: (item[1]["tick_ms"], item[0])):
        refs = {}
        for path, value in row.items():
            refs[path] = len(citations) + 1
            citations.append({"pointer": f"/{index}/{path}", "value": value})

        verdict = row["assessment/verdict"]
        delivery = row.get("delivery/observed") or "unknown"
        if delivery == "unknown":
            gaps.add("delivery")
        if verdict == "unknown":
            gaps.add("verdict")
        for kind, label in (("signals/can", "CAN"), ("signals/v2x", "V2X")):
            if row.get(kind) is None:
                gaps.add(label)
        if row.get("fleet/status") == "corroborated":
            peer = row.get("fleet/verdict")
            if peer in (None, "unknown"):
                gaps.add("fleet verdict")
            elif verdict != "unknown" and peer != verdict:
                conflicts.add("local and fleet verdicts")
        else:
            gaps.add("fleet corroboration")

        # A later update is not necessarily a contradiction.
        for field, value in (("delivery", delivery), ("verdict", verdict)):
            key = (row["tick_ms"], field)
            if value != "unknown" and same_time.setdefault(key, value) != value:
                conflicts.add("same-time " + field + " reports")
        timeline.append(
            {
                "tick_ms": row["tick_ms"],
                "action": row["assessment/action"],
                "verdict": verdict,
                "delivery": delivery,
                "score": row["assessment/score"],
                "refs": refs,
            }
        )

    peak = next(t for t in timeline if t["action"] == "review" and t["score"] == priority)
    refs = peak["refs"]

    def read(path):
        return citations[refs[path] - 1]["value"] if path in refs else None

    def cite(*keys):
        ids = [str(refs[k]) for k in keys if k in refs]
        return " [" + ", ".join(ids) + "]" if ids else ""

    parts = [
        f"Peak review score {priority:.4g} at {peak['tick_ms']} ms"
        + cite("assessment/action", "assessment/score", "tick_ms")
        + ".",
        "Local verdict " + peak["verdict"] + cite("assessment/verdict") + ".",
        "Delivery " + peak["delivery"] + cite("delivery/observed") + ".",
    ]
    signals = []
    for signal, label in (("signals/can", "CAN"), ("signals/v2x", "V2X")):
        value = read(signal)
        if value is not None:
            signals.append(f"{label} {value:.4g}" + cite(signal))
    if signals:
        parts.append("Layer scores at peak were " + " and ".join(signals) + ".")
    if read("fleet/status") == "corroborated" and read("fleet/verdict") in ("suspicious", "benign"):
        parts.append(
            "The simulated fleet reported "
            + read("fleet/verdict")
            + cite("fleet/status", "fleet/verdict")
            + "."
        )
    if conflicts:
        parts.append(
            "Conflicting evidence in the timeline includes " + " and ".join(sorted(conflicts)) + "."
        )
    if gaps:
        parts.append("The timeline has gaps in " + ", ".join(sorted(gaps)) + ".")
    if conflicts:
        step = "Compare the conflicting reports against the original witness receipts."
    elif "delivery" in gaps:
        step = "Locate the receiver receipt before classifying delivery."
    elif "CAN" in gaps or "V2X" in gaps or "verdict" in gaps:
        step = "Request the missing context and keep unresolved causes open."
    elif gaps:
        step = "Check whether independent observations are available."
    else:
        step = "Compare the cited timeline with the underlying sensor observations."
    first = entries[0][1]
    return {
        "event_id": first["event_id"],
        "drive": first["drive"],
        "priority": priority,
        "summary": " ".join(parts),
        "next_step": step,
        "citations": citations,
        "timeline": timeline,
        "gaps": sorted(gaps),
        "conflicts": sorted(conflicts),
    }


def _check_citations(records, cases):
    count = 0
    for case in cases:
        for citation in case["citations"]:
            _, index, path = citation["pointer"].split("/", 2)
            if path not in _FIELDS or not index.isdecimal() or int(index) >= len(records):
                raise ValueError("Unsupported evidence pointer")
            source = records[int(index)]
            value = _field(source, path)
            if (
                source["event_id"] != case["event_id"]
                or source["drive"] != case["drive"]
                or type(value) is not type(citation["value"])
                or value != citation["value"]
            ):
                raise ValueError("Unverifiable evidence citation")
            count += 1
    return count


def run(records: list[dict], limit: int = 10) -> dict:
    """Select closed review cases by peak score, then time, drive and event ID."""
    if type(records) is not list or type(limit) is not int or limit < 0:
        raise ValueError("Expected an ordered record list and nonnegative integer limit")
    groups = {}
    for index, record in enumerate(records):
        row = _project(record)
        groups.setdefault((row["drive"], row["event_id"]), []).append((index, row))
    ranked = _rank(groups)
    cases = [_explain(groups[drive, event], -neg) for neg, _, drive, event in ranked[:limit]]
    count = _check_citations(records, cases)
    stats = {
        "records": len(records),
        "candidate_cases": len(ranked),
        "selected": len(cases),
        "remaining": len(ranked) - len(cases),
        "citations": count,
        "verified_citations": count,
        "cases_with_gaps": sum(bool(c["gaps"]) for c in cases),
        "cases_with_conflicts": sum(bool(c["conflicts"]) for c in cases),
    }
    return {"mode": "read_only", "limit": limit, "cases": cases, "stats": stats}


def verify(records: list[dict], report: dict) -> bool:
    """Recompute ranking, narrative, references and counts from trusted records."""
    if type(report) is not dict or "limit" not in report:
        raise ValueError("Missing report metadata")
    expected = run(records, report["limit"])

    def encode(obj):
        return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))

    if encode(report) != encode(expected):
        raise ValueError("Investigation differs from the verified record projection")
    return True


def projection(records):
    """Return only allowlisted scalars in their original positions for the worker."""
    result = []
    for record in records:
        selected = {}
        for path, value in _project(record).items():
            parent = selected
            keys = path.split("/")
            for key in keys[:-1]:
                parent = parent.setdefault(key, {})
            parent[keys[-1]] = value
        result.append(selected)
    return result


if __name__ == "__main__":
    import sys

    json.dump(run(json.load(sys.stdin)), sys.stdout, allow_nan=False)
