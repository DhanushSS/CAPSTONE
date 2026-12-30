"""Deterministic paired replays. Only the observation and scoring harness uses simulator data."""
from pathlib import Path
import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'base'))
from replay import signals, LINKS
from score_position import options
from position import decide
from guard import compare_rules
from motion import S, U, Reading, adjudicate, first_conflict, minimum_gap, TRAVEL
BATCH = {'archive':638000,'standard':642000,'braking':644000}
PRIMARY = 'block_glitch'
CASES = ('reference_ok',PRIMARY,'near_glitch','continuous','near_coupled','split',
         'overstated','beyond','exit_plus','exit_minus','track_drift')
LIMITS = (10,20,30,50)
METHODS = ('journal','original','guard','past','both10','both20','both30','both50')
COLUMNS = ('seed','second','link','condition','truth','prior',*METHODS,'left','right','need_ticks')
METADATA = ('seed','motion_sha','input_sha','glitch_blocks','exit_seconds','peak_residual_tenths',
            'intervals_checked','deceleration_ticks','max_drop_micro')


def verify():
    if not __debug__:
        raise ValueError('Assertions must be enabled')
    for line in (ROOT/'plan.sha256').read_text().splitlines():
        digest, name = line.split('  ',1)
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest:
            raise ValueError('Check the study file '+name)


def check_motion(data):
    # Test all subintervals of length 1..50 for both cars, including warm-up tick 0.
    peak = total = braking = drop = 0
    for car in (0,1):
        e = [0]
        x = data['positions']
        v = data['speeds']
        for k in range(1,len(x)):
            e.append(e[-1]+10*(x[k][car]-x[k-1][car])-v[k][car])
            if car==0:
                dv = v[k-1][0]-v[k][0]
                braking += int(dv >= 200_000)
                drop = max(drop,dv)
            possible = e[max(0,k-50):k]
            total += len(possible)
            peak = max(peak,e[k]-min(possible),max(possible)-e[k])
    assert peak <= 10*TRAVEL and total == 117550
    return peak,total,braking,drop


def tracks(data,close):
    out = {}
    for name in ('intact','coupled'):
        build = options(data,close if name=='coupled' else [False]*24)
        kind = 'coupled' if name=='coupled' else 'persistent'
        records = [build(kind,k,k,'busy') for k in range(1,1201)]
        out[name] = tuple(Reading(o.track_x,o.local) for o in records)
    out['drift'] = tuple(Reading(None if r.x is None else r.x+200_000*k,r.speed)
                         for k,r in enumerate(out['intact'],1))
    return out


def windows(data):
    """Produce counterfactual observations and metadata. Truth never enters a rule."""
    make,close,outage = signals(data)
    history = tracks(data,close)
    # A deliberate stress intervention follows a simulated fault. The detector
    # never receives the trigger, its sign, the case name or the injected label.
    shared = [s for s,(_,y) in enumerate(data['base']['busy'],1) if y==S]
    assert len(shared)==15 and shared==list(range(shared[0],shared[0]+15))
    last = shared[-1]
    def window(sec,link,case):
        source = 'reference_ok' if case in ('exit_plus','exit_minus') else PRIMARY if case=='track_drift' else case
        x,y = make(sec,link,source)
        if case in ('exit_plus','exit_minus') and last < sec <= last+5:
            delta = 1_000_000 if case=='exit_plus' else -1_000_000
            x = [p if p.reference is None else p._replace(reference=p.reference+delta) for p in x]
        kind = 'coupled' if case=='near_coupled' else 'drift' if case=='track_drift' else 'intact'
        return x,y,kind
    return window,history,last,sum(bool(f) for f in outage)


def decisions(previous,x,y):
    if previous!=U:
        return previous,previous,previous
    journal = decide(previous,x)[1]
    if journal!=U:
        return journal,journal,journal
    rows = [dict(local=p.local,radio=p.radio,reference=p.reference,
                 track_x=p.track_x,track_y=a,packet_x=p.packet_x,packet_y=b)
            for p,(a,b) in zip(x,y,strict=True)]
    original,_,guard = compare_rules(rows)
    assert guard in (U,original)
    return journal,original,guard


def evaluate(path):
    raw = gzip.decompress(path.read_bytes())
    data = json.loads(raw)
    seed = data['seed']
    assert path.name == f'{seed}.json.gz'
    check = check_motion(data)
    window,history,last,n_glitches = windows(data)
    meta = (seed,data['motion_sha'],hashlib.sha256(raw).hexdigest(),n_glitches,
            min(5,120-last),*check)
    records = []
    cases = (PRIMARY,) if seed < BATCH['standard'] else CASES

    @lru_cache(None)
    def evidence(t,kind):
        track = history[kind]
        left = first_conflict(track,t,-1)
        right = first_conflict(track,t,1)
        return left.width if left else 0, right.width if right else 0, minimum_gap(left,right) or 0

    for sec in range(1,121):
        t = 10*sec-1  # array index zero denotes physical tick one
        for link in LINKS:
            previous = data['base'][link][sec-1][0]
            for name in cases:
                x,y,kind = window(sec,link,name)
                journal,original,guard = decisions(previous,x,y)
                left = right = need = 0
                past = guard
                both = [guard]*4
                if guard==U and original==S:
                    left,right,need = evidence(t,kind)
                    past = S if left else U
                    both = [S if left and right and max(left,right)<=limit else U for limit in LIMITS]
                    assert (not need) or need==left+right-1<=99
                    if name==PRIMARY:
                        assert all((r.x,r.speed)==(p.track_x,p.local)
                                   for p,r in zip(x,history[kind][t-7:t+1],strict=True))
                        actual,delay = adjudicate(journal,original,guard,history[kind],t,
                                                  reliable_motion=True,minimum_healthy_ticks=99)
                        assert actual==both[-1] and delay==(right if actual==S else 0)
                truth = data['base'][link][sec-1][1]
                records.append((seed,sec,link,name,truth,previous,journal,original,guard,past,
                                *both,left,right,need))
    return meta, records


def run(dest,batch,jobs):
    verify()
    first = BATCH[batch]
    source = ROOT/'data'/batch
    files = [source/f'{s}.json.gz' for s in range(first,first+300)]
    if not all(f.is_file() for f in files):
        raise ValueError('Generate the complete batch before scoring')
    dest.mkdir(parents=True,exist_ok=False)
    with (dest/'decisions.csv.gz').open('xb') as raw, gzip.GzipFile(
            filename='',mode='wb',mtime=0,fileobj=raw,compresslevel=5) as z, io.TextIOWrapper(
            z,newline='',encoding='utf8') as txt, (dest/'drives.csv').open('x',newline='') as dt:
        a = csv.writer(txt,lineterminator='\n')
        b = csv.writer(dt,lineterminator='\n')
        a.writerow(COLUMNS)
        b.writerow(METADATA)
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for i,(meta,rows) in enumerate(pool.map(evaluate,files),1):
                b.writerow(meta)
                a.writerows(rows)
                if i%50==0:
                    print('Scored',batch,i,'of 300',flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--batch',choices=tuple(BATCH)+('all',),default='all')
    parser.add_argument('--jobs',type=int,choices=range(1,13),default=5)
    args = parser.parse_args()
    for name in BATCH if args.batch=='all' else [args.batch]:
        run(args.output/name,name,args.jobs)
