"""Read-only timing audit for exported, isolated laboratory observations."""

import argparse
import csv
import hashlib
import sys
from bisect import bisect_left, bisect_right
from collections import Counter
from fractions import Fraction
from itertools import pairwise
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import io

STREAMS = ("can", "v2x")
FILES = ("capture.json", "anchors.jsonl", "can.csv", "v2x.jsonl")
LIMITS = {
    "max_clock_drift_ppm": 2000,
    "min_anchor_span_ms": 6000,
    "max_anchor_gap_ms": 5000,
    "max_combined_guard_ms": 12,
    "max_pair_distance_ms": 40,
    "min_can_samples": 40,
    "min_v2x_samples": 20,
    "min_span_ms": 4500,
    "max_gap_ms": 500,
    "min_v2x_coverage_pct": 90,
}


def _digests(folder):
    result = {}
    for name in FILES:
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 32 * 1024**2:
            raise ValueError("expected a regular file up to 32 MiB for " + name)
        with path.open("rb") as f:
            result[name] = hashlib.file_digest(f, "sha256").hexdigest()
    return result


def _capture(folder):
    rows = list(io.read_rows(folder / "capture.json"))
    if len(rows) != 1 or set(rows[0]) != {
        "schema",
        "capture_id",
        "origin",
        "reference_clock",
        "can_clock",
        "v2x_clock",
    }:
        raise ValueError("invalid capture declaration")
    meta = rows[0]
    if meta["schema"] != "paired-bench-v1" or meta["origin"] not in (
        "synthetic_fixture",
        "esp32_lab_with_simulated_v2x",
    ):
        raise ValueError("unknown capture format")
    io.token(meta["capture_id"])
    if len({io.token(meta[k + "_clock"]) for k in ("reference", *STREAMS)}) != 3:
        raise ValueError("need distinct clock identifiers")
    return meta


def _clock(stream, points, problems):
    """Fit endpoints only. Interior markers independently check the fit."""
    if len(points) < 3:
        raise ValueError("need at least three markers per clock")
    if any(a[0] >= b[0] or a[1] >= b[1] for a, b in pairwise(points)):
        raise ValueError("clock markers must increase on both axes")
    start, ref, _ = points[0]
    end, last, _ = points[-1]
    slope = Fraction(last - ref, end - start)

    def aligned(t):
        if t < start or t > end:
            raise ValueError("observation outside clock anchors")
        return ref + slope * (t - start)

    drift = (slope - 1) * 1_000_000
    if abs(drift) > LIMITS["max_clock_drift_ppm"]:
        problems.add(stream + "_clock_drift")
    gap = max(b[1] - a[1] for a, b in pairwise(points))
    if last - ref < LIMITS["min_anchor_span_ms"] or gap > LIMITS["max_anchor_gap_ms"]:
        problems.add(stream + "_weak_anchors")
    errors = [abs(aligned(t) - r) for t, r, _ in points[1:-1]]
    # Guard is a descriptive sensitivity margin, not a statistical error guarantee.
    guard = (
        max(points[0][2], points[-1][2])
        + max(abs(aligned(t) - r) + u for t, r, u in points[1:-1])
        + slope / 2
    )
    return (
        aligned,
        guard,
        {
            "markers": len(points),
            "drift_ppm": round(float(drift), 3),
            "max_check_error_ms": round(float(max(errors)), 4),
            "max_marker_gap_ms": gap,
            "guard_ms": round(float(guard), 4),
        },
    )


def _clocks(folder, meta, problems):
    clocks = {meta[k + "_clock"]: k for k in STREAMS}
    points = {k: [] for k in STREAMS}
    for row in io.read_rows(folder / "anchors.jsonl"):
        if set(row) != {"clock", "device_ms", "reference_ms", "uncertainty_ms"}:
            raise ValueError("invalid marker schema")
        stream = clocks.get(io.token(row["clock"]))
        if stream is None:
            raise ValueError("unregistered device clock")
        points[stream].append(
            (
                io.number(row["device_ms"], 0, 10_000_000),
                io.number(row["reference_ms"], 0, 10_000_000),
                io.number(row["uncertainty_ms"], 1, 10000),
            )
        )
    return {k: _clock(k, points[k], problems) for k in STREAMS}


def _pair(can, radio, guard):
    """Refuse possible alternatives on either side, even outside the inner margin."""
    limit = LIMITS["max_pair_distance_ms"]
    outer = limit + guard
    distances = []
    for t in radio:
        i = bisect_left(can, t - outer)
        if bisect_right(can, t + outer) - i != 1:
            continue
        s = can[i]
        if bisect_right(radio, s + outer) - bisect_left(radio, s - outer) != 1:
            continue
        if abs(s - t) + guard <= limit:
            distances.append(abs(s - t))
    return distances


