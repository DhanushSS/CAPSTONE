"""Exploratory ablation. No labels are passed to the two-sided rule."""
import argparse
import csv
import gzip
import hashlib
import itertools
import io
import json
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from experiment import ROOT, BATCH, S, U, verify
from independent_check import history
from motion import Reading,first_conflict


def one(job):
    batch,seed = job
    data = json.loads(gzip.decompress((ROOT/'data'/batch/f'{seed}.json.gz').read_bytes()))
    output=[]
    for kind in ('intact','coupled','drift') if batch!='archive' else ('intact',):
        h = [Reading(x,v) for x,v in history(data,kind)[1:]]
        for s in range(1,121):
            i = s*10-1
            l,r = first_conflict(h,i,-1),first_conflict(h,i,1)
            output.append((seed,s,kind,l.width if l else 0,r.width if r else 0))
    return output


def run(dest,batch,pool):
    a=dest/batch
    cases=defaultdict(Counter)
    with gzip.open(a/'decisions.csv.gz','rt') as src, (a/'radii.csv.gz').open('wb') as raw, gzip.GzipFile(
            filename='',mode='wb',mtime=0,fileobj=raw) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as stream:
        w=csv.writer(stream,lineterminator='\n')
        w.writerow(('seed','second','track','left','right'))
        r=csv.reader(src)
        next(r)
        groups=itertools.groupby(r,key=lambda p:int(p[0]))
        start=BATCH[batch]
        for records,(seed,rows) in zip(pool.map(one,[(batch,s) for s in range(start,start+300)]),groups,strict=True):
            assert seed==records[0][0]
            w.writerows(records)
            evidence={(sec,kind):(l,r) for _,sec,kind,l,r in records}
            for row in rows:
                _,sec,link,case,y,base,j,o,g,p,_,_,_,planned=row[:14]
                if j!=U:
                    continue
                kind='coupled' if case=='near_coupled' else 'drift' if case=='track_drift' else 'intact'
                l,r=evidence[int(sec),kind]
                motion=bool(l and r)
                union=motion or g==S
                if o==S and g==U:
                    assert (l,r)==tuple(map(int,row[14:16]))
                assert (planned==S)==(g==S or (o==S and motion))
                scores=cases[case+'/'+link]
                scores['eligible']+=1
                suffix='_correct' if y==S else '_wrong'
                for name,value in [('motion',motion),('planned',planned==S),('union',union)]:
                    scores[name+suffix]+=int(value)
    baseline=json.loads((a/'summary.json').read_text())['comparisons']
    assert set(cases)==set(baseline)
    for name,x in cases.items():
        for kind in ('correct','wrong'):
            assert x['planned_'+kind]==baseline[name]['methods']['both50'][kind]
    value=json.dumps(cases,sort_keys=True,indent=2)+'\n'
    f=a/'controls.json'
    if f.exists():
        assert f.read_text()==value
    else:
        f.write_text(value)
    print(batch,cases['block_glitch/busy'],flush=True)


if __name__=='__main__':
    verify()
    a=argparse.ArgumentParser()
    a.add_argument('folder',nargs='?',type=type(ROOT),default=ROOT/'results')
    a.add_argument('--jobs',type=int,default=5)
    opts=a.parse_args()
    with ProcessPoolExecutor(max_workers=opts.jobs) as workers:
        for b in BATCH:
            run(opts.folder,b,workers)
