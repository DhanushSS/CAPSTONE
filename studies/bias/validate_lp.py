"""Independent raw linear programs in SI units with physical speeds and signed biases."""
import argparse,json
from collections import Counter
from pathlib import Path
from scipy.sparse import coo_matrix
from scipy.optimize import linprog
import numpy as np
from series import read, observations, CASES
from drift import project,references,INF


def lp_one(blocks,y,rate):
    n=len(y);offset=n*10+3;size=offset+n
    columns=[];rows=[];values=[];b=[]
    def band(terms,mid,radius):
        for sign in (-1,1):
            for j,coef in terms:
                rows.append(len(b));columns.append(j);values.append(sign*coef)
            b.append(radius+sign*mid)
    for i in range(1,offset):band(((i,1),(i-1,-1)),0,0.450001)
    for block_no,packets in enumerate(blocks):
        for slot,t,z in packets:
            band(((50*block_no+t+2,1),),z/1e6,1.20)
    for j,a in enumerate(y):
        if j:band(((offset+j,1),(offset+j-1,-1)),0,rate/1e6)
        if a!=INF:band(((offset+j,1),(10*(j+1)+2,1)),a/1e6,.20)
    A=coo_matrix((values,(rows,columns)),shape=(len(b),size)).tocsr()
    bounds=[(0,None)]*offset+[(-1,1)]*n
    def solve(sec,sign):
        c=np.zeros(size);c[10*sec+2]=sign
        sol=linprog(c,A_ub=A,b_ub=b,bounds=bounds,method='highs',
                     options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        if sol.status==2:return None
        assert sol.success,sol.message
        return round(sign*sol.fun*1e6)
    return solve


def audit(dest):
    inputs,_=read()
    metrics=Counter()
    selected=[inputs[k] for k in (4,163,237,388,415,482)]
    for case in CASES:
        r,a,_=observations(selected,case)
        base=references(r)
        for rate in (0,50000,2000000):
            target=project(base,a,rate)
            for i,(record,sensors) in enumerate(zip(r,a)):
                solve=lp_one(record,sensors,rate)
                for sec in (1,60,61,120):
                    result=[solve(sec,k) for k in (1,-1)]
                    metrics['linear_programs']+=2
                    if result==[None,None]:
                        metrics['infeasible']+=2
                        assert not target.ok[i,0]
                    else:
                        assert target.ok[i,0]
                        assert result==[target.low[i,sec-1],target.high[i,sec-1]], (case,i,sec,rate,result)
        print('Verified',case,flush=True)
    with (dest/'lp_audit.json').open('x') as f:json.dump(metrics,f,sort_keys=True,indent=2)
    print(metrics)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('dest',type=Path)
    audit(p.parse_args().dest)
