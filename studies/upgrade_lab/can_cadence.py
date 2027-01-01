"""Exploratory, single-channel persistent novelty with robust timing."""
from pathlib import Path
import csv
import sys
from collections import defaultdict, deque
from statistics import median
from can_study import profile, can_data, GEM, metrics, count_slices

WIDTHS = (8, 16, 32, 64, 128)


def timing(model, frames, times, width):
    periods, known = model
    histories = defaultdict(lambda: deque(maxlen=width))
    for f, t in zip(frames, times, strict=True):
        k = f.channel
        if k not in periods:
            yield float('inf')
            continue
        history = histories[k]
        if history and (history[-1][0] != f or abs(t-history[-1][1]) > 4*periods[k]):
            history.clear()
        history.append((f,t))
        if len(history) < width or f in known:
            yield 0.
            continue
        stamps = [item[1] for item in history]
        typical = median(b-a for a,b in zip(stamps,stamps[1:]))
        yield abs(typical / periods[k] - 1)


def run(folder, dest):
    normal, mixed = can_data(folder/GEM.filename)
    model = profile(normal.frames[:70000],normal.timestamps[:70000])
    rows = []
    for width in WIDTHS:
        val, clean, test = [list(timing(model,fs,ts,width)) for fs,ts in (
            (normal.frames[70000:85000],normal.timestamps[70000:85000]),
            (normal.frames[85000:],normal.timestamps[85000:]),
            (mixed.frames,mixed.timestamps))]
        for budget in (.001,.01):
            cutoff = sorted(val,reverse=True)[int(budget*len(val))]
            pred = [int(s>cutoff) for s in test]
            counts = count_slices(mixed.truth,pred,mixed.categories)
            rows.append(dict(width=width,budget=budget,threshold=cutoff,
                val_fp=sum(s>cutoff for s in val),clean_fp=sum(s>cutoff for s in clean),
                **metrics(mixed.truth,pred), **{k:a['flagged'] for k,a in counts.items()}))
    with dest.open('w', newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
