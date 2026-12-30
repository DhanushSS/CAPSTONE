"""Replay all observation-only rules on fixed synthetic drives. Python 3.12, standard library."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'original'))
from score_position import rand, streams, options
from position import decide
from exclude import classify, SPACE
from review_check import ALL, LINKS, alternative
from gemini_rule import diagnose
from guard import compare_rules

NEW = ALL + ('near_glitch', 'continuous', 'beyond')
CASES = {'old': ALL, 'new': NEW}
STARTS = {'old': 630000, 'new': 638000}
HEADER = ('seed', 'second', 'link', 'condition', 'truth', 'review', 'journal',
          'single', 'one_of_three', 'all_three', 'peer', 'wide', 'guarded')
META = ('seed', 'motion_hash', 'input_hash', 'selected_blocks', 'glitch_blocks',
        'affected_seconds', 'both_blocks', 'block_mask')
U = 'unknown'


def verify_freeze():
    if not __debug__:
        raise RuntimeError('Run without -O')
    for line in (ROOT/'frozen.sha256').read_text().splitlines():
        fingerprint, name = line.split('  ', 1)
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != fingerprint:
            raise ValueError('Unexpected file change in ' + name)


def fixtures():
    example = json.loads((ROOT/'fixtures.json').read_text())
    actual = {k: diagnose(v) for k, v in example.items()}
    assert actual == json.loads((ROOT/'probe_predictions.json').read_text())
    key = json.loads((ROOT/'key.json').read_text())
    assert set(actual) == set(key)
    return {'total':len(key), 'different':[k for k in key if actual[k] != key[k]],
            'shared':sum(v == 'shared' for v in actual.values())}


def signals(data):
    seed = data['seed']
    close = [abs(a-b) <= 6_000_000 for a, b in data['positions'][1::50]]
    blocks = [v < .01 for v in streams(seed)[3]]
    builders = [options(data, p) for p in ([False]*24, blocks, close)]
    def vector(tag, bound):
        g = rand(seed, tag)
        return [g.randint(-bound, bound) for _ in range(1201)]
    def faults(tag, n):
        g = rand(seed, tag)
        return [g.choice((-1_000_000, 1_000_000)) if g.random() < .01 else 0 for _ in range(n)]
    track = vector('lat-track', 1_500_000)
    packet = vector('lat-packet', 1_500_000)
    outage = faults('review-block-glitch', 24)
    transient = faults('review-slot-glitch', 1201)
    jitter = vector('guard-continuous', 1_000_000)
    assert len(close) == len(outage) == len(blocks) == 24

    def make(sec, link, name):
        t = sec*10
        block = (sec-1)//5
        coupled = name == 'near_coupled'
        split = name == 'split'
        height = 2_800_000 if name == 'overstated' else SPACE
        kind = 'coupled' if coupled else 'split' if split else 'persistent'
        index = 1 if name == 'blocks' else 2 if name in (
            'near_target', 'near_coupled', 'split', 'overstated', 'near_glitch') else 0
        wrong = (False, blocks[block], close[block])[index]
        build = builders[index]
        x, y = [], []
        for k in range(t-7, t+1):
            obs = build(kind, k, t, link)
            delta = 0
            if name in ('block_glitch', 'near_glitch'):
                delta = outage[block]
            elif name == 'isolated_glitch':
                delta = transient[k]
            elif name == 'continuous':
                delta = jitter[k]
            elif name == 'beyond':
                delta = 3*outage[block]//2
            if obs.reference is not None and delta:
                obs = obs._replace(reference=obs.reference+delta)
            x.append(obs)
            y.append((track[k] + height*int(wrong and coupled) if obs.track_x is not None else None,
                      packet[k] + height*int(wrong and not split) if obs.packet_x is not None else None))
        return x, y
    return make, close, outage


def primary_decisions(review, x, y):
    """Inputs include only the earlier answer, journal symbols and visible observations."""
    journal = decide(review, x)[1]
    if journal != U:
        return journal, journal, journal, journal, '', journal, journal
    rows = [dict(local=p.local, radio=p.radio, reference=p.reference, track_x=p.track_x,
                 track_y=ty, packet_x=p.packet_x, packet_y=py) for p, (ty, py) in zip(x, y, strict=True)]
    peer = diagnose(rows)
    nominal, wide, guard = compare_rules(rows)
    single = alternative(journal, x, y)
    _, original, three = classify(journal, x, y, SPACE)
    assert nominal == original
    assert (wide == U or wide == guard) and (guard == U or guard == original)
    return journal, single, original, three, peer, wide, guard


def evaluate(job):
    batch, seed, fingerprint = job
    raw = gzip.decompress((ROOT/'data'/batch/f'{seed}.json.gz').read_bytes())
    digest = hashlib.sha256(raw).hexdigest()
    if fingerprint:
        assert digest == fingerprint
    data = json.loads(raw)
    assert data['seed'] == seed and data['pair'] == 'parallel'
    make, close, outage = signals(data)
    mask = ''.join('+' if v > 0 else '-' if v < 0 else '.' for v in outage)
    total = sum(bool(z) for z in outage)
    both = sum(bool(z) and c for c, z in zip(close, outage, strict=True))
    metadata = (seed, data['motion_sha'], digest, sum(close), total, total*5, both, mask)
    records = []
    for sec in range(1, 121):
        for link in LINKS:
            review = data['base'][link][sec-1][0]
            for name in CASES[batch]:
                x, lat = make(sec, link, name)
                answers = primary_decisions(review, x, lat)
                truth = data['base'][link][sec-1][1]
                records.append((seed, sec, link, name, truth, review, *answers))
    return metadata, records


def run(dest, jobs):
    verify_freeze()
    print('Selected samples', fixtures(), flush=True)
    dest.mkdir(parents=True, exist_ok=False)
    with (ROOT/'archive'/'drives.csv').open() as f:
        old = {int(r['seed']):r['input_hash'] for r in csv.DictReader(f)}
    assert set(old) == set(range(630000, 630300))
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for batch, start in STARTS.items():
            todo = [(batch, s, old.get(s)) for s in range(start, start+300)]
            with (dest/(batch+'.csv.gz')).open('xb') as raw, gzip.GzipFile(
                filename='', fileobj=raw, mode='wb', mtime=0, compresslevel=4) as z, io.TextIOWrapper(
                z, newline='', encoding='utf8') as f, (dest/(batch+'_drives.csv')).open('x', newline='') as m:
                out = csv.writer(f, lineterminator='\n')
                idx = csv.writer(m, lineterminator='\n')
                out.writerow(HEADER)
                idx.writerow(META)
                for j, (meta, records) in enumerate(pool.map(evaluate, todo), 1):
                    idx.writerow(meta)
                    out.writerows(records)
                    if j % 50 == 0:
                        print('Replayed', batch, j, 'of 300', flush=True)
    print('Done. Run audit.py with the output folder to compare every row.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path, help='New directory for regenerated decisions')
    parser.add_argument('--jobs', type=int, choices=range(1, 13), default=4)
    args = parser.parse_args()
    run(args.dest, args.jobs)
