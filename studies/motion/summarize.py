"""Read decision logs, check paired denominators and score whole-drive contrasts."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import math
import random
from experiment import BATCH, CASES, COLUMNS, LINKS, METHODS, PRIMARY, ROOT, verify, U,S

def quantile(a,p):
    x = sorted(a)
    z = (len(x)-1)*p
    i = math.floor(z)
    return round(x[i]+(z-i)*(x[math.ceil(z)]-x[i]),4)


def intervals(pairs):
    assert len(pairs)==300
    g = random.Random(642300)
    gain,loss,rate = [],[],[]
    for _ in range(5000):
        a,b,c = map(sum,zip(*g.choices(pairs,k=len(pairs))))
        gain.append(a)
        loss.append(b)
        if c:
            rate.append(100*a/c)
    def ci(xs):
        return [quantile(xs,.025),quantile(xs,.975)]
    return dict(correct_gain=ci(gain),wrong_gain=ci(loss),recovered_percent=ci(rate))


def archived():
    with gzip.open(ROOT/'reference/new.csv.gz','rt') as f:
        rows = csv.reader(f)
        next(rows)
        for r in rows:
            if r[3]==PRIMARY:
                yield r


def summary(folder,batch):
    index = list(csv.DictReader((folder/'drives.csv').open()))
    assert len(index)==300==len({r['motion_sha'] for r in index})
    assert max(int(m['peak_residual_tenths']) for m in index)<=1_200_000
    assert all(int(m['intervals_checked'])==117550 for m in index)
    if batch=='archive':
        prev = archived()
        alt = json.loads(gzip.decompress((ROOT/'reference/witnesses.json.gz').read_bytes()))
        known = list(csv.DictReader((ROOT/'reference/new_drives.csv').open()))
        assert all(m['input_sha']==n['input_hash'] for m,n in zip(index,known,strict=True))
    cases = (PRIMARY,) if batch=='archive' else CASES
    tab = defaultdict(Counter)
    delays = defaultdict(list)
    groups = defaultdict(list)
    alternatives = defaultdict(Counter)
    gap = defaultdict(list)
    total = 0
    with gzip.open(folder/'decisions.csv.gz','rt') as stream:
        rows = csv.reader(stream)
        assert tuple(next(rows))==COLUMNS
        for i,m in enumerate(index):
            seed = m['seed']
            assert int(seed)==BATCH[batch]+i
            raw = gzip.decompress((ROOT/'data'/batch/(seed+'.json.gz')).read_bytes())
            assert hashlib.sha256(raw).hexdigest()==m['input_sha']
            by_link = {l:[0,0,0] for l in LINKS}
            for sec in range(1,121):
                truth = None
                for link in LINKS:
                    prior = None
                    for case in cases:
                        row = next(rows)
                        total += 1
                        assert row[:4]==[seed,str(sec),link,case]
                        if batch=='archive':
                            old = next(prev)
                            assert old[:7]==row[:7] and old[8]==row[7] and old[-1]==row[8]
                        y,b,j,o,g,p,c1,c2,c3,c5 = row[4:14]
                        left,right,need = map(int,row[14:])
                        if truth is None:
                            truth = y
                        if prior is None:
                            prior = (b,j)
                        assert truth==y and prior==(b,j)
                        if b!=U:
                            assert j==b
                        if j!=U:
                            assert set(row[6:14])=={j}
                        else:
                            assert o in (S,U) and g in (U,o)
                        assert 0<=left<=min(sec*10-1,50) and 0<=right<=min(1200-sec*10,50)
                        if not (g==U and o==S):
                            assert left==right==need==0
                        assert need==(left+right-1 if left and right else 0)
                        assert p==(S if left else g)
                        assert c1==(S if need and max(left,right)<=10 else g)
                        assert c2==(S if need and max(left,right)<=20 else g)
                        assert c3==(S if need and max(left,right)<=30 else g)
                        assert c5==(S if need else g)
                        key = case+'/'+link
                        c = tab[key]
                        c['n']+=1
                        if j!=U:
                            c['prior_answers']+=1
                            c['prior_wrong']+=int(j!=y)
                            c['journal_only']+=int(j!=b)
                            continue
                        c['eligible_shared']+=int(y==S)
                        if o==U:
                            continue
                        suffix = '_correct' if y==S else '_wrong'
                        for method,label in zip(METHODS[1:],row[7:14]):
                            if label==S:
                                c[method+suffix]+=1
                        if g==U:
                            if need:
                                delays[key].append(right)
                                gap[key].append(need)
                            if y==S and not need:
                                c['no_left']+=int(not left)
                                c['no_right']+=int(not right)
                                c['neither']+=int(not left and not right)
                            if case==PRIMARY:
                                if y==S:
                                    by_link[link][0]+=int(bool(need))
                                    by_link[link][2]+=1
                                    if batch=='archive':
                                        w = alt[f'{seed}/{sec}/{link}']
                                        group = 'unresolved' if w is None else 'discrete' if w['bias'] in (-1000000,0,1000000) else 'other'
                                        alternatives[link][group]+=1
                                        alternatives[link][group+'_recovered']+=int(bool(need))
                                else:
                                    by_link[link][1]+=int(bool(need))
            for link,pair in by_link.items():
                groups[link].append(pair)
        assert next(rows,None) is None
        if batch=='archive':
            assert next(prev,None) is None
    assert len(tab)==2*len(cases) and total==len(cases)*72000
    summaries = {}
    for key,c in tab.items():
        assert c['n']==36000
        measures = {}
        for method in METHODS:
            yes,no = c[method+'_correct'], c[method+'_wrong']
            ans = c['prior_answers']+yes+no
            measures[method] = dict(correct=yes,wrong=no,answers=ans,all_errors=c['prior_wrong']+no,
                                   coverage_pct=round(100*ans/c['n'],4))
        gain = c['both50_correct']-c['guard_correct']
        withheld = c['original_correct']-c['guard_correct']
        assert gain<=withheld
        assert withheld-gain==c['no_left']+c['no_right']-c['neither']
        d = delays[key]
        assert len(d)==gain+c['both50_wrong']-c['guard_wrong']
        timing = dict(histogram=[d.count(t) for t in range(1,51)],
                      median_ticks=quantile(d,.5) if d else None,
                      p90_ticks=quantile(d,.9) if d else None,
                      mean_ticks=round(sum(d)/len(d),4) if d else None,
                      max_required_gap=max(gap[key],default=0),
                      promotions_by_gap={str(k):sum(n<=k for n in gap[key]) for k in (10,20,30,50,75,99)})
        summaries[key] = dict(n=c['n'],shared_eligible=c['eligible_shared'],journal_only=c['journal_only'],
                              methods=measures,gain=gain,withheld=withheld,
                              recovered_pct=round(100*gain/withheld,4) if withheld else None,
                              times=timing,missing_left=c['no_left'],missing_right=c['no_right'],
                              missing_both=c['neither'])
        if key.startswith(PRIMARY+'/'):
            link = key.split('/')[-1]
            assert sum(x[0] for x in groups[link])==gain and sum(x[2] for x in groups[link])==withheld
            summaries[key]['ci']=intervals(groups[link])
            summaries[key]['drives_gained']=sum(x[0]>0 for x in groups[link])
    meta = dict(drives=len(index),paired_rows=total,all_intervals=sum(int(m['intervals_checked']) for m in index),
                max_discrepancy_tenths=max(int(m['peak_residual_tenths']) for m in index),
                affected_blocks=sum(int(m['glitch_blocks']) for m in index),
                affected_drives=sum(int(m['glitch_blocks'])>0 for m in index),
                exit_seconds=sum(int(m['exit_seconds']) for m in index),
                braking_ticks=sum(int(m['deceleration_ticks']) for m in index),
                peak_deceleration=max(int(m['max_drop_micro']) for m in index)/100000)
    return dict(meta=meta,comparisons=summaries,ambiguity=alternatives)


def main():
    verify()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,nargs='?',default=ROOT/'results')
    parser.add_argument('--batch',choices=tuple(BATCH)+('all',),default='all')
    args = parser.parse_args()
    fingerprints=set()
    for batch in BATCH if args.batch=='all' else (args.batch,):
        folder = args.folder/batch
        s=summary(folder,batch)
        print(batch,s['meta'],flush=True)
        for r in csv.DictReader((folder/'drives.csv').open()):
            assert r['motion_sha'] not in fingerprints
            fingerprints.add(r['motion_sha'])
        value=json.dumps(s,indent=2,sort_keys=True)+'\n'
        saved = folder/'summary.json'
        if saved.exists():
            assert saved.read_text()==value
        else:
            saved.write_text(value)
        reference = ROOT/'results'/batch/'summary.json'
        if reference.is_file():
            assert reference.read_text()==value
        a = s['comparisons'][PRIMARY+'/busy']
        print('Busy shared additions',[(k,v['correct'],v['wrong']) for k,v in a['methods'].items()],flush=True)
        print('Recovered',a['gain'],'of',a['withheld'],'correct calls.',flush=True)


if __name__=='__main__':
    main()
