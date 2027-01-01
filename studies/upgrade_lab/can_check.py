"""Counterfactual removals test the dependence on simultaneous channel freezes."""
from pathlib import Path
import sys
import csv
from can_pairs import scan, profile, can_data, GEM


def audit(folder,dest):
    normal, mixed = can_data(folder/GEM.filename)
    stats = []
    def record(name, model, samples):
        frames, times, labels = zip(*samples)
        scores = scan(model, frames, times, True)
        for label in sorted(set(labels)):
            indices = [k for k,v in enumerate(labels) if v == label]
            hits = [k for k in indices if scores[k] >= 16]
            stats.append(dict(scene=name, label=label, total=len(indices), alerts=len(hits),
                              first_delay_ms=round(times[hits[0]]-times[indices[0]],3) if hits else ''))
    model = profile(normal.frames[:70000],normal.timestamps[:70000])
    for remove in (None,'DoS','Brake Tampering','Steering Tampering'):
        rows = [(f,t,y) for f,t,y in zip(mixed.frames,mixed.timestamps,mixed.categories) if y != remove]
        record('full' if remove is None else 'without '+remove, model, rows)
    for offset in range(30000,100000,10000):
        fit = profile(normal.frames[:offset],normal.timestamps[:offset])
        block = slice(offset,offset+10000)
        record('normal after '+str(offset),fit,zip(normal.frames[block],normal.timestamps[block],normal.categories[block]))
    with dest.open('w', newline='') as f:
        writer = csv.DictWriter(f,fieldnames=stats[0])
        writer.writeheader()
        writer.writerows(stats)


if __name__ == '__main__':
    audit(Path(sys.argv[1]),Path(sys.argv[2]))
