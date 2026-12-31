"""Independent raw difference graph and checkable evidence for every primary open case.

Node 0 is zero, nodes 1..1203 represent speeds at ticks -2..1200.
Nodes 1204..1323 represent the negative auxiliary biases at seconds 1..120.
Every edge i -> j with weight w states x[j] - x[i] <= w.
"""
import csv,gzip,io,json,sys,argparse
from collections import deque,Counter
from pathlib import Path
import numpy as np
from series import read,observations
from drift import project,references,INF

def graph(refs,obs,rate=50000):
    n=len(obs)
    off=10*n+3
    edges=[]
    for t in range(1,off+1):
        edges.append((t,0,0))
        if t>1:edges.extend(((t-1,t,450001),(t,t-1,450001)))
    for j,block in enumerate(refs):
        for _,k,z in block:
            idx=50*j+k+3
            edges.extend(((0,idx,z+1200000),(idx,0,1200000-z)))
    for t,a in enumerate(obs,1):
        b=off+t
        edges.extend(((0,b,1000000),(b,0,1000000)))
        if t>1:edges.extend(((b-1,b,rate),(b,b-1,rate)))
        if a!=INF:
            edges.extend(((b,10*t+3,int(a)+200000),(10*t+3,b,200000-int(a))))
    return off+n+1,edges


def shortest(n,edges,reverse=False):
    adj=[[] for _ in range(n)]
    for k,(u,v,w) in enumerate(edges):
        if reverse:u,v=v,u
        adj[u].append((v,w,k))
    d=[10**15]*n
    pred=[None]*n
    d[0]=0; q=deque([0]); queued={0}
    depth=[0]*n
    while q:
        u=q.popleft();queued.remove(u)
        for v,w,k in adj[u]:
            if d[u]+w<d[v]:
                d[v]=d[u]+w;pred[v]=(u,k)
                depth[v]=depth[u]+1
                if depth[v]>=n:raise ValueError('Negative cycle')
                if v not in queued:
                    q.append(v);queued.add(v)
    assert max(d)<10**15 and d[0]==0
    if reverse:d=[-x for x in d]
    # The extremal vector is itself an entire feasible trajectory.
    assert all(d[v]-d[u]<=w for u,v,w in edges)
    return d,pred


def path(index,pred,reverse):
    seq=[]
    while index:
        index,k=pred[index]
        seq.append(k)
        assert len(seq)<len(pred)
    return seq if reverse else seq[::-1]


def local_pair(observation):
    a,b,lag=observation[:3]
    if a is None or b is None or not 0<=lag<=400:return None
    lo=max(0,a-120000,b-120000)
    hi=min(a+120000,b+120000)
    return (lo,hi) if lo<=hi else None


def explain(obs,node,low,high):
    interval=local_pair(obs)
    if interval is None:return ['unusable']
    a,b=interval
    lower,upper=low[0][node],high[0][node]
    if upper<a:return ['below',path(node,high[1],False)]
    if lower>b:return ['above',path(node,low[1],True)]
    # Every convex combination of feasible assignments is feasible. Store
    # the exact mixing fraction so the speed lies in the current primary pair.
    num=max(a,lower)-lower
    den=max(upper-lower,1)
    return ['fits',num,den]


def certify(rows,dest):
    ref,aux,raw=observations(rows,'joint')
    feasible=project(references(ref),aux)
    assert feasible.ok.all()
    decision={}
    with gzip.open(dest/'decisions.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            if r['cohort']=='data' and r['scenario']=='joint' and r['schedule']=='long' and r['ms']=='400' and r['open']=='1':
                decision[int(r['seed']),int(r['second'])]=int(r['bounded'])
    counts={'main':Counter(),'close':Counter()}
    with (dest/'evidence.jsonl.gz').open('xb') as fb,gzip.GzipFile(filename='',fileobj=fb,
        mode='wb',mtime=0) as gz,io.TextIOWrapper(gz,newline='') as f:
        for i,row in enumerate(rows):
            n,edges=graph(ref[i],aux[i])
            lower=shortest(n,edges,True)
            upper=shortest(n,edges)
            group='main' if i<400 else 'close'
            counts[group]['drives']+=1
            lines=[]
            for j,z in enumerate(row[6][0],1):
                k=10*j+3
                assert lower[0][k]==feasible.low[i,j-1] and upper[0][k]==feasible.high[i,j-1]
                counts[group]['matched_endpoints']+=2
                if z[3]!='unknown':continue
                item=explain(z,k,lower,upper)
                hit=decision.pop((row[0],j))
                assert hit==int(item[0] in ('below','above'))
                counts[group][item[0]]+=1
                if z[4]=='shared':counts[group]['fault_'+item[0]]+=1
                lines.append([j,*item])
            f.write(json.dumps([row[0],lower[0],upper[0],lines],separators=(',',':'))+'\n')
    assert not decision
    with (dest/'certificate_counts.json').open('x') as out:
        json.dump(counts,out,indent=2,sort_keys=True)
    print(counts,flush=True)


def verify(rows,dest):
    """Verify chains and feasible witnesses directly without invoking the interval solver."""
    ref,aux,_=observations(rows,'joint')
    n_cases=0
    with gzip.open(dest/'evidence.jsonl.gz','rt') as f:
        for ix,(row,line) in enumerate(zip(rows,f,strict=True)):
            seed,low,high,entries=json.loads(line)
            n,edges=graph(ref[ix],aux[ix])
            assert seed==row[0] and len(low)==len(high)==n
            for x in (low,high):
                assert x[0]==0 and all(x[v]-x[u]<=w for u,v,w in edges)
            observed=row[6][0]
            assert [j for j,*_ in entries]==[j for j,x in enumerate(observed,1) if x[3]=='unknown']
            for j,kind,*info in entries:
                k=10*j+3
                n_cases+=1
                p=local_pair(observed[j-1])
                if kind=='unusable':
                    assert p is None
                elif kind=='fits':
                    num,den=info
                    assert 0<=num<=den and den>0
                    v=low[k]*(den-num)+high[k]*num
                    assert den*p[0]<=v<=den*p[1]
                else:
                    assert kind in ('below','above')
                    start,end=(0,k) if kind=='below' else (k,0)
                    cost=0
                    for q in info[0]:
                        assert 0<=q<len(edges)
                        u,v,w=edges[q]
                        assert u==start
                        cost+=w;start=v
                    assert start==end and (cost<p[0] if kind=='below' else -cost>p[1])
    print('Validated open-case certificates',n_cases,flush=True)
    return n_cases


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep assertions enabled')
    p=argparse.ArgumentParser()
    p.add_argument('dest',type=Path)
    p.add_argument('--verify-only',action='store_true')
    a=p.parse_args()
    rows,_=read()
    if not a.verify_only:certify(rows,a.dest)
    verify(rows,a.dest)
