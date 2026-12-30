"""Summaries with 2,000 paired resamples of whole drives within each stratum."""
from pathlib import Path
import sys,csv,gzip,json
import numpy as np
from score_position import FIELDS,CASES,LINKS,STRATA,METHODS
LABELS=('unknown','normal','local','external','dual','cadence','outage','shared')
I={k:i for i,k in enumerate(LABELS)}
def read(d):
    items=list(csv.DictReader((d/'drives.csv').open()))
    n=len(items)//4
    assert len(items)==n*4==len(set(p['motion_hash'] for p in items))
    cube=np.empty((len(items),120,2,len(CASES),7),dtype=np.uint8)
    with gzip.open(d/'decisions.csv.gz','rt') as f:
        r=csv.reader(f);assert next(r)==FIELDS
        for j,item in enumerate(items):
            road,pair,start=STRATA[j//n]
            seed=str(start+j%n)
            assert [item[k] for k in ('road','spacing','seed')]==[road,pair,seed]
            for t in range(120):
                for l,link in enumerate(LINKS):
                    base=[road,pair,seed,str(t+1),link]
                    for c,case in enumerate(CASES):
                        row=next(r)
                        assert row[:6]==base+[case] and len(row)==len(FIELDS)
                        cube[j,t,l,c]=[I[x] for x in row[6:]]
        assert next(r,None) is None
    assert np.all(cube[...,0]==cube[:,:,0:1,0:1,0])
    assert np.all(cube[...,1]==cube[:,:,:,0:1,1])
    assert np.all((cube[...,1:2]==0)|(cube[...,1:2]==cube[...,2:]))
    return cube,items
def stats(y,b,v):
    def count(x):return int(np.sum(x))
    a=v!=0;e=(y!=v)&a;z=(b==0)&a
    o=z&(v==I['outage']);s=z&(v==I['shared'])
    assert np.all(z==(o|s))
    return dict(n=int(y.size),answers=count(a),errors=count(e),withheld=count(~a),added=count(z),wrong=count(z&e),
       shared=count(s),wrong_shared=count(s&e),outage=count(o),wrong_outage=count(o&e),correct=count(a)-count(e))
def boot(a):
    y,b,v,q=[a[:,:,i] for i in (0,1,3,6)]
    n=len(y)//4
    g=np.random.default_rng(626111)
    weights=np.concatenate([g.multinomial(n,np.ones(n)/n,size=2000) for _ in range(4)],axis=1)
    def ci(diff):
        vec=diff.sum(axis=1)
        values=weights@vec
        return {'point':int(vec.sum()),'low':float(np.quantile(values,.025)),'high':float(np.quantile(values,.975))}
    va=v!=0;qa=q!=0
    ve=(v!=y)&va&(b==0);qe=(q!=y)&qa&(b==0)
    coverage=ci(qa.astype(int)-va)
    wrong=ci(qe.astype(int)-ve)
    gain=ci(((q==y)&qa).astype(int)-((v==y)&va))
    return {'n':int(y.size),'extra_answers':coverage,'wrong_change':wrong,'extra_correct':gain,
         'met_point_target':bool(coverage['point']>=-y.size*.01 and wrong['point']<0),
         'both':int((va&qa&(b==0)).sum()),'earlier_only':int((va&~qa).sum()),
         'aligned_only':int((qa&~va).sum()),'earlier_mistakes_withheld':int((ve&~qa).sum()),
         'new_mistakes':int((qe&~va).sum()),'drives_with_earlier_errors':int(ve.any(axis=1).sum()),
         'drives_with_new_errors':int(qe.any(axis=1).sum())}
def summarize(d):
    cube,items=read(d)
    summary=dict(tables={},primary={},classes={},distance={})
    n=len(items)//4
    for road in ('both','signals','express'):
        for pair in ('both','middle','adjacent'):
            key=road+'/'+pair
            which=[j for j,x in enumerate(items) if road in ('both',x['road']) and pair in ('both',x['spacing'])]
            gap=[items[j] for j in which]
            z=cube[which]
            summary['distance'][key]={'drives':len(which),
                'minimum_m':min(int(x['min_gap_um']) for x in gap)/1e6,
                'mean_m':sum(int(x['sum_gap_um']) for x in gap)/(len(gap)*1200*1e6),
                'drives_under_10m':sum(int(x['min_gap_um'])<10**7 for x in gap)}
            for j,link in enumerate(LINKS):
                for k,case in enumerate(CASES):
                    a=z[:,:,j,k]
                    y=a[:,:,0];b=a[:,:,1]
                    name='/'.join([case,link,key])
                    summary['tables'][name]={m:stats(y,b,a[:,:,v]) for v,m in enumerate(METHODS,1)}
                    if case=='persistent' and key=='both/both':
                        summary['primary'][link]=boot(a)
                        summary['classes'][link]={m:{label:stats(y[y==q],b[y==q],a[:,:,v][y==q])
                           for q,label in enumerate(LABELS) if q>0} for v,m in enumerate(METHODS,1)}
    (d/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps(summary['primary']['busy']))
    for case in CASES:
        tab=summary['tables'][case+'/busy/both/both']
        print(case,[(j,tab[j]['answers'],tab[j]['wrong']) for j in METHODS])
    return summary
if __name__=='__main__':summarize(Path(sys.argv[1]))
