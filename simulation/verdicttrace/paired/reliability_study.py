"""Generate label-blind replay traces for a matched record-reliability comparison."""

import argparse
import gzip
import hashlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import io
from ..sim.scenes import rng
from . import (
    decide,
    experiment,
    followup,
    paired_data,
    reliability,
    residual,
    target_policy,
    target_study,
)
from . import single_study as reference
from .reliability_audit import COHORTS, PROFILES, analyze, verify

ROOT = Path(__file__).parent


def noisy(event, samples):
    """Contaminate only the archive. Reuse indexed draws across early and late views."""
    result = {}
    for side in decide.LAYERS:
        rows = list(samples.get(side, ()))
        gen = rng("isolated-archive-v1", event.event_id, side)
        indices = [i for i, r in enumerate(rows) if event.tick_ms - 3120 < r.tx_ms]
        if indices and gen.random() < 0.25:
            i = gen.choice(indices)
            rows[i] = replace(rows[i], value=round(rows[i].value + gen.choice((-3.5, 3.5)), 2))
        result[side] = rows
    return result


def readouts(event, row, archive):
    """Build one observation at a time. Do not expose placement to the rule."""
    eligible = {s: True if row[s] is not None else None for s in decide.LAYERS}
    samples = archive.views(event)
    for view in samples.values():
        for s in decide.LAYERS:
            if eligible[s] is None:
                view[s] = []
    placement = "late" if rng("journal-location-v1", event.event_id).random() < 0.5 else "journal"
    early, late = samples["journal"], samples["late"]
    versions = {
        "early": early,
        "late": late,
        "lossy": samples["lossy"],
        "absent": {},
        "spike": noisy(event, early),
        "late_spike": noisy(event, late),
    }
    features = {k: reliability.inspect(event, eligible, v) for k, v in versions.items()}
    features["mixed"] = features["late" if placement == "late" else "early"]
    features["combined"] = features["late_spike" if placement == "late" else "spike"]
    del features["late_spike"]
    return features


def predict(event, row, refs, features, model, limits, boxes):
    """The detector sees eligible measurements and one record, then routing uses identity."""
    for s in decide.LAYERS:
        if row[s] is None:
            refs[s] = []
    baseline = reference.predict(event, row, refs, model, limits)
    layers = target_policy.measurements(row, baseline["evidence"])
    guard = baseline["verdicts"]["guard"]
    eid = event.event_id
    scale = {
        s: reliability.roughness(event, s) if row[s] is not None else None for s in decide.LAYERS
    }
    routes = {}
    for profile in PROFILES:
        reviews = reliability.compare(layers, guard, features[profile])
        reviews["quality"] = reliability.quality_check(layers, scale, reviews)
        packed = {}
        for name, review in reviews.items():
            tickets = [
                box.route(event.actor, event.tick_ms, eid, review) for box in boxes[profile, name]
            ]
            if review.verdict == "benign" and reviews["prior"].verdict != "benign":
                raise AssertionError("new clearance")
            packed[name] = [
                review.verdict,
                review.reason,
                *(t.first_id if t is not None else None for t in tickets),
            ]
        routes[profile] = packed
    shadow = experiment.observe(eid, True, experiment.condition(eid))["observed"]
    return {
        "event_id": eid,
        "drive": event.drive,
        "actor": event.actor,
        "time": event.tick_ms,
        "missing": [s for s in decide.LAYERS if row[s] is None],
        "hold_outcome": shadow,
        "reviews": routes,
    }


def new_cases():
    return defaultdict(lambda: (reliability.Inbox(), reliability.Inbox(12_000)))


def run_seed(folder, seed):
    with TemporaryDirectory() as tmp:
        model, limits, fitted = reference.fit(Path(tmp), seed)
    labels = {}
    if len(fitted) != 120:
        raise ValueError("incorrect fit split")
    path = folder / f"events-{seed}.jsonl.gz"
    digest = hashlib.sha256()
    with (
        path.open("xb") as out,
        gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0, compresslevel=3) as stream,
    ):
        for split, smooth, bias, groups in reference.VIEWS:
            for i in range(paired_data.SIZES[split]):
                reader, archive = residual.Recorder(), target_study.Capture()
                boxes = {g: new_cases() for g in groups}
                for event, t in paired_data.generate_drive(
                    seed,
                    split,
                    i,
                    observe_source=reader,
                    observe_capture=archive,
                    smooth=smooth,
                    shared_bias=bias,
                ):
                    eid = event.event_id
                    if event.drive in fitted:
                        raise ValueError("evaluation drive used for fitting")
                    row = {s: decide.extract(event, s) for s in decide.LAYERS}
                    common = readouts(event, row, archive)
                    for group in groups:
                        e, x, hidden = (
                            followup.hide_radio(event, row)
                            if group == "dropout"
                            else (event, row, False)
                        )
                        views = readouts(e, x, archive) if hidden else common
                        refs = reference.select(reader.samples[eid], group)
                        rec = predict(e, x, refs, views, model, limits, boxes[group])
                        line = io.canonical(dict(rec, condition=group, masked=hidden)) + b"\n"
                        stream.write(line)
                        digest.update(line)
                    if bias or smooth:
                        if labels.get(eid) != t:
                            raise ValueError("counterfactual changed label")
                    elif eid in labels:
                        raise ValueError("duplicate event")
                    else:
                        labels[eid] = t
    io.write_rows(folder / f"labels-{seed}.jsonl", labels.values())
    return seed, digest.hexdigest()


def run(folder, jobs):
    seeds = [s for group in COHORTS.values() for s in group]
    if len(set(seeds)) != len(seeds) or set(seeds) & {301, 302, 303}:
        raise ValueError("invalid cohort schedule")
    if not 1 <= jobs <= len(seeds):
        raise ValueError("invalid worker count")
    folder.mkdir(parents=True, exist_ok=False)
    raw = folder / "raw"
    raw.mkdir()
    traces = {}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for seed, digest in pool.map(run_seed, [raw] * len(seeds), seeds):
            traces[seed] = digest
            print("Completed", seed, flush=True)
    analyze(raw, folder, traces)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    run(args.destination, args.jobs)
    if args.verify:
        verify(args.destination, ROOT / "results" / "reliability")
        print("Verified all raw trace hashes and results.")
