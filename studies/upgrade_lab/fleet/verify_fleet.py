"""Verify aggregate file identities, limits, and baseline comparisons."""
import csv
from pathlib import Path
from collections import defaultdict
import sys

ROOT=Path(__file__).resolve().parent

def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def verify(folder=ROOT):
    if not __debug__:
        raise RuntimeError('Enable assertions')
    base={(r['split'],r['scene'],float(r['jitter_m']),float(r['channel_noise']),r['seed']):r
          for r in read(ROOT.parent/'results/v2x_joint.csv') if r['method']=='joint_spread'}
    counts=0
    for name,policies,n in [('fleet',('matched','calibrated'),440),('guarded',('guard','balanced'),352)]:
        rows=read(folder/(name+'.csv'))
        assert len(rows)==n
        cases=set()
        seen=defaultdict(set)
        selections=defaultdict(set)
        for r in rows:
            counts+=1
            bkey=r['split'],r['scene'],float(r['position_error_m']),float(r['channel_error']),r['seed']
            b=base[bkey]
            assert bkey+(r['delay_ms'],r['rule'],r['policy']) not in cases
            cases.add(bkey+(r['delay_ms'],r['rule'],r['policy']))
            key=r['policy'],r['rule'],r['delay_ms']
            seen[key].add(bkey)
            assert r['policy'] in policies and int(r['delay_ms']) in (200,1000)
            tp,fp,tn,fn=[int(r[c]) for c in ('tp','fp','tn','fn')]
            assert min(tp,fp,tn,fn)>=0 and tp+fn==int(b['tp'])+int(b['fn']) and fp+tn==int(b['fp'])+int(b['tn'])
            assert abs(float(r['f1'])-2*tp/(2*tp+fp+fn))<1e-10
            assert abs(float(r['fpr'])-fp/(fp+tn))<1e-10 and 0<=float(r['weighted_f1'])<=1
            if r['split']=='Validation' and r['policy']!='matched':
                assert float(r['fpr'])<=.01
            if name=='fleet':
                assert int(r['alias_collisions'])==0
                assert float(r['base_cut'])==float(b['cutoff'])
                selections[key].add(r['extra_cut'])
                for unit in ('tp','fp'):
                    assert int(r[unit])==int(b[unit])+int(r['additional_'+unit])
                    if r['rule']=='immediate':assert int(r[unit])==int(b[unit])
            else:
                assert float(r['report_cut'])==float(b['cutoff'])
                selections[key].add((r['regular_cut'],r['context_cut']))
                assert float(r['context_cut'])<=float(r['report_cut'])<=float(r['regular_cut'])
                for unit in ('tp','fp'):
                    assert int(r[unit])==int(b[unit])+int(r['gained_'+unit])-int(r['lost_'+unit])
                    if r['policy']=='guard':assert int(r['lost_'+unit])==0
        assert all(len(v)==22 for v in seen.values())
        assert all(len(v)==1 for v in selections.values())
    print('PASS',counts,'aggregate rows across 10 validation and 12 test conditions')

if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)
