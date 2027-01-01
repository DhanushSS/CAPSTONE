"""Optional offline DYNOTEARS ablation. See LAG_STUDY.md for the frozen design."""

from graphlib import TopologicalSorter
from math import isfinite

import numpy as np
from scipy.linalg import expm
from scipy.optimize import minimize

from . import experiment

FIELDS = ("can_acceleration", "can_delta_speed_rate", "v2x_acceleration", "v2x_delta_speed_rate")
D = len(FIELDS)
BIN = 400
PENALTY = 0.05
EDGE = 0.05
TOL = 1e-8


def _stream(event, side):
    start = event.tick_ms - 6120
    obs = {}
    for x in getattr(event, side):
        if (
            x.actor != event.actor
            or x.lane != event.lane
            or not start < x.tx_ms <= x.seen_ms <= event.tick_ms
        ):
            continue
        if obs.setdefault(x.tx_ms, x) != x:
            return {}
    # Integrate right-endpoint acceleration on the original irregular grid.
    intervals = {}
    previous = None
    total = 0
    for t in sorted(obs):
        if previous is not None:
            total += (t - previous) * obs[t].accel_cmps2
        if (t - start) % BIN == 0:
            if t - BIN in obs:
                intervals[t] = (
                    total / (100 * BIN),
                    (obs[t].speed_cms - obs[t - BIN].speed_cms) * 10 / BIN,
                )
            total = 0
        previous = t
    return intervals


def _pairs(event, row):
    """Each row contains [current variables, previous variables] from this event."""
    if any(row[k] is None for k in ("can", "v2x")):
        return None
    can, radio = _stream(event, "can"), _stream(event, "v2x")
    joint = {t: can[t] + radio[t] for t in can if t in radio}
    pairs = [joint[t] + joint[t - BIN] for t in sorted(joint) if t - BIN in joint]
    return np.asarray(pairs, dtype=float) if len(pairs) >= 4 else None


def _objective(vector, gram, rho, alpha):
    """Split signed W and A into positive and negative parts for L-BFGS-B."""
    plus, minus = vector.reshape(2, 2 * D, D)
    coef = plus - minus
    w = coef[:D]
    delta = coef.copy()
    delta[:D] -= np.eye(D)
    grad = gram @ delta
    fit = 0.5 * np.sum(delta * grad)
    exp = expm(w * w)
    h = np.trace(exp) - D
    grad[:D] += 2 * w * exp.T * (alpha + rho * h)
    value = fit + PENALTY * np.sum(vector) + alpha * h + rho * h * h / 2
    return value, np.stack((grad + PENALTY, PENALTY - grad)).ravel()


def _solve(standardized):
    """Solve the joint objective from Pamfil et al. (2020), equations 4–7."""
    gram = standardized.T @ standardized / len(standardized)
    bounds = [((0, 0) if i == j else (0, None)) for i in range(2 * D) for j in range(D)] * 2
    vector = np.zeros(len(bounds))
    rho, alpha, old_h = 1.0, 0.0, float("inf")
    for _ in range(30):
        while True:
            result = minimize(
                _objective,
                vector,
                args=(gram, rho, alpha),
                jac=True,
                bounds=bounds,
                method="L-BFGS-B",
                options={"maxiter": 2000, "maxls": 50, "ftol": 1e-13, "gtol": 1e-8},
            )
            if not result.success or not np.isfinite(result.x).all():
                raise ValueError(f"DYNOTEARS optimization failed: {result.message}")
            pos, neg = result.x.reshape(2, 2 * D, D)
            coef = pos - neg
            h = float(np.trace(expm(coef[:D] ** 2)) - D)
            if h <= max(TOL, 0.25 * old_h):
                break
            rho *= 10
            if rho > 1e16:
                raise ValueError("DYNOTEARS could not satisfy the DAG constraint")
        if h <= TOL:
            coef[np.abs(coef) < EDGE] = 0.0
            # Topological sorting verifies exact acyclicity after thresholding.
            graph = {j: set(np.flatnonzero(coef[:D, j])) for j in range(D)}
            tuple(TopologicalSorter(graph).static_order())
            return coef, h
        vector, old_h, alpha = result.x, h, alpha + rho * h
    raise ValueError("DYNOTEARS failed to converge")


