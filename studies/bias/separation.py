"""Exploratory speed-gap analysis after all primary decisions have been frozen.

Read saved decisions and simulated truth. No information passes back to a detector.
No real-time threshold is selected. All bootstrap resampling units are whole drives.
"""
import argparse
import csv
import gzip
import json
from pathlib import Path
import numpy as np

BOUNDS = [250000, 500000, 1000000, 1500000]
BANDS = ['[0,0.25]', '(0.25,0.5]', '(0.5,1]', '(1,1.5]', '(1.5,inf)']
SAMPLES = 10000


def collect(work):
    with gzip.open(work/'data'/'truth.csv.gz', 'rt') as f:
        gaps = {(int(r['seed']), int(r['second'])):
                abs(int(r['target_um_s']) - int(r['other_um_s'])) for r in csv.DictReader(f)}
    seeds = [root + j for root, size in ((710000, 200), (712000, 200), (714000, 100))
             for j in range(size)]
    indices = {s: j for j, s in enumerate(seeds)}
    counts = np.zeros((len(seeds), 5, 4), dtype=np.int64)
    seen = set()
    with gzip.open(work/'results'/'decisions.csv.gz', 'rt') as f:
        for r in csv.DictReader(f):
            if (r['cohort'], r['scenario'], r['ms'], r['schedule']) != ('data', 'joint', '400', 'long'):
                continue
            key = (int(r['seed']), int(r['second']))
            assert key not in seen and key in gaps
            seen.add(key)
            if r['open'] != '1' or r['shared'] != '1':
                continue
            band = int(np.searchsorted(BOUNDS, gaps[key], side='left'))
            pair, wide, slow = (int(r[k]) for k in ('pair', 'wide', 'bounded'))
            assert 0 <= wide <= slow <= pair <= 1
            counts[indices[key[0]], band] += [1, pair, wide, slow]
    assert len(seen) == len(gaps) == 60000
    assert counts[:400].sum((0, 1)).tolist() == [5999, 5865, 4354, 4640]
    assert counts[400:].sum((0, 1)).tolist() == [1500, 1471, 297, 372]
    assert counts[400:, -1].sum() == 0
    return counts


def summarize(a, b):
    # First four bands span all the close-speed observations. The target is
    # the observed distribution of open faults, including unusable pairs.
    weights = b[:, :4, 0] / b[:, :, 0].sum(axis=1, keepdims=True)
    assert (a[:, :4, 0] > 0).all()
    standardized = (weights * a[:, :4, 3] / a[:, :4, 0]).sum(axis=1)
    main = a[:, :, 3].sum(axis=1) / a[:, :, 0].sum(axis=1)
    close = b[:, :, 3].sum(axis=1) / b[:, :, 0].sum(axis=1)
    return {'main_pct': main * 100, 'similar_pct': close * 100,
            'main_at_similar_mix_pct': standardized * 100,
            'unadjusted_main_minus_similar_pp': (main-close) * 100,
            'standardized_main_minus_similar_pp': (standardized-close) * 100}


def analyze(work, out):
    by_drive = collect(work)
    main, close = by_drive[:400], by_drive[400:]
    table = []
    for label, data in (('main', main), ('close', close)):
        for j, (total, pair, wide, bounded) in enumerate(data.sum(0)):
            if not total:
                continue
            table.append(dict(cohort=label, gap_m_s=BANDS[j],
                              contributing_drives=int((data[:, j, 0] > 0).sum()),
                              open_fault=total, usable=pair, unrestricted=wide,
                              gradual=bounded, gradual_pct=round(100*float(bounded)/total, 5)))
    observed = summarize(main.sum(0, keepdims=True), close.sum(0, keepdims=True))
    rng = np.random.default_rng(714710712)

    def draw(data):
        m = len(data)
        weights = rng.multinomial(m, [1/m]*m, size=SAMPLES)
        return (weights @ data.reshape(m, -1)).reshape(SAMPLES, 5, 4)

    estimates = summarize(draw(main[:200]) + draw(main[200:]), draw(close))
    stats = {key: {'estimate': round(float(val[0]), 5),
                   'interval': [round(float(x), 5) for x in np.percentile(estimates[key], [2.5,97.5])]}
             for key, val in observed.items()}
    with (out/'gap_bands.csv').open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(table)
    with (out/'gap_mix.json').open('x') as f:
        json.dump(stats, f, indent=2, sort_keys=True)
        f.write('\n')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Keep assertions enabled')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path, help='Output directory of reproduce.py or extracted evidence root')
    p.add_argument('out', type=Path, help='New directory for both aggregate files')
    args = p.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    analyze(args.work, args.out)
