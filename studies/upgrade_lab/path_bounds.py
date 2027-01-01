"""Two additional ablations. Interval travel without a new sensor and a forward pass."""
import numpy as np
from intervals import AMP, E, INF, Q, Support


def report_limits(ref,aux):
    lo = np.zeros((len(ref),aux.shape[1]*10+3),dtype=np.int64)
    hi = np.full_like(lo, INF)
    for index, record in enumerate(ref):
        for j,block in enumerate(record):
            for slot,stamp,value in block:
                pos=50*j+stamp+2
                lo[index,pos]=max(lo[index,pos],value-AMP-E)
                hi[index,pos]=min(hi[index,pos],value+AMP+E)
    ix = slice(12,None,10)
    lo[:,ix]=np.maximum(lo[:,ix],np.where(aux==INF,0,aux-AMP-E))
    hi[:,ix]=np.minimum(hi[:,ix],np.where(aux==INF,INF,aux+AMP+E))
    return lo, hi


def slope_close(lo,hi):
    offset = Q*np.arange(lo.shape[1],dtype=np.int64)
    for a,b in [(lo,hi),(lo[:,::-1],hi[:,::-1])]:
        a[:]=np.maximum.accumulate(a+offset,axis=1)-offset
        b[:]=np.minimum.accumulate(b-offset,axis=1)+offset


def endpoint_cap(minimum,dist,limit):
    """Necessary constraint on z for sum(max(L_i,z-d_i)) <= limit, rounded outward."""
    costs = np.sort(minimum+dist,axis=2)
    numerator = (limit-minimum.sum(2))[:,:,None]+costs.cumsum(2)
    return (-((-numerator)//np.arange(1,11,dtype=np.int64))).min(2)


def distance_path(lo,hi,travel):
    """Tighten both ends of one-second travel windows using all intermediate reports."""
    lo,hi=lo.copy(),hi.copy()
    slope_close(lo,hi)
    n,t=travel.shape
    valid = (lo<=hi).all(1,keepdims=True)
    have=travel!=INF
    for step in range(2):
        a,b=lo[:,3:].reshape(n,t,10).copy(),hi[:,3:].reshape(n,t,10).copy()
        for k in (0,10):
            dist = Q*np.abs(np.arange(1,11)-k)
            u = endpoint_cap(a,dist,10*(travel+320000))
            v = -endpoint_cap(-b,dist,-10*(travel-320000))
            section = slice(2+k,2+k+10*t,10)
            lo[:,section] = np.maximum(lo[:,section],np.where(have,v,0))
            hi[:,section] = np.minimum(hi[:,section],np.where(have,u,INF))
        slope_close(lo,hi)
        valid &= (lo<=hi).all(1,keepdims=True)
        lo[~valid[:,0]] = 0
        hi[~valid[:,0]] = INF
    return Support(lo[:,12::10],hi[:,12::10],valid)


def forward_motion(aux,travel,changes,present,error):
    """No reference packets, reverse pass or future checks. Each input is assumed timely."""
    lo=np.maximum(0,np.where(aux==INF,0,aux-AMP-E))
    hi=np.where(aux==INF,INF,aux+AMP+E)
    measured=10*travel+changes@np.arange(10,dtype=np.int64)
    unc=3200000+45*error
    use=present&(travel!=INF)
    lo=np.where(use,np.maximum(lo,(measured-unc)//10),lo)
    hi=np.where(use,np.minimum(hi,(measured+unc+9)//10),hi)
    total=changes.sum(axis=2)
    for t in range(1,lo.shape[1]):
        low=np.where(present[:,t],np.maximum(-10*Q,total[:,t]-10*error),-10*Q)
        high=np.where(present[:,t],np.minimum(10*Q,total[:,t]+10*error),10*Q)
        lo[:,t]=np.maximum(lo[:,t],lo[:,t-1]+low)
        hi[:,t]=np.minimum(hi[:,t],hi[:,t-1]+high)
    return Support(lo,hi,np.logical_and.accumulate(lo<=hi,axis=1))
