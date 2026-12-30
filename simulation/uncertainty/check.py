"""Recount the two studies with Python's standard library, or inspect a single frozen case."""
from pathlib import Path
from collections import defaultdict,Counter
import argparse,csv,gzip,hashlib,json,sys
from experiment import CASES,groups,transform,visible
from rules import classify,NAMES,direction
HERE=Path(__file__).resolve().parent
CONFIG={'results':((612000,614000),120,CASES,NAMES),
        'wide':((616000,618000),60,('clean','mixed','persistent','age_300'),
                ('review','previous','log_only','proposed','last_three','wide'))}
LINKS=('clear','busy')
def recount(root,which):
    starts,size,cases,methods=CONFIG[which]
    d=root/which
    summary=json.loads((d/'summary.json').read_text())
    def zeros():return [0]*8
    totals=defaultdict(zeros)
    classes=defaultdict(zeros)
    def update(v,b,p,y):
        v[0]+=1
        if p=='unknown':return
        v[1]+=1
        v[2]+=int(p!=y)
        if b=='unknown':
            assert p in ('outage','shared')
            offset=3 if p=='outage' else 5
            v[offset]+=1
            v[offset+1]+=int(y!=p)
        else:assert p==b
    def check(z,v):
        n,a,e,o,eo,s,es,_=v
        def rate(x,y):return round(x/y,9) if y else None
        assert z['n']==n and z['coverage']==rate(a,n) and z['unanswered']==n-a
        for res,u,w in [(z,a,e),(z['outage'],o,eo),(z['shared'],s,es),(z['added'],s+o,es+eo)]:
            assert (res['answers'],res['correct'],res['errors'],res['error_rate'])==(u,u-w,w,rate(w,u))
    h=[x.split() for x in (d/'trace_hashes.txt').read_text().splitlines()]
    assert [int(b) for a,b in h]==[s+i for s in starts for i in range(size)]
    assert len(set(a for a,b in h))==size*2
    rows=0
    with gzip.open(d/'predictions.csv.gz','rt') as f,gzip.open(d/'initial.csv.gz','rt') as raw:
        reader=csv.reader(f)
        assert next(reader)==['road','seed','second','condition','link','truth',*methods]
        original={}
        for b in csv.DictReader(raw):
            k=b['road'],b['seed'],b['second'],b['profile']
            assert k not in original
            original[k]=(b['truth'],b['review'],b['combined'])
        assert len(original)==size*480
        for road,start in zip(('signals','express'),starts):
            for s in range(start,start+size):
                for t in range(1,121):
                    prefix=[road,str(s),str(t)]
                    for case in cases:
                        for link in LINKS:
                            row=next(reader)
                            assert len(row)==6+len(methods) and row[:5]==prefix+[case,link]
                            y,b,old=original[(*prefix,link)]
                            assert row[5:7]==[y,b]
                            if case=='clean':assert row[7]==old
                            if b!='unknown':assert all(p==b for p in row[6:])
                            if which=='wide' and row[-1]!='unknown':assert row[-1]==row[-2]==row[-3]
                            for m,p in zip(methods,row[6:]):
                                update(totals[case,link,road,m],b,p,y)
                                if case=='mixed' and which=='results':update(classes[link,m,y],b,p,y)
                            rows+=1
        assert next(reader,None) is None
    assert len(summary['tables'])==6*len(cases)
    for key,table in summary['tables'].items():
        case,link,road=key.split('/')
        assert set(table)==set(methods)
        for m,z in table.items():
            if road=='pooled':
                v=[i+j for i,j in zip(totals[case,link,'signals',m],totals[case,link,'express',m])]
            else:v=totals[case,link,road,m]
            check(z,v)
    for (link,m,label),v in classes.items():check(summary['classes'][link][m][label],v)
    print(which,format(rows,','),'rows,',len(summary['tables'])*len(methods),'method summaries and',len(classes),'class summaries verified.')
    return set(a for a,b in h)
def verify(root=HERE):
    manifest=HERE/'MANIFEST.sha256'
    if manifest.is_file():
        for line in manifest.read_text().splitlines():
            digest,path=line.split('  ',1)
            if hashlib.sha256((HERE/path).read_bytes()).hexdigest()!=digest:raise ValueError('Changed file '+path)
        print('Recorded file hashes match.')
    first,second=(recount(root,k) for k in CONFIG)
    assert not first & second
    print('360 distinct motion traces. No earlier definite review changed.')
def case(seed,t,condition,link):
    for k,(starts,n,cases,names) in CONFIG.items():
        if any(x<=seed<x+n for x in starts):break
    else:raise SystemExit('Seed outside the two study batches')
    if condition not in cases or not 1<=t<=120 or link not in LINKS:
        raise SystemExit('Use a valid condition, second from 1 to 120, and clear or busy')
    d=HERE/k
    road,_,_,r,block=next(z for z in groups(d,starts,n) if z[1:3]==(seed,t))
    slots=visible(transform(block,r,condition),t*1000+100,link)
    with gzip.open(d/'predictions.csv.gz','rt') as f:
        saved=next(x for x in csv.DictReader(f) if x['seed']==str(seed) and x['second']==str(t) and
                   x['condition']==condition and x['link']==link)
    calls=dict(zip(NAMES,classify(saved['review'],slots)))
    if k=='wide':
        for key,lag in [('last_three',1),('wide',3)]:
            signs={direction(slots[j].local,slots[j].radio,slots[i].ref) for i in range(3,6) for j in range(i-lag,i+1)}
            calls[key]=calls['log_only']
            if calls[key]=='unknown' and signs in ({1},{-1}):calls[key]='shared'
    assert all(saved[m]==calls[m] for m in names)
    print(road,seed,t,condition,link,'  |  speeds in m/s, unavailable = .')
    print('  tick     local      radio    reference   log   sign at lags of 0/100/200/300 ms')
    def speed(q):return '.' if q is None else f'{q/1e6:.6f}'
    for i,a in enumerate(slots):
        signs=[direction(slots[i-l].local,slots[i-l].radio,a.ref) if i>=l else '.' for l in range(4)]
        print(f'{block[i][0]:6d} {speed(a.local):>10s} {speed(a.radio):>10s} {speed(a.ref):>11s}    {a.log}    {signs}')
    print('Decisions',json.dumps({m:calls[m] for m in names}))
    print('Simulator label, used only for scoring',saved['truth'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',nargs=4,metavar=('SEED','SECOND','CONDITION','LINK'))
    a=p.parse_args()
    if a.case:case(int(a.case[0]),int(a.case[1]),*a.case[2:])
    else:verify()
