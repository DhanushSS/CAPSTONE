"""Summaries, paired counts and stratified drive bootstrap for retained primary answers."""
import csv,gzip,json,os
from pathlib import Path
import numpy as np
from experiment import CASES,HERE
from rules import NAMES
LABELS=('unknown','normal','local','external','dual','cadence','outage','shared')
IDX={a:i for i,a in enumerate(LABELS)}
LINKS=('clear','busy')
ROADS=('signals','express','pooled')
def div(n,d):
    return round(float(n/d),9) if d else None
def read(folder):
    data=np.empty((len(CASES),2,28800,len(NAMES)+1),dtype=np.int8)
    with gzip.open(folder/'predictions.csv.gz','rt') as f:
        rows=csv.reader(f);h=next(rows)
        assert h[5:]==['truth',*NAMES]
        for j in range(28800):
            g,k=divmod(j,14400)
            s,t=divmod(k,120)
            prefix=[('signals','express')[g],str((612000,614000)[g]+s),str(t+1)]
            for i,case in enumerate(CASES):
                for u,link in enumerate(LINKS):
                    row=next(rows)
                    assert row[:5]==[*prefix,case,link]
                    data[i,u,j,:]=[IDX[t] for t in row[5:]]
        assert next(rows,None) is None
    assert np.all(data[:,:,:,0]==data[0,0,:,0])
    assert np.all(data[:,:,:,1]==data[0,:,:,1])
    assert np.all((data[:,:,:,1,None]==0)|(data[:,:,:,1,None]==data[:,:,:,2:]))
    return data
def stats(y,b,p):
    ok=p>0;added=(b==0)&ok;err=p!=y
    def count(mask):return int(mask.sum())
    def result(mask):
        n=count(mask);bad=count(err&mask)
        return dict(answers=n,errors=bad,correct=n-bad,error_rate=div(bad,n))
    return dict(**result(ok),n=len(y),unanswered=count(~ok),coverage=div(count(ok),len(y)),added=result(added),
        outage=result(added&(p==IDX['outage'])),shared=result(added&(p==IDX['shared'])))
def common(y,b,p,q):
    old=(p>0)&(b==0);new=(q>0)&(b==0)
    def summary(mask):
        return dict(n=int(mask.sum()),previous_wrong=int(((p!=y)&mask&old).sum()),new_wrong=int(((q!=y)&mask&new).sum()))
    return {k:summary(sel) for k,sel in [('both',new&old),('previous_only',old&~new),('new_only',new&~old),('neither',(b==0)&~new&~old)]}
def boot(x):
    y,b,p,q=x
    rng=np.random.default_rng(119037)
    weights=np.column_stack([rng.multinomial(120,np.full(120,1/120),size=2000) for _ in range(2)])
    weights=np.vstack([np.ones(240,dtype=int),weights])
    def total(mask):
        return weights@mask.reshape(240,120).sum(axis=1)
    def rates(v):
        a=total((v>0)&(b==0))
        e=total((v>0)&(b==0)&(v!=y))
        return a/28800,e,e/a
    ca,ea,ra=rates(p);cb,eb,rb=rates(q)
    def descr(a):
        return dict(value=round(float(a[0]),9),interval=[round(float(q),9) for q in np.quantile(a[1:],[.025,.975])])
    return dict(coverage_diff=descr(cb-ca),wrong_diff=descr(eb-ea),risk_diff=descr(rb-ra),
                previous_risk=descr(ra),proposed_risk=descr(rb),extra_correct=descr((cb-ca)*28800-eb+ea),
                point_goal=bool(eb[0]<ea[0] and cb[0]>=ca[0] and rb[0]<=.01))
def summarize(folder):
    data=read(folder)
    doc={'comparisons':{},'tables':{},'classes':{},'overlap':{}}
    for j,case in enumerate(CASES):
        for u,link in enumerate(LINKS):
            for road,sel in zip(ROADS,(slice(0,14400),slice(14400,None),slice(None))):
                key='/'.join([case,link,road])
                a=data[j,u,sel]
                y=a[:,0];b=a[:,1]
                d={tag:stats(y,b,a[:,i]) for i,tag in enumerate(NAMES,1)}
                doc['tables'][key]=d
                if road!='pooled':continue
                p,q=[a[:,1+NAMES.index(m)] for m in ('previous','proposed')]
                doc['overlap'][key]=common(y,b,p,q)
                if case=='mixed':
                    doc['comparisons'][link]=boot([y,b,p,q])
                    doc['classes'][link]={k:{label:stats(y[y==v],b[y==v],a[y==v,i]) for label,v in IDX.items() if v} for i,k in enumerate(NAMES,1)}
    assert len(doc['tables'])==60
    (folder/'summary.json').write_text(json.dumps(doc,sort_keys=True,indent=2,allow_nan=False)+'\n')
    return doc
if __name__=='__main__':
    d=summarize(HERE/'results')
    print('Busy link. Previous / proposed additions (total, errors, speed additions, speed errors)')
    for k in CASES:
        r=d['tables'][k+'/busy/pooled']
        print(k,[(r[m]['added']['answers'],r[m]['added']['errors'],r[m]['shared']['answers'],r[m]['shared']['errors']) for m in ['previous','proposed']])
    print(d['comparisons'])
