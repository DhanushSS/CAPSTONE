"""Cross-check all summary files and the per-check diagnostic export. Standard library only."""
import csv
from pathlib import Path
from collections import defaultdict
import sys


def verify(folder):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    def read(name):
        with (folder/(name+'.csv')).open(newline='') as f:
            return list(csv.DictReader(f))
    counts=0
    for summary,detail in [('speed','drive_scores'),('repeat','repeat_drives')]:
        index=defaultdict(list)
        def key(r):
            return r['group'],r['case'],r['method']
        for row in read(detail):
            index[key(row)].append(row)
        assert len(index)==len(read(summary))
        for r in read(summary):
            found=index[key(r)]
            assert len(found)==len({a['seed'] for a in found})==int(r['drives'])
            for col in ('faults','correct','false','other'):
                assert sum(int(a[col]) for a in found)==int(r[col])
            assert sum(int(a['false'])>0 for a in found)==int(r['drives_with_false'])
            assert sum(int(a['supported'])==0 for a in found)==int(r['unsupported_drives'])
            assert abs(float(r['recovery'])-100*int(r['correct'])/int(r['faults']))<.000051
            counts+=1
    check=read('evidence')
    assert len(check)==len({(a['seed'],a['second']) for a in check})==13669
    assert sum(int(a['baseline_flag']) for a in check)==2257
    assert sum(int(a['motion_flag']) for a in check)==2679
    for r in check:
        assert int(r['motion_flag'])>=int(r['baseline_flag'])
        if r['gap']:
            gap=max(0,int(r['motion_low'])-int(r['pair_high']),int(r['pair_low'])-int(r['motion_high']))
            assert gap==int(r['gap']) and (gap>0)==(r['status']=='disjoint')
        assert (r['status']=='disjoint')==bool(int(r['motion_flag']))
    for src in ['can','pairs','cadence','v2x','v2x_history','v2x_blend','v2x_joint']:
        for r in read(src):
            tp,tn,fp,fn=(int(r[k]) for k in ('tp','tn','fp','fn'))
            assert abs(float(r['f1'])-2*tp/(2*tp+fp+fn))<1.e-9
            assert abs(float(r['fpr'])-fp/(fp+tn))<1.e-9
            if 'scene' not in r:
                assert tp+tn+fp+fn==43444 and fp+tn==1039
            elif r['split']=='Validation' and r['method']!='review_cut':
                assert fp<=.01*(fp+tn)
            elif r['split']=='Test':
                assert tp+tn+fp+fn==(44259 if r['scene'].startswith('highway') else 406801)
            counts+=1
    selection=[r for r in read('pairs') if r['selected']=='True']
    assert len(selection)==1 and selection[0]['window']=='16' and selection[0]['peer']=='True'
    for f,v,k in [('stress','recovery','correct'),('transfer','recovery_pct','hits')]:
        for r in read(f):
            assert abs(float(r[v])-100*int(r[k])/int(r['faults']))<.000051
            counts+=1
    for r in read('can_check'):
        assert 0<=int(r['alerts'])<=int(r['total'])
        counts+=1
    print('PASS',counts,'summary rows and',len(check),'review records')


if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'results')
