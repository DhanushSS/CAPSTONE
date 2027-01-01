"""Learn independent motion checks and abstain on uncertain pairs. No file access."""

from dataclasses import dataclass
from math import ceil
from statistics import mean

from ..bench.models import fit_tree, tree_score
from ..sim.scenes import rng

LAYERS = ("can", "v2x")
POLICIES = ("can", "v2x", "fixed", "selective")


@dataclass(frozen=True)
class Features:
    values: tuple
    peak_ms: int


def extract(event, layer):
    """No future samples, history across events, actor substitutions or hidden keys."""
    if layer not in LAYERS:
        raise ValueError("invalid source")
    visible = {}
    for x in getattr(event, layer):
        if x.actor != event.actor or x.lane != event.lane:
            continue
        if not event.tick_ms - 6120 < x.tx_ms <= x.seen_ms <= event.tick_ms:
            continue
        if x.tx_ms in visible and visible[x.tx_ms] != x:
            return None
        visible[x.tx_ms] = x
    seq = sorted(visible.values(), key=lambda r: r.tx_ms)
    if len(seq) < 10 or seq[-1].tx_ms - seq[0].tx_ms < 4500 or event.tick_ms - seq[-1].tx_ms > 650:
        return None
    # A one-second average smooths discretization of speed differences.
    bins = []
    for end, b in enumerate(seq):
        if end == 0:
            continue
        start = end - 1
        while start and b.tx_ms - seq[start].tx_ms < 900:
            start -= 1
        a = seq[start]
        duration = (b.tx_ms - a.tx_ms) / 1000
        if not 0.8 <= duration <= 1.4:
            continue
        integrated = (
            sum(
                (seq[i].tx_ms - seq[i - 1].tx_ms) * seq[i].accel_cmps2
                for i in range(start + 1, end + 1)
            )
            / 100000
        )
        bins.append(((integrated - (b.speed_cms - a.speed_cms) / 100) / duration, b.tx_ms))
    if len(bins) < 6:
        return None
    late = [v for v, t in bins if t > event.tick_ms - 2620]
    early = [v for v, t in bins if t <= event.tick_ms - 3120]
    if len(late) < 3 or len(early) < 2:
        return None
    x = (
        abs(mean(late)),
        mean(map(abs, late)),
        abs(mean(early)),
        abs(mean(late) - mean(early)),
        mean(abs(v) for v, _ in bins),
        abs(mean(v for v, _ in bins)),
    )
    return Features(tuple(round(v, 6) for v in x), max(bins, key=lambda pair: abs(pair[0]))[1])


def prepare(events):
    return [(e, {k: extract(e, k) for k in LAYERS}) for e in events]


def signals(model, row):
    return {
        side: None
        if row[side] is None
        else round(mean(tree_score(tree, row[side].values) for tree in model["layers"][side]), 8)
        for side in LAYERS
    }


def _quantile(xs, p):
    if not xs:
        raise ValueError("insufficient calibration examples")
    return sorted(xs)[max(0, ceil(len(xs) * p) - 1)]


def fit(train, train_truth, calibration, cal_truth):
    """Bootstrap whole drives. Fit cutoffs once using a separate calibration split."""
    drives = sorted({e.drive for e, _ in train})
    if set(drives) & {e.drive for e, _ in calibration}:
        raise ValueError("training and calibration drives overlap")
    model = {"layers": {}, "drives": len(drives)}
    for side in LAYERS:
        groups = {drive: [] for drive in drives}
        for e, row in train:
            if row[side] is not None:
                groups[e.drive].append(
                    (row[side].values, int(side in train_truth[e.event_id]["layers"]))
                )
        trees = []
        for n in range(15):
            sample = rng("paired-bag", side, n).choices(drives, k=len(drives))
            x, y = zip(*(item for drive in sample for item in groups[drive]))
            trees.append(fit_tree(x, y, depth=4, min_rows=12))
        model["layers"][side] = trees
    dist = {False: [], True: []}
    for e, row in calibration:
        scores = signals(model, row)
        if None not in scores.values():
            dist[cal_truth[e.event_id]["suspicious"]].append(max(scores.values()))
    # Leave ties unresolved. These are empirical targets on correlated windows.
    model["cutoffs"] = {
        "low": min(0.5, _quantile(dist[True], 0.10)),
        "high": max(0.5, _quantile(dist[False], 0.975)),
        "positive_n": len(dist[True]),
        "negative_n": len(dist[False]),
    }
    return model


def decide(model, row, mode="selective", timing=True):
    if mode not in POLICIES:
        raise ValueError("invalid comparison")
    scores = signals(model, row)
    selected = (mode,) if mode in LAYERS else LAYERS
    missing = any(scores[k] is None for k in selected)
    raw = max((scores[k] for k in selected if scores[k] is not None), default=0.0)
    low, high = (
        (0.5, 0.5) if mode != "selective" else (model["cutoffs"]["low"], model["cutoffs"]["high"])
    )
    if missing:
        label, reason = "unknown", "incomplete_or_unmatched"
    elif raw > high:
        label, reason = "suspicious", "above_review_cutoff"
    elif raw < low:
        label, reason = "benign", "below_clear_cutoff"
    else:
        label, reason = "unknown", "overlap_or_tie"
    # Nothing below this line can change a verdict, eligibility or delivery.
    coincident = (
        not missing
        and len(selected) == 2
        and min(scores.values()) > 0.5
        and abs(row["can"].peak_ms - row["v2x"].peak_ms) <= 400
    )
    priority = min(1.0, raw + (0.04 if timing and coincident else 0.0))
    support = [k for k in selected if scores[k] is not None and scores[k] > 0.5]
    assessment = {
        "verdict": label,
        "reason": reason,
        "score": round(priority, 8),
        "raw_score": raw,
        "timing_bonus": round(priority - raw, 8),
        "support": support,
        "action": "allow" if label == "benign" else "review",
    }
    return assessment, scores
