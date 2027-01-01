"""Training-only normal timing and novelty profiles, evaluated on both GEM-CAN recordings."""
from collections import defaultdict, deque
from pathlib import Path
import csv
import math
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'simulation'))
from verdicttrace.bench.data import GEM, can_data
from verdicttrace.bench.metrics import calibrate_control, metrics, count_slices
from can_review import grouped_control

WIDTHS = (8, 32, 128)


def profile(frames, times):
    gaps = defaultdict(list)
    last = {}
    for frame, t in zip(frames, times, strict=True):
        key = frame.channel
        if key in last and t > last[key]:
            gaps[key].append(t - last[key])
        last[key] = t
    return {k:median(v) for k,v in gaps.items()}, set(frames)


def stream(model, frames, times):
    periods, known = model
    sequences = defaultdict(lambda: deque(maxlen=max(WIDTHS)+1))
    result = defaultdict(list)
    for f,t in zip(frames, times, strict=True):
        k = f.channel
        history = sequences[k]
        history.append((t, f))
        for n in WIDTHS:
            drift = 0.
            if len(history) > n and k in periods:
                elapsed = t - history[-n-1][0]
                if elapsed > 0:
                    drift = abs(math.log(elapsed/(n*periods[k])))
            repetitions = 0
            if f not in known:
                repetitions = sum(item == f for _,item in list(history)[-n:])
            result[f'period_{n}'].append(drift)
            result[f'joint_{n}'].append(drift * repetitions/n)
            result[f'repeat_{n}'].append(repetitions)
    return result


def calibrate(frames, scores):
    groups = defaultdict(list)
    for frame, score in zip(frames, scores, strict=True):
        groups[frame.channel].append(score)
    return {k:calibrate_control(vals, .01) for k,vals in groups.items()}


def run(folder, destination):
    normal, scenario = can_data(folder/GEM.filename)
    fit = normal.frames[:70000]
    model = profile(fit, normal.timestamps[:70000])
    val = normal.frames[70000:85000]
    prior = grouped_control(fit, val)
    batches = [(val, normal.timestamps[70000:85000]),
               (normal.frames[85000:], normal.timestamps[85000:]),
               (scenario.frames, scenario.timestamps)]
    flags = {'identifier':[[int(f.channel not in model[0]) for f in fs] for fs,_ in batches],
             'previous_channel':[prior(fs) for fs,_ in batches]}
    values = [stream(model, fs, ts) for fs,ts in batches]
    for name, scores in values[0].items():
        cuts = calibrate(val, scores)
        flags[name] = [[int(f.channel not in cuts or s >= cuts[f.channel])
                        for f,s in zip(fs,arrays[name],strict=True)]
                       for (fs,_),arrays in zip(batches,values)]
    rows = []
    for name,(v,c,m) in flags.items():
        parts = count_slices(scenario.truth, m, scenario.categories)
        rows.append(dict(method=name,val_fp=sum(v),clean_fp=sum(c),
                         **metrics(scenario.truth,m), **{k:a['flagged'] for k,a in parts.items()}))
    with destination.open('w', newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]))
