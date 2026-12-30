"""Build or independently verify witnesses on the withheld correct speed claims."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from replay import ROOT, LINKS, signals, primary_decisions, verify_freeze
from witness import find_world


def validate(window, w):
    """Direct substitution. Does not call the interval solver or use truth labels."""
    assert len(window) == len(w['lags']) == 8
    v, b, x, y = (w[name] for name in ('speed','bias','x0_tenths','y'))
    assert all(type(a) is int for a in (v,b,x,y))
    assert 0 <= v and abs(b) <= 1_000_000
    for i, r in enumerate(window):
        for key in ('local','radio'):
            if r[key] is not None:
                assert abs(r[key]-v) <= 120_000
        if r['track_x'] is not None:
            assert abs(10*r['track_x'] - x - i*v) <= 15_000_000
            assert abs(r['track_y']-y) <= 1_500_000
        else:
            assert r['track_y'] is None
        lag = w['lags'][i]
        if r['reference'] is not None:
            assert lag in (0,1)
            assert abs(r['reference']-v-b) <= 200_000
            assert abs(10*r['packet_x'] - x - (i-lag)*v) <= 15_000_000
            assert abs(r['packet_y']-y) <= 1_500_000
        else:
            assert r['packet_x'] is r['packet_y'] is lag is None


def run(dest, verify_only=False):
    verify_freeze()
    tables = {}
    examples = {}
    full = {}
    path = dest/'witnesses.json.gz'
    saved = json.loads(gzip.decompress(path.read_bytes())) if verify_only else {}
    summary = json.loads((dest/'summary.json').read_text())
    for batch in ('old','new'):
        counts = {link:Counter(withheld=0, discrete=0, additional=0, no_witness=0)
                  for link in LINKS}
        current_seed = None
        with gzip.open(dest/(batch+'.csv.gz'),'rt') as f:
            reader = csv.reader(f)
            next(reader)
            for row in reader:
                if row[3] != 'block_glitch' or row[4] != 'shared' or row[6] != 'unknown':
                    continue
                if row[8] != 'shared' or row[12] != 'unknown':
                    continue
                seed, sec, link = int(row[0]),int(row[1]),row[2]
                if seed != current_seed:
                    data = json.loads(gzip.decompress((ROOT/'data'/batch/f'{seed}.json.gz').read_bytes()))
                    make, _, _ = signals(data)
                    current_seed = seed
                x,y = make(sec, link, row[3])
                assert list(primary_decisions(row[5], x, y)) == row[6:]
                window = [dict(local=p.local, radio=p.radio, track_x=p.track_x, track_y=ty,
                               packet_x=p.packet_x, packet_y=py, reference=p.reference)
                          for p,(ty,py) in zip(x,y,strict=True)]
                key = f'{seed}/{sec}/{link}'
                assert key not in full
                w = saved[key] if verify_only else find_world(window)
                full[key] = w
                c = counts[link]
                c['withheld'] += 1
                if w is None:
                    label = 'no_witness'
                else:
                    validate(window,w)
                    label = 'discrete' if w['bias'] in (-1_000_000,0,1_000_000) else 'additional'
                c[label] += 1
                examples.setdefault(batch+'/'+link+'/'+label, dict(key=key,observations=window,alternative=w))
        for link,c in counts.items():
            base = summary[batch]['conditions']['block_glitch/'+link]
            assert c['withheld'] == base['nominal_correct']-base['guarded_correct']
            assert c['withheld'] == c['discrete'] + c['additional'] + c['no_witness']
        tables[batch] = counts
        print(batch, counts, flush=True)
    if verify_only:
        assert saved == full
    else:
        raw = json.dumps(full,sort_keys=True,separators=(',',':')).encode()
        if path.exists():
            assert json.loads(gzip.decompress(path.read_bytes())) == full
        else:
            path.write_bytes(gzip.compress(raw,mtime=0))
    for file, obj in [('ambiguity.json',tables), ('examples.json',examples)]:
        result = dest/file
        if verify_only or result.exists():
            assert json.loads(result.read_text()) == obj
        else:
            result.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')
        frozen = ROOT/'results'/file
        if frozen.exists():
            assert json.loads(frozen.read_text()) == obj


if __name__ == '__main__':
    opt = argparse.ArgumentParser(description=__doc__)
    opt.add_argument('dest',type=Path,nargs='?',default=ROOT/'results')
    opt.add_argument('--verify-only',action='store_true')
    a = opt.parse_args()
    run(a.dest,a.verify_only)
