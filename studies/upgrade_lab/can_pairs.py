"""Exploratory co-freeze audit. Use previously seen training data for channel pairing."""
import csv
import sys
from collections import Counter
from pathlib import Path
from can_study import profile, can_data, GEM, metrics, count_slices

WINDOWS = (8, 16, 32, 64, 128)


def pair_map(periods, known):
    diversity = Counter(f.channel for f in known)
    # Comparable nominal periods, historically variable payloads.
    return {k: [j for j in periods if j != k and min(diversity[j], diversity[k]) >= 16
                and max(periods[j],periods[k]) <= 1.15*min(periods[j],periods[k])]
            for k in periods}


def scan(model, frames, times, require_peer):
    periods, known = model
    peers = pair_map(periods, known)
    last = {}
    scores = []
    for f,t in zip(frames,times,strict=True):
        k = f.channel
        if k not in periods:
            scores.append(float('inf'))
            continue
        prior, stamp, run = last.get(k, (None,t,0))
        run = run + 1 if f == prior and abs(t-stamp) <= 4*periods[k] else 1
        last[k] = f,t,run
        own = run if f not in known else 0
        if require_peer:
            partner = max((last[j][2] for j in peers[k] if j in last and
                           last[j][0] not in known and abs(t-last[j][1]) <= 2*periods[j]), default=0)
            own = min(own,partner)
        scores.append(own)
    return scores


def run(folder, dest):
    normal, mixed = can_data(folder/GEM.filename)
    model = profile(normal.frames[:70000],normal.timestamps[:70000])
    rows = []
    for paired in (False, True):
        cal,clean,test = [scan(model,fs,ts,paired) for fs,ts in (
            (normal.frames[70000:85000],normal.timestamps[70000:85000]),
            (normal.frames[85000:],normal.timestamps[85000:]),
            (mixed.frames,mixed.timestamps))]
        # Select the shortest persistence with <= 0.1% validation FPR. Include all choices.
        chosen = next((n for n in WINDOWS if sum(s>=n for s in cal) <= len(cal)*.001),None)
        for n in WINDOWS:
            y = [int(s>=n) for s in test]
            slices = count_slices(mixed.truth,y,mixed.categories)
            rows.append(dict(peer=paired,window=n,selected=n==chosen,
                  val_fp=sum(s>=n for s in cal),clean_fp=sum(s>=n for s in clean),
                  **metrics(mixed.truth,y),**{k:v['flagged'] for k,v in slices.items()}))
    with dest.open('w', newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
