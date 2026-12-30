"""Verify the original archive, assess the candidate rule, and resample whole drives."""
from pathlib import Path
import csv
import gzip
import hashlib
import json
import random
import sys
import math
from collections import Counter, defaultdict
from replay import ROOT, STARTS, HEADER, CASES, LINKS, verify_freeze, fixtures

UNKNOWN = 'unknown'
SHARED = 'shared'
METHODS = ('nominal', 'wide', 'guarded')
FIELDS = ('n','prior_answers','prior_errors','journal_additions','journal_errors',
          'eligible','eligible_shared','peer_shared','peer_unknown','peer_mismatches',
          'nominal_correct','nominal_wrong','wide_correct','wide_wrong',
          'guarded_correct','guarded_wrong')


def record(counter, truth, prior, journal, nominal, peer, wide, guarded):
    counter['n'] += 1
    if prior != UNKNOWN:
        assert prior == journal
        counter['prior_answers'] += 1
        counter['prior_errors'] += int(prior != truth)
    elif journal != UNKNOWN:
        assert journal == 'outage'
        counter['journal_additions'] += 1
        counter['journal_errors'] += int(journal != truth)
    if journal != UNKNOWN:
        assert peer == '' and journal == nominal == wide == guarded
        return
    assert peer in (UNKNOWN, SHARED)
    counter['eligible'] += 1
    counter['eligible_shared'] += int(truth == SHARED)
    counter['peer_'+peer] += 1
    counter['peer_mismatches'] += int(peer != nominal)
    assert nominal in (UNKNOWN, SHARED)
    assert guarded in (UNKNOWN, nominal) and wide in (UNKNOWN, guarded)
    for name, label in zip(METHODS, (nominal, wide, guarded)):
        if label == SHARED:
            counter[name+('_correct' if label == truth else '_wrong')] += 1


def distribution(sample):
    # Linear interpolation between adjacent sorted samples.
    x = sorted(sample)
    def q(p):
        at = (len(x)-1)*p
        lo, hi = math.floor(at), math.ceil(at)
        return round(x[lo] + (at-lo)*(x[hi]-x[lo]), 2)
    return [q(.025), q(.975)]


def intervals(pairs):
    data = []
    for c in pairs:
        data.append((c['nominal_wrong']-c['guarded_wrong'],
                     c['nominal_correct']-c['guarded_correct'],
                     c['guarded_correct']-c['wide_correct']))
    assert len(data) == 300
    g = random.Random(638300)
    columns = [[], [], []]
    for _ in range(5000):
        group = g.choices(data, k=len(data))
        for target, values in zip(columns, zip(*group)):
            target.append(sum(values))
    labels = ['errors_avoided', 'correct_withheld', 'correct_recovered_vs_wide']
    return {k: {'estimate':sum(values), 'interval':distribution(col)}
            for k, values, col in zip(labels, zip(*data), columns)}


