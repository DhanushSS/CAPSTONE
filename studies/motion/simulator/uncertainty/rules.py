"""Retrospective evidence checks. Inputs exclude labels, IDs, injected age and source selection."""
from typing import NamedTuple
class Slot(NamedTuple):
    local:int|None
    radio:int|None
    ref:int|None
    log:str  # Y = emitted, N = explicit non-emission, ? = no record
NAMES=('review','previous','missing_as_silent','three_logged','log_only',
       'vote_only','time_only','two_votes','proposed','single_new_log')
def direction(a,b,z):
    if a is None or b is None or z is None:return 0
    if min(a,b)-z>320000:return 1
    if z-max(a,b)>320000:return -1
    return 0
def inspect(x):
    if len(x)!=6 or any(s.log not in ('Y','N','?') for s in x):raise ValueError('six slots and typed journal entries required')
    today=x[-1].local is not None
    chain=''.join(s.log for s in x[-5:])
    no_receipt=all(s.radio is None for s in x[-5:])
    known_silence=today and no_receipt and 'Y' not in chain
    pair=known_silence and 'NN' in chain
    triple=known_silence and 'NNN' in chain
    original=today and chain[-3:]=='NNN'
    weak=today and 'Y' not in chain[-3:] and all(s.radio is None for s in x[-3:])
    nominal=[];robust=[]
    for prev,cur in zip(x,x[1:]):
        a=direction(cur.local,cur.radio,cur.ref)
        b=direction(prev.local,prev.radio,cur.ref)
        nominal.append(a)
        robust.append(a if a==b else 0)
    def votes(seq):
        return max(seq.count(1),seq.count(-1))
    return (original,weak,triple,pair,nominal[-1]!=0,votes(nominal),robust[-1]!=0,votes(robust))
def add(base,gap,conflict):
    if base!='unknown':return base
    if bool(gap)==bool(conflict):return 'unknown'
    return 'outage' if gap else 'shared'
def classify(base,slots):
    old,weak,triple,pair,now,vote,safe_now,safe_vote=inspect(slots)
    query=((False,False),(old,now),(weak,now),(triple,False),(pair,False),
           (pair,vote>=3),(pair,safe_now),(pair,safe_vote>=2),(pair,safe_vote>=3),(pair,now))
    return tuple(add(base,*q) for q in query)