def _fit(train):
    blocks = [pairs for e, row in train if (pairs := _pairs(e, row)) is not None]
    if not blocks:
        raise ValueError("no eligible training events")
    stacked = np.vstack(blocks)
    z = stacked.reshape(-1, D)
    center, scale = z.mean(axis=0), z.std(axis=0)
    if not np.isfinite(z).all() or (scale < 1e-10).any():
        raise ValueError("invalid or constant training observations")

    def transform(rows):
        return ((rows.reshape(-1, D) - center) / scale).reshape(-1, 2 * D)

    weights, h = _solve(transform(stacked))
    delta = weights.copy()
    delta[:D] -= np.eye(D)

    def residual(block):
        return float(np.sqrt(np.mean((transform(block) @ delta) ** 2)))

    reference = sorted(residual(block) for block in blocks)

    def bonus(block):
        if block is None:
            return 0.0
        return (
            0.04 * int(np.searchsorted(reference, residual(block), side="right")) / len(reference)
        )

    info = {
        "features": list(FIELDS),
        "bin_ms": BIN,
        "lag_order": 1,
        "training_events": len(blocks),
        "training_pairs": len(stacked),
        "training_center": center.round(8).tolist(),
        "training_scale": scale.round(8).tolist(),
        "w": weights[:D].round(8).tolist(),
        "a": weights[D:].round(8).tolist(),
        "contemporaneous_edges": int(np.count_nonzero(weights[:D])),
        "lagged_edges": int(np.count_nonzero(weights[D:])),
        "h_before_threshold": h,
    }
    return info, bonus


def _rank(sample, sample_events, bonus):
    orders = experiment.queue_order(sample)
    del orders["arrival"]
    score = {}
    scored = 0
    for rec in orders["raw"]:
        eid = rec["event_id"]
        block = _pairs(*sample_events[eid])
        if None in rec["signals"].values():
            block = None
        scored += int(block is not None)
        raw = rec["assessment"]["raw_score"]
        if not isfinite(raw) or not 0 <= raw <= 1:
            raise ValueError("invalid priority")
        score[eid] = round(min(1.0, raw + bonus(block)), 8)

    orders["dynotears"] = sorted(
        orders["raw"],
        key=lambda r: (-score[r["event_id"]], r["tick_ms"], r["drive"], r["event_id"]),
    )
    return orders, score, scored


def study(train, predictions, labels, prepared):
    """Rank the existing review sample, then evaluate against a separate key."""
    train_drives = {e.drive for e, _ in train}
    train_ids = {e.event_id for e, _ in train}
    seen = set()
    sample_events = {}
    for split in experiment.EVALUATIONS:
        source = {e.event_id: (e, row) for e, row in prepared[split]}
        records = predictions[split]
        ids = {r["event_id"] for r in records}
        drives = {r["drive"] for r in records}
        if (
            drives & train_drives
            or ids & (train_ids | seen)
            or ids != set(source)
            or len(ids) != len(records)
            or len(source) != len(prepared[split])
        ):
            raise ValueError("split overlap or incomplete observation mapping")
        seen.update(ids)
        train_drives.update(drives)
        for r in records:
            e, row = source[r["event_id"]]
            if (e.drive, e.tick_ms) != (r["drive"], r["tick_ms"]):
                raise ValueError("mismatched event context")
            sample_events[e.event_id] = e, row

    info, bonus = _fit(train)
    sample = list(experiment.sample_records(predictions))
    orders, score, scored = _rank(sample, sample_events, bonus)
    full = {k: _rank(records, sample_events, bonus) for k, records in predictions.items()}
    # No access to the answer key before the ordering is fixed.
    result = experiment.queue_scores(orders, labels)
    raw_selected = {r["event_id"] for r in orders["raw"][:10]}
    for arm, rows in orders.items():
        chosen = [r["event_id"] for r in rows[:10]]
        result[arm]["selected"] = chosen
        result[arm]["replaced_vs_raw"] = len(raw_selected.difference(chosen))
        if arm == "dynotears":
            priorities = [score[r["event_id"]] for r in rows]
        else:
            field = "score" if arm == "timing" else "raw_score"
            priorities = [r["assessment"][field] for r in rows]
        result[arm]["changed_vs_raw"] = sum(
            p != r["assessment"]["raw_score"] for p, r in zip(priorities, rows, strict=True)
        )
    return {
        "model": info,
        "exploratory_half": {
            k: _half(order, labels, valid) for k, (order, _, valid) in full.items()
        },
        "arms": result,
        "sample_windows": len(sample),
        "eligible_windows": len(orders["raw"]),
        "scored_windows": scored,
    }


def _half(orders, labels, valid):
    n = len(orders["raw"])
    slots = n // 2
    raw = {r["event_id"] for r in orders["raw"][:slots]}
    result = {}
    for key, records in orders.items():
        chosen = {r["event_id"] for r in records[:slots]}
        count = sum(labels[eid]["suspicious"] for eid in chosen)
        result[key] = {
            "candidates": n,
            "scorable": valid,
            "slots": slots,
            "positives": count,
            "precision": experiment.ratio(count, slots),
            "replaced_vs_raw": len(raw - chosen),
        }
    return result
