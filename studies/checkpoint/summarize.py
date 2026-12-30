"""Recount outcomes and paired gains. One resampling unit is a complete drive."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import random
import csv
import math
import gzip
import json
import itertools
from benchmark import BATCH,ROOT,CASES,MAIN,METHODS,COLUMNS,LINKS,verify,read_drive

PREV=('guard','two_sides','bounded','prefix')
ORDER=('earlier',*METHODS)


def percentile(seq,x):
    values=sorted(seq)
    i=(len(seq)-1)*x
    a=math.floor(i)
    return round(values[a]+(values[math.ceil(i)]-values[a])*(i-a),4)


def paired(values):
    r=random.Random(648300)
    samples=[[] for _ in PREV]
    for i in range(5000):
        draw=r.choices(values,k=len(values))
        for key,items in enumerate(zip(*draw,strict=True)):
            samples[key].append(sum(items))
    return {k:dict(low=percentile(s,.025),high=percentile(s,.975),
                   drive_wins=sum(row[j]>0 for row in values),drive_losses=sum(row[j]<0 for row in values))
            for j,(k,s) in enumerate(zip(PREV,samples,strict=True))}


def summarize(folder,batch,known):
    path=folder/batch
    first,n=BATCH[batch]
    with (path/'drives.csv').open() as f:
        meta=list(csv.DictReader(f))
    assert len(meta)==n
    for i,v in enumerate(meta):
        assert int(v['seed'])==i+first
        data,sha=read_drive(ROOT/'data'/batch,first+i)
        assert v['input_sha']==sha and data['motion_sha']==v['motion_sha'] and v['motion_sha'] not in known
        assert int(v['max_speed_step'])<=450001 and int(v['peak_mismatch_tenths'])<=1200000
        known.add(v['motion_sha'])
    totals={k:sum(int(v[k]) for v in meta) for k in ['stopped_ticks','offset_blocks','swapped_blocks',
             'checked_intervals','positions_checked','calibration_checks']}
    totals.update(drives=n,peak_mismatch_tenths=max(int(v['peak_mismatch_tenths']) for v in meta),
                  max_speed_step=max(int(v['max_speed_step']) for v in meta))
    stats=defaultdict(Counter)
    drive_gains=defaultdict(list)
    durations=defaultdict(Counter)
    examples={}
    with gzip.open(path/'decisions.csv.gz','rt') as f:
        r=csv.reader(f)
        assert tuple(next(r))==COLUMNS
        for seed in range(first,first+n):
            seen=set()
            bylink={link:[0]*len(PREV) for link in LINKS}
            same={}
            for _ in range(240*len(CASES)):
                row=next(r)
                key0,sec0,link,case,y,initial,j,fs,vs,l,ra,lo,hi,bl,bh,ps,pl,ph=row[:18]
                sec=int(sec0)
                assert key0==str(seed) and case in CASES and link in LINKS and 1<=sec<=120
                assert (link,sec,case) not in seen
                seen.add((link,sec,case))
                assert same.setdefault((link,sec),(y,initial,j,l,ra))==(y,initial,j,l,ra)
                assert initial=='unknown' or j==initial
                key=case+'/'+link
                t=stats[key]
                t['n']+=1
                t['inherited']+=int(j!='unknown')
                t['inherited_wrong']+=int(j!='unknown' and j!=y)
                t['no_radio']+=int(j=='unknown' and not ra)
                t['no_local']+=int(j=='unknown' and not l)
                values=[int(x) for x in row[18:]]
                assert len(values)==len(METHODS) and all(x in (0,1) for x in values)
                if j!='unknown':
                    assert not any(values)
                    continue
                flags=dict(zip(METHODS,values,strict=True))
                c=flags['calibrated']
                assert flags['guard']<=flags['two_sides']<=flags['nominal']
                assert flags['veto']<=c<=flags['optional_radio']
                assert not c or (fs=='ok' and l and ra)
                assert not flags['prefix'] or (ps=='ok' and l and ra)
                t['ref_'+fs]+=1
                t['veto_'+vs]+=1
                t['shared_eligible']+=int(y=='shared')
                t['both_visible']+=int(bool(l and ra))
                suffix='correct' if y=='shared' else 'wrong'
                for method,value in flags.items():
                    if value:
                        t[method+'_'+suffix]+=1
                if y=='shared':
                    for method in PREV:
                        t['new_vs_'+method]+=int(c and not flags[method])
                        t['lost_vs_'+method]+=int(flags[method] and not c)
                    if case==MAIN:
                        for z,m in enumerate(PREV):
                            bylink[link][z]+=c-flags[m]
                if c:
                    durations[key][(-sec)%5]+=1
                if link=='busy' and ((case==MAIN and c and not flags['two_sides']) or (c and y!='shared')):
                    examples.setdefault(case,dict(zip(COLUMNS,row,strict=True)))
            for link in LINKS:
                drive_gains[link].append(bylink[link])
        assert next(r,None) is None
    result=dict(meta=totals,examples=examples,comparisons={})
    assert len(stats)==len(CASES)*len(LINKS)
    for key,t in sorted(stats.items()):
        assert t['n']==n*120
        acc={}
        for method in ORDER:
            yes=t[method+'_correct']
            no=t[method+'_wrong']
            ans=t['inherited']+yes+no
            acc[method]=dict(correct=yes,wrong=no,answers=ans,all_errors=t['inherited_wrong']+no,
                      coverage=round(100*ans/t['n'],5),withheld=t['n']-ans,
                      shared_pct=round(100*yes/t['shared_eligible'],5) if t['shared_eligible'] else None)
        delays=durations[key]
        delay=[delays[z] for z in range(5)]
        if sum(delay):
            mean=round(sum(i*x for i,x in enumerate(delay))/sum(delay),4)
            median=percentile(list(delays.elements()),.50)
        else:
            mean=median=None
        cross={m:dict(gained=t['new_vs_'+m],lost=t['lost_vs_'+m],net=t['new_vs_'+m]-t['lost_vs_'+m]) for m in PREV}
        for m,c in cross.items():
            assert c['net']==acc['calibrated']['correct']-acc[m]['correct']
        out=dict(n=t['n'],shared=t['shared_eligible'],eligible=t['n']-t['inherited'],both_visible=t['both_visible'],
                 methods=acc,crossovers=cross,delay=delay,mean_wait=mean,median_wait=median,
                 reference_states={k[4:]:v for k,v in t.items() if k.startswith('ref_')},
                 veto_states={k[5:]:v for k,v in t.items() if k.startswith('veto_') and k not in ('veto_correct','veto_wrong')})
        if key.startswith(MAIN+'/'):
            link=key.split('/')[1]
            out['paired']=paired(drive_gains[link])
            for m,seq in zip(PREV,zip(*drive_gains[link],strict=True),strict=True):
                assert sum(seq)==cross[m]['net']
        result['comparisons'][key]=out
    return result


def main():
    verify()
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('folder',type=Path)
    arg.add_argument('--batch',choices=['all',*BATCH],default='all')
    a=arg.parse_args()
    with (ROOT/'previous'/'known.csv').open() as f:
        known={line.strip().split(',')[1] for line in f}
    with (a.folder/'timing'/'inputs.csv').open() as f:
        known.update(x['motion_sha'] for x in csv.DictReader(f))
    assert len(known)==1000
    for batch in BATCH if a.batch=='all' else [a.batch]:
        res=summarize(a.folder,batch,known)
        main=res['comparisons'][MAIN+'/busy']
        print(batch,main,flush=True)
        with (a.folder/batch/'summary.json').open('x') as out:
            out.write(json.dumps(res,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main()
