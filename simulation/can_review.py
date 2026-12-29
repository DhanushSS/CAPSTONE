"""Exploratory aggregate audit of the two previously used GEM-CAN files.

This subcommand is separate from the simulation. No raw frame or channel values
are written to the report. Requires an already cached, checksum-verified archive.
"""
import argparse
from collections import Counter, defaultdict, deque
import json
from pathlib import Path
from verdicttrace import __version__
from verdicttrace.bench.data import GEM, can_data
from verdicttrace.bench.metrics import calibrate_control, predict, metrics
from verdicttrace.bench.models import ByteModel
from verdicttrace.io import write_json

ROOT = Path(__file__).resolve().parent
WINDOW = 32
ALPHA = 0.01


def recurrence(known, stream, width=WINDOW):
    """Count occurrences of previously unseen joint symbols in causal windows."""
    if type(width) is not int or not 1 <= width <= 256:
        raise ValueError("bad history width")
    buffers = defaultdict(lambda: deque(maxlen=width))
    scores = []
    for f in stream:
        q = buffers[f.channel]
        q.append(f)
        scores.append(0 if f in known else q.count(f))
    return scores


def measure(capture, flags):
    totals = Counter(capture.categories)
    alerts = Counter()
    distinct, detected = defaultdict(set), defaultdict(set)
    for f, cat, flag in zip(capture.frames, capture.categories, flags, strict=True):
        distinct[cat].add(f)
        if flag:
            detected[cat].add(f)
            alerts[cat] += 1
    return {name: dict(frames=totals[name], alerts=alerts[name],
                       distinct=len(distinct[name]), distinct_ever_alerted=len(detected[name]))
            for name in sorted(totals)}


def grouped_control(fit, val):
    """Learn a separate normal reference per channel, backing off on sparse groups."""
    seen = set(fit)
    channels = {f.channel for f in fit}
    reference = defaultdict(list)
    scores = recurrence(seen, val)
    for f, x in zip(val, scores, strict=True):
        reference[f.channel].append(x)
    pooled = calibrate_control(scores, ALPHA)
    cuts = {k: calibrate_control(values, ALPHA) for k, values in reference.items()
            if len(values) >= 100}

    def detect(frames):
        return [int(f.channel not in channels or s >= cuts.get(f.channel, pooled))
                for f, s in zip(frames, recurrence(seen, frames), strict=True)]
    return detect


def audit(path):
    normal, mixed = can_data(path)
    if len(normal.frames) != 100000 or any(normal.truth) or len(mixed.frames) != 43444:
        raise ValueError("unexpected release")
    fit, val, clean = normal.frames[:70000], normal.frames[70000:85000], normal.frames[85000:]
    known = set(fit)
    byte = ByteModel(fit)
    models = {
        "byte_rarity": lambda fs: [byte.score(f) for f in fs],
        "unseen_joint": lambda fs: [int(f not in known) for f in fs],
        "recurrence": lambda fs: recurrence(known, fs),
    }
    result = {}
    for name, scoring in models.items():
        calibration = scoring(val)
        # The binary comparator is deliberately uncalibrated. Its false alarm
        # rate is part of this audit and is not constrained by the budget.
        cut = 1 if name == "unseen_joint" else calibrate_control(calibration, ALPHA)
        flags = predict(scoring(mixed.frames), cut)
        result[name] = dict(cutoff=cut,
            calibration=metrics([0]*len(val), predict(calibration, cut)),
            clean=metrics([0]*len(clean), predict(scoring(clean), cut)),
            scenario=metrics(mixed.truth, flags), slices=measure(mixed, flags))
    # Exploratory follow-up after the pooled reference saturated at the window size.
    stratified = grouped_control(fit, val)
    flags = stratified(mixed.frames)
    result["per_channel"] = dict(cutoff="per channel + unseen identifier",
        calibration=metrics([0]*len(val), stratified(val)), clean=metrics([0]*len(clean), stratified(clean)),
        scenario=metrics(mixed.truth, flags), slices=measure(mixed, flags))
    return dict(source="https://doi.org/10.5281/zenodo.18283067", sha256=GEM.sha256,
                caveat="Post hoc analysis on a previously inspected capture. No policy input.",
                normal_train=len(fit), history_per_channel=WINDOW, methods=result)


def show(result):
    for name, r in result["methods"].items():
        print(f"{name:16s} | clean FPR {r['clean']['fpr']:.2%} | mixed FPR {r['scenario']['fpr']:.2%}")
        for category, row in r["slices"].items():
            print(f"  {category:19s} {row['alerts']}/{row['frames']} flagged "
                  f"({row['distinct']} distinct messages)")
    print(result["caveat"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="VerdictTrace " + __version__)
    parser.add_argument("--archive", type=Path, help="Recompute from existing local GEM-CAN archive")
    parser.add_argument("--out", type=Path, help="New destination for aggregate JSON")
    opts = parser.parse_args()
    if opts.out and (opts.out.exists() or not opts.archive):
        parser.error("Choose a new output file and supply --archive.")
    r = audit(opts.archive) if opts.archive else json.loads((ROOT/"results/can_review.json").read_bytes())
    if opts.out:
        opts.out.parent.mkdir(parents=True, exist_ok=True)
        write_json(opts.out, r)
    show(r)
