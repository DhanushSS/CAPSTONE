"""Advisory decisions only. No motion, vehicle IDs, injected labels or future readings."""
from dataclasses import dataclass
from pathlib import Path
import sys,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'extension'),str(ROOT)]
from advisory import observe,predict,read_model
from verdicttrace.lab.drives import Reading
PIN='f80beccc7954da20af4658c412e0162ba59d338a857ba7c5df04c16837f9d546'
def model():
    p=ROOT/'extension/results/model.json.gz'
    if hashlib.sha256(p.read_bytes()).hexdigest()!=PIN:raise ValueError('forest changed')
    return read_model(p)
def features(stream,tick,budget):
    # Original feature code has a 40 ms cap. Clip only already received timestamps on copies.
    if budget not in (40,100):raise ValueError('unsupported deadline')
    out=[]
    for q in stream:
        k,recv,v,dec=q
        if not tick-50<=k<=tick or recv<0 or recv>tick*100+budget:continue
        if recv<100*k:raise ValueError('time reversal')
        out.append(Reading(k,min(recv,tick*100+40),v/1e6,dec/1e6))
    return tuple(out)
def core(forest,left,right,tick):
    x,y=(observe(features(left,tick,d),features(right,tick,d),'brake',tick) for d in (40,100))
    first=predict(forest,x)
    late=first if x==y else predict(forest,y)
    return first,late
def conflict(local,radio,reference):
    if local is None or radio is None or reference is None:return False
    a,b=local-reference,radio-reference
    return min(a,b)>320000 or max(a,b)<-320000
def outage(local_current,log):
    # None means the emission record is unavailable. Incomplete logs cannot certify silence.
    return local_current and log is not None and len(log)==3 and all(item is False for item in log)
def keep(first,late):
    return first if first!='unknown' else late
def extend(review,gap,disagreement):
    if gap and disagreement:raise ValueError('a radio packet is both present and absent')
    return keep(review,'outage' if gap else 'shared' if disagreement else 'unknown')
def evidence(tick,left,right,receipt_mask,send_mask,ref):
    # All masks concern sampled ticks k-2, k-1, k only. Each current speed is None when unavailable.
    gap=outage(left is not None,send_mask)
    naive=outage(left is not None,receipt_mask)
    flag=conflict(left,right,ref)
    return gap,naive,flag