def audit(folder):
    folder = Path(folder)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("expected an export directory")
    digests = _digests(folder)
    meta = _capture(folder)
    problems = set()
    clocks = _clocks(folder, meta, problems)
    guard = sum(c[1] for c in clocks.values())
    if guard > LIMITS["max_combined_guard_ms"]:
        problems.add("clock_uncertainty")
    valid_clocks = not problems
    streams = {"can": io.read_can(folder / "can.csv"), "v2x": io.read_v2x(folder / "v2x.jsonl")}
    cases = set(streams["can"]) | set(streams["v2x"])
    if not cases:
        raise ValueError("empty measurement export")
    totals = Counter()
    seen = {k: set() for k in STREAMS}
    distances = []
    ready = 0
    for case in sorted(cases):
        issues = set()
        identities = set()
        times = {}
        for side in STREAMS:
            align = clocks[side][0]
            times[side] = seq = []
            for obs in streams[side].get(case, []):
                identities.add((obs.actor, obs.lane))
                if obs.tx_ms in seen[side]:
                    raise ValueError("duplicate sample time in single-device session")
                seen[side].add(obs.tx_ms)
                seq.append(align(obs.tx_ms))
                align(obs.seen_ms)
            seq.sort()
            totals[side] += len(seq)
            if len(seq) < LIMITS[f"min_{side}_samples"] or seq[-1] - seq[0] < LIMITS["min_span_ms"]:
                issues.add(side + "_incomplete")
            if any(b - a > LIMITS["max_gap_ms"] for a, b in pairwise(seq)):
                issues.add(side + "_gap")
        if len(identities) != 1:
            issues.add("identity_mismatch")
        pairs = (
            _pair(times["can"], times["v2x"], guard)
            if valid_clocks and len(identities) == 1
            else []
        )
        if not pairs or 100 * len(pairs) < LIMITS["min_v2x_coverage_pct"] * len(times["v2x"]):
            issues.add("insufficient_pairs")
        ready += int(not issues)
        problems.update(issues)
        distances.extend(pairs)
    if digests != _digests(folder):
        raise ValueError("export changed during audit")
    distances.sort()
    return {
        "schema": "paired-bench-audit-v1",
        "capture_id": meta["capture_id"],
        "declared_origin": meta["origin"],
        "provenance_verified": False,
        "status": "review" if problems else "aligned",
        "issues": sorted(problems),
        "limits": LIMITS,
        "sha256": digests,
        "clocks": {k: c[2] for k, c in clocks.items()},
        "combined_guard_ms": round(float(guard), 4),
        "cases": len(cases),
        "aligned_cases": ready,
        "can_samples": totals["can"],
        "v2x_samples": totals["v2x"],
        "matched_pairs": len(distances),
        "v2x_coverage": round(len(distances) / totals["v2x"], 6) if totals["v2x"] else None,
        "p95_skew_ms": round(float(distances[ceil(0.95 * len(distances)) - 1]), 4)
        if distances
        else None,
        "max_skew_ms": round(float(distances[-1]), 4) if distances else None,
    }


def fixture(folder):
    """Write a synthetic toy export to a new disposable directory only."""
    folder.mkdir()
    io.write_json(
        folder / "capture.json",
        {
            "schema": "paired-bench-v1",
            "capture_id": "synthetic-1",
            "origin": "synthetic_fixture",
            "reference_clock": "host",
            "can_clock": "bench",
            "v2x_clock": "sim",
        },
    )
    markers = []
    for name, offset, middle in (("bench", 1000, 3000), ("sim", 2000, 3500)):
        for t in (0, middle, 7000):
            markers.append(
                {
                    "clock": name,
                    "device_ms": offset + t,
                    "reference_ms": 10000 + t + int(t == middle),
                    "uncertainty_ms": 1,
                }
            )
    io.write_rows(folder / "anchors.jsonl", markers)

    def series(step, offset):
        return {
            "demo": [
                io.Observation(t + offset, t + offset + 10, "simulated", 1, t, 1000, 0)
                for t in range(step, 6001, step)
            ]
        }

    io.write_inputs(folder, series(100, 1000), series(200, 2004))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--self-test", action="store_true", help="audit disposable synthetic data")
    args = parser.parse_args()
    if args.self_test == (args.folder is not None):
        parser.error("choose either an exported folder or --self-test")
    try:
        if args.self_test:
            with TemporaryDirectory() as d:
                root = Path(d) / "synthetic"
                fixture(root)
                result = audit(root)
        else:
            result = audit(args.folder)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"Invalid bench export. {exc}\n")
    print(io.canonical(result).decode())
    return 0 if result["status"] == "aligned" else 1


if __name__ == "__main__":
    sys.exit(main())
