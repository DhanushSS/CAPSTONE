"""Recount the release and replay the fixed examples. Uses only the Python standard library."""
from pathlib import Path
import csv,gzip,json,hashlib,sys
from collections import defaultdict,Counter
from position import Observation,METHODS,decide,detail
ROOT=Path(__file__).resolve().parent
CASES=('clean','mixed','persistent','stale','variable','coupled','split')
STRATA=(('signals','middle',620000),('express','middle',622000),('signals','adjacent',624000),('express','adjacent',626000))
def replay(path):
    examples=json.loads((path/'examples.json').read_text())
    for tag,item in examples.items():
        x=[Observation(**q) for q in item['observed']]
        r=item['row']
        out=decide(r['review'],x)
        assert list(out)==[r[k] for k in METHODS]
        assert r['review']=='unknown'
        if tag.endswith('/error'):assert out[-1]=='shared' and r['truth']!='shared'
        if tag.endswith('/avoided'):assert out[2]=='shared' and out[-1]=='unknown' and r['truth']!='shared'
    return examples
def independent(path):
    # A second implementation uses sets of admissible times rather than a list of signs.
    examples=json.loads((path/'examples.json').read_text())
    for tag,item in examples.items():
        slots=item['observed'];r=item['row']
        tally=Counter()
        for i in range(3,8):
            packet=slots[i];ref=packet['reference'];x=packet['packet_x']
            if x is None or ref is None:continue
            confirmed=set();uncertain=set()
            for j in range(i-3,i+1):
                a=slots[j]['track_x']
                if a is None:uncertain.add(j)
                elif abs(a-x)<=3000000:confirmed.add(j)
            if not confirmed:continue
            values=[slots[j][k] for j in confirmed|uncertain for k in ('local','radio')]
            if None in values:continue
            if min(values)>ref+320000:tally[1]+=1
            if max(values)<ref-320000:tally[-1]+=1
        assert (max(tally.values(),default=0)>=3)==(r['aligned']=='shared'),tag
def audit(path):
    if not __debug__:raise RuntimeError('Keep assertions on')
    manifest=ROOT/'MANIFEST.sha256'
    if manifest.exists():
        for line in manifest.read_text().splitlines():
            digest,p=line.split('  ',1)
            assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest,p
    summary=json.loads((path/'summary.json').read_text())
    examples=replay(path);independent(path)
    ids={(str(e['row']['seed']),str(e['row']['second']),e['row']['link'],e['row']['condition']):e for e in examples.values()}
    assert len(ids)==len(examples)
    index=list(csv.DictReader((path/'drives.csv').open()))
    assert len(index)==1000==len({p['motion_hash'] for p in index})
    assert all(int(row['ticks'])==1200 for row in index)
    def zeros():return [0]*8
    def mark(c,y,b,v):
        c[0]+=1
        if v=='unknown':return
        c[1]+=1
        c[2]+=int(v!=y)
        if b!='unknown':
            assert v==b
            return
        assert v in ('shared','outage')
        i=3 if v=='shared' else 5
        c[i]+=1;c[i+1]+=int(v!=y)
    counters=defaultdict(zeros)
    labels=defaultdict(zeros)
    with gzip.open(path/'decisions.csv.gz','rt') as f:
        rd=csv.reader(f)
        head=next(rd)
        assert head[7:]==list(METHODS)
        for j,meta in enumerate(index):
            road,pair,start=STRATA[j//250]
            seed=str(start+j%250)
            assert [meta[k] for k in ('road','spacing','seed')]==[road,pair,seed]
            for t in range(1,121):
                truth=None
                for link in ('busy','clear'):
                    base=None
                    for cond in CASES:
                        r=next(rd)
                        assert len(r)==13 and r[:6]==[road,pair,seed,str(t),link,cond]
                        y,b=r[6:8]
                        if truth is None:truth=y
                        if base is None:base=b
                        assert truth==y and base==b
                        if b!='unknown':assert all(v==b for v in r[7:])
                        if b=='unknown' and r[8]=='outage':assert set(r[8:])=={'outage'}
                        if cond in ('coupled','split','persistent'):
                            if cond=='persistent':baseline=r[7:11]
                            else:assert r[7:11]==baseline
                        k=(seed,str(t),link,cond)
                        if k in ids:
                            ex=ids.pop(k)
                            assert r==[str(ex['row'][name]) for name in head]
                        for m,v in zip(METHODS,r[7:]):
                            mark(counters[cond,link,road,pair,m],y,b,v)
                            if cond=='persistent':mark(labels[link,m,y],y,b,v)
        assert next(rd,None) is None and not ids
    def flat(c):
        n,a,e,s,es,o,eo,_=c
        return dict(n=n,answers=a,errors=e,withheld=n-a,added=s+o,wrong=es+eo,
                    shared=s,wrong_shared=es,outage=o,wrong_outage=eo,correct=a-e)
    assert len(summary['tables'])==126
    for key,tab in summary['tables'].items():
        cond,link,r,p=key.split('/')
        for m in METHODS:
            matches=[counters[cond,link,road,pair,m] for road,pair,_ in STRATA if r in (road,'both') and p in (pair,'both')]
            v=list(map(sum,zip(*matches)))
            assert flat(v)==tab[m],(key,m)
    for (link,m,y),c in labels.items():assert flat(c)==summary['classes'][link][m][y]
    for link,v in summary['primary'].items():
        t=summary['tables']['persistent/'+link+'/both/both']
        for k,field in [('extra_answers','answers'),('extra_correct','correct'),('wrong_change','wrong')]:
            assert v[k]['point']==t['aligned'][field]-t['prior'][field]
    print('Matched 1,000 motion hashes, 1,680,000 rows, 756 method summaries,',len(labels),'class summaries and',len(examples),'example cases.')
if __name__=='__main__':
    d=ROOT/'results'
    if len(sys.argv)==1:audit(d)
    elif sys.argv[1]=='--cases':
        for k,e in replay(d).items():
            r=e['row']
            print(k,r['seed'],r['second'],r['truth'],r['prior'],r['aligned'])
    else:
        r=replay(d)[sys.argv[1]]
        print(r['row'])
        s=[Observation(**x) for x in r['observed']]
        for i in range(3,8):
            votes,allowed,signs=detail(s,i)
            print('slot',i,'match',allowed,'signs',signs,'votes',votes)
