"""Exact speed and negative-bias projections, in integer micrometres per second.

The forward and reverse passes close difference bounds on three quantities
(0, target speed, negative auxiliary bias) at each whole second.
No label, simulator offset or primary observation is used to fit these bounds.
"""
from dataclasses import dataclass
import numpy as np
Q=450001
E=200000
AMP=1000000
PAIR=120000
RHO=50000
INF=10**12


@dataclass(frozen=True)
class Support:
    low: np.ndarray
    high: np.ndarray
    ok: np.ndarray


def references(batch):
    """Return tight reference-only limits at the whole seconds of each record."""
    n=len(batch)
    if n<1 or not batch[0] or any(len(row)!=len(batch[0]) for row in batch):
        raise ValueError("Expected records of equal nonzero duration")
    size=len(batch[0])*50+3
    lo=np.zeros((n,size),dtype=np.int64)
    hi=np.full_like(lo,INF)
    for i,row in enumerate(batch):
        for j,block in enumerate(row):
            seen=set()
            for s,k,z in block:
                if (type(s)!=int or type(k)!=int or type(z)!=int or s in seen
                    or not 1<=s<=50 or not s-3<=k<=s or abs(z)>10**9):
                    raise ValueError('Malformed speed or timestamp')
                seen.add(s)
                idx=j*50+k+2
                lo[i,idx]=max(lo[i,idx],z-AMP-E)
                hi[i,idx]=min(hi[i,idx],z+AMP+E)
    distance=np.arange(size,dtype=np.int64)*Q
    for u,v in ((lo,hi),(lo[:,::-1],hi[:,::-1])):
        u[:]=np.maximum.accumulate(u+distance,axis=1)-distance
        v[:]=np.minimum.accumulate(v-distance,axis=1)+distance
    ok=((lo<=hi).all(axis=1)&(hi.min(axis=1)<INF))[:,None]
    return Support(lo[:,12::10].copy(),hi[:,12::10].copy(),ok)


def auxiliary(rows):
    """Null entries impose no restriction at their sample time."""
    if any(v is not None and (not isinstance(v,(int,np.integer)) or abs(v)>10**9)
           for row in rows for v in row):
        raise ValueError("Bad auxiliary reading")
    return np.array([[INF if v is None else v for v in row] for row in rows],dtype=np.int64)


def close(x):
    """Close all triangle inequalities of one time slice in a single step."""
    a,b,c,d,e,f=x
    return (np.maximum(a,c+e),np.minimum(b,d+f),np.maximum(c,a-f),
            np.minimum(d,b-e),np.maximum(e,a-d),np.minimum(f,b-c))


def project(ref,aux,rate=RHO,amplitude=AMP):
    """Project the feasible trajectories onto speed at all checkpoints.

    Each row is an independent record. A row with no explanation abstains.
    The unrestricted case rate=2*AMP is exact, as is rate=0 (constant).
    """
    if ref.low.shape!=aux.shape or ref.high.shape!=aux.shape or aux.ndim!=2:
        raise ValueError("Unmatched shapes")
    if type(rate)!=int or type(amplitude)!=int or not 0<=rate<=2*AMP or not 0<=amplitude<=AMP:
        raise ValueError("Bad rate or amplitude")
    # v, c=-bias and v-c. Time is the first axis for batch processing.
    low,high=ref.low.T.copy(),ref.high.T.copy()
    neg=np.full_like(low,-amplitude)
    pos=np.full_like(low,amplitude)
    lobs=np.where(aux==INF,-INF,aux-E).T.copy()
    uobs=np.where(aux==INF,INF,aux+E).T.copy()
    rows=(low,high,neg,pos,lobs,uobs)
    ok=ref.ok[:,0].copy()
    for order in (range(len(low)),range(len(low)-1,-1,-1)):
        prev=None
        for t in order:
            raw=tuple(r[t] for r in rows)
            if prev is not None:
                a,b,c,d,e,f=prev
                raw=(np.maximum(raw[0],a-10*Q),np.minimum(raw[1],b+10*Q),
                     np.maximum(raw[2],c-rate),np.minimum(raw[3],d+rate),
                     np.maximum(raw[4],e-10*Q-rate),np.minimum(raw[5],f+10*Q+rate))
            out=close(raw)
            ok &= (out[0]<=out[1]) & (out[2]<=out[3]) & (out[4]<=out[5])
            # Empty records never become evidence. Reset their state to keep
            # inconsistent cycles from growing during later propagation.
            for k,r in enumerate(rows):r[t]=np.where(ok,out[k],0)
            prev=tuple(r[t] for r in rows)
    return Support(low.T.copy(),high.T.copy(),ok[:,None])


def primary(rows,ms):
    """Require both original measurements within the selected receipt cutoff."""
    av=[]; bv=[]
    for schedule in rows:
        av.append([a if a is not None else INF for a,*_ in schedule])
        bv.append([b if b is not None and 0<=lag<=ms else INF for _,b,lag,*_ in schedule])
    a,b=np.asarray(av,dtype=np.int64),np.asarray(bv,dtype=np.int64)
    lo=np.maximum(0,np.maximum(a,b)-PAIR)
    hi=np.minimum(a,b)+PAIR
    return Support(lo,hi,(a!=INF)&(b!=INF)&(lo<=hi))


def flags(pair,target,unresolved):
    return (unresolved & pair.ok & target.ok &
            ((pair.low>target.high)|(pair.high<target.low)))
