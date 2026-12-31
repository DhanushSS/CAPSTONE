"""Speed feasibility for at most one unknown reference offset change.

All speeds are integer micrometres/second. No simulated labels or shift seeds
are accepted. The break is defined on reports. Dynamics use acquisition time.
"""
from dataclasses import dataclass
import numpy as np
import instant as old

TIME=np.arange(-2,51,dtype=np.int64)
CHECK=np.array(old.TICKS)+2
INF=10**12
LIMIT=old.OFFSET


@dataclass
class Supports:
    valid: np.ndarray   # block x 49 candidate splits
    lower: np.ndarray   # block x 49 x 5 checkpoints
    upper: np.ndarray

    def intervals(self,block,index):
        """Minimal union of closed real speed intervals at one checkpoint."""
        good=self.valid[block]
        vals=sorted(zip(self.lower[block,good,index],self.upper[block,good,index]))
        merged=[]
        for a,b in vals:
            if merged and a<=merged[-1][1]:
                merged[-1]=(merged[-1][0],max(merged[-1][1],int(b)))
            else:
                merged.append((int(a),int(b)))
        return tuple(merged)

    def with_timing(self,block,index,after):
        if after not in range(1,50):
            raise ValueError('Expected a boundary after a slot from 1 to 49')
        if not self.valid[block,after-1]:
            return ()
        return ((int(self.lower[block,after-1,index]),int(self.upper[block,after-1,index])),)


def solve(blocks,anchors):
    """Batched exact projection of the union over all possible cut positions."""
    n=len(blocks)
    if not n or len(anchors)!=n*5:raise ValueError('Use five auxiliary entries per block')
    value=np.zeros((n,50),dtype=np.int64)
    stamp=np.zeros_like(value)
    exists=np.zeros_like(value,dtype=bool)
    for i,records in enumerate(blocks):
        for slot,tick,z in records:
            if (any(type(v) is not int for v in (slot,tick,z)) or
                not 1<=slot<=50 or exists[i,slot-1] or not slot-3<=tick<=slot or abs(z)>10**9):
                raise ValueError('Malformed reference packet')
            value[i,slot-1]=z
            stamp[i,slot-1]=tick
            exists[i,slot-1]=True
    if any(a is not None and (type(a) is not int or abs(a)>10**9) for a in anchors):
        raise ValueError('Malformed auxiliary speed')
    a=np.array([0 if z is None else z for z in anchors],dtype=np.int64).reshape(n,5,1)
    seen=np.array([z is not None for z in anchors]).reshape(n,5,1)
    radius=old.ANCHOR+old.STEP*np.abs(np.array(old.TICKS)[:,None]-TIME)
    # Physical target speed inferred from auxiliary measurements alone.
    low=np.maximum(0,np.where(seen,a-radius,-INF).max(axis=1,keepdims=True))
    high=np.where(seen,a+radius,INF).min(axis=1,keepdims=True)
    r=old.REFERENCE+old.STEP*np.abs(stamp[:,:,None]-TIME)
    lo=np.where(exists[:,:,None],value[:,:,None]-r,-INF)
    hi=np.where(exists[:,:,None],value[:,:,None]+r,INF)
    # Prefix and suffix ranges for (speed + segment offset) at every tick.
    u=np.maximum.accumulate(lo,axis=1)[:,:-1,:]
    v=np.minimum.accumulate(hi,axis=1)[:,:-1,:]
    x=np.maximum.accumulate(lo[:,::-1,:],axis=1)[:,-2::-1,:]
    y=np.minimum.accumulate(hi[:,::-1,:],axis=1)[:,-2::-1,:]
    valid=((u<=v)&(x<=y)&(low<=high)).all(axis=-1)&exists.any(axis=1,keepdims=True)
    # Each segment constrains one offset. Cross-segment comparisons constrain
    # the difference. This also handles out-of-order acquisition stamps.
    amin=np.maximum(-LIMIT,(u-high).max(axis=2))
    amax=np.minimum(LIMIT,(v-low).min(axis=2))
    bmin=np.maximum(-LIMIT,(x-high).max(axis=2))
    bmax=np.minimum(LIMIT,(y-low).min(axis=2))
    dmin=(u-y).max(axis=2)
    dmax=(v-x).min(axis=2)
    valid &= (amin<=amax)&(bmin<=bmax)&(dmin<=dmax)
    al,ah=np.maximum(amin,bmin+dmin),np.minimum(amax,bmax+dmax)
    bl,bh=np.maximum(bmin,amin-dmax),np.minimum(bmax,amax-dmin)
    valid &= (al<=ah)&(bl<=bh)
    # Both coordinatewise largest offsets are jointly feasible, as are the
    # smallest, so these endpoints are tight for each admissible split.
    lower=np.maximum(low[:,:,CHECK],np.maximum(u[:,:,CHECK]-ah[:,:,None],x[:,:,CHECK]-bh[:,:,None]))
    upper=np.minimum(high[:,:,CHECK],np.minimum(v[:,:,CHECK]-al[:,:,None],y[:,:,CHECK]-bl[:,:,None]))
    assert np.all((lower<=upper)|(~valid[:,:,None]))
    return Supports(valid,lower,upper)


def earlier(reports,aux):
    """Return earlier per-packet and constant-offset intervals."""
    fixed=old.calibrated(old.envelope(reports,True),aux)
    b=old.envelope(reports,False)
    if b is None:return ((),)*5,fixed
    out=[]
    for t in old.TICKS:
        lo,hi=b[0][t+2],b[1][t+2]
        for k,a in zip(old.TICKS,aux,strict=True):
            if a is None:continue
            r=old.ANCHOR+old.STEP*abs(t-k)
            lo,hi=max(lo,a-r),min(hi,a+r)
        if lo>hi:return ((),)*5,fixed
        out.append(((lo,hi),))
    return tuple(out),fixed