def audit(destination):
    verify_freeze()
    sample = fixtures()
    scores, motions = {'samples':sample}, set()
    all_rows, wrong = 0, []
    with gzip.open(ROOT/'archive'/'decisions.csv.gz', 'rt') as original:
        source = csv.reader(original)
        assert tuple(next(source)) == HEADER[:10]
        for batch, start in STARTS.items():
            with (destination/(batch+'_drives.csv')).open() as index:
                drives = list(csv.DictReader(index))
            assert len(drives) == 300
            checks = defaultdict(Counter)
            affected = defaultdict(Counter)
            bootstrap = defaultdict(list)
            for n, r in enumerate(drives):
                assert int(r['seed']) == start+n
                assert r['motion_hash'] not in motions
                motions.add(r['motion_hash'])
                mask = r['block_mask']
                assert len(mask) == 24 and set(mask) <= set('.+-')
                assert 24-mask.count('.') == int(r['glitch_blocks'])
                raw = gzip.decompress((ROOT/'data'/batch/(r['seed']+'.json.gz')).read_bytes())
                assert hashlib.sha256(raw).hexdigest() == r['input_hash']
            with gzip.open(destination/(batch+'.csv.gz'),'rt') as saved:
                reader = csv.reader(saved)
                assert tuple(next(reader)) == HEADER
                for drive in drives:
                    per_drive = {link:Counter() for link in LINKS}
                    for sec in range(1,121):
                        same_truth = None
                        for link in LINKS:
                            same_controls = None
                            for name in CASES[batch]:
                                row = next(reader)
                                assert row[:4] == [drive['seed'],str(sec),link,name]
                                if batch == 'old':
                                    assert row[:10] == next(source)
                                truth, prior, journal, single, nominal, three, peer, wide, guard = row[4:]
                                if same_truth is None:
                                    same_truth = truth
                                assert truth == same_truth
                                if same_controls is None:
                                    same_controls = (prior,journal)
                                assert (prior,journal) == same_controls
                                if peer and peer != nominal:
                                    wrong.append(row[:4])
                                key = name+'/'+link
                                args = (truth, prior, journal, nominal, peer, wide, guard)
                                record(checks[key], *args)
                                if name == 'block_glitch':
                                    record(per_drive[link], *args)
                                    if drive['block_mask'][(sec-1)//5] != '.':
                                        record(affected[link], *args)
                                all_rows += 1
                    for link in LINKS:
                        bootstrap[link].append(per_drive[link])
                assert next(reader, None) is None
            stats = dict(n_drives=len(drives), n_unique_checkpoints=120*len(drives),
                         glitch_blocks=sum(int(r['glitch_blocks']) for r in drives),
                         affected_drives=sum(int(r['glitch_blocks'])>0 for r in drives),
                         targeted_blocks=sum(int(r['selected_blocks']) for r in drives),
                         overlap_blocks=sum(int(r['both_blocks']) for r in drives),
                         paired_rows=sum(c['n'] for c in checks.values()),
                         peer_calls=sum(c['eligible'] for c in checks.values()),
                         peer_shared=sum(c['peer_shared'] for c in checks.values()),
                         peer_mismatches=sum(c['peer_mismatches'] for c in checks.values()))
            assert all(c['n']==36000 for c in checks.values())
            assert all(affected[link]['n'] == 5*stats['glitch_blocks'] for link in LINKS)
            assert stats['paired_rows'] == len(CASES[batch])*72000
            def complete(counter):
                return {k:counter[k] for k in FIELDS}
            scores[batch] = dict(stats=stats, conditions={k:complete(v) for k,v in checks.items()},
                                 affected_only={link:complete(c) for link,c in affected.items()},
                                 block_contrasts={link:intervals(bootstrap[link]) for link in LINKS})
            print(batch, stats, flush=True)
        assert next(source, None) is None
    assert all_rows == 1_368_000 and len(motions) == 600
    scores['first_mismatches'] = wrong[:10]
    return scores


def main():
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    dest = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'results'
    scores = audit(dest)
    summary = json.dumps(scores, sort_keys=True, indent=2)+'\n'
    tables = ['batch,condition,link,' + ','.join(FIELDS)]
    for batch in STARTS:
        for key,c in sorted(scores[batch]['conditions'].items()):
            tables.append(','.join([batch,*key.split('/'),*[str(c[k]) for k in FIELDS]]))
    for name, record_text in [('summary.json',summary),('counts.csv','\n'.join(tables)+'\n')]:
        target = dest/name
        if target.exists():
            assert target.read_text() == record_text
        else:
            target.write_text(record_text)
        frozen = ROOT/'results'/name
        if frozen.exists():
            assert frozen.read_text() == record_text
    print('Verified 576,000 archived rows and 792,000 additional paired rows.')
    if scores['first_mismatches'] or scores['samples']['different']:
        raise SystemExit('Differences recorded in summary.json')


if __name__ == '__main__':
    main()
