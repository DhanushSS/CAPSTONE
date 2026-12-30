"""Offline attribution rules. All six outputs preserve a definite prior review."""
from typing import NamedTuple
class Observation(NamedTuple):
    local:int|None
    radio:int|None
    reference:int|None
    track_x:int|None
    packet_x:int|None
    log:str
METHODS=('review','journal','prior','time4','near4','aligned')
SPEED_BOUND=320000   # micrometres per second
POSITION_BOUND=3000000   # micrometres
def sign(a,b,z):
    if a is None or b is None or z is None:return 0
    if min(a,b)-z>SPEED_BOUND:return 1
    if z-max(a,b)>SPEED_BOUND:return -1
    return 0
def agree(votes):
    return votes[0] if votes and votes[0] and all(v==votes[0] for v in votes) else 0
def detail(x,i):
    if not 3<=i<=7:raise ValueError('reference outside last five ticks')
    ref=x[i]
    signs=[];near=[];possible=[]
    for j in range(i,i-4,-1):
        p=x[j]
        signs.append(sign(p.local,p.radio,ref.reference))
        match=None if p.track_x is None or ref.packet_x is None else abs(p.track_x-ref.packet_x)<=POSITION_BOUND
        near.append(match)
        if match is not False:possible.append(signs[-1])
    all_ages=agree(signs)
    return (agree(signs[:2]),all_ages,all_ages if any(near) else 0,
            agree(possible) if any(near) else 0),near,signs
def decide(base,x):
    if len(x)!=8 or any(p.log not in ('Y','N','?') for p in x):raise ValueError('eight typed reports required')
    if base!='unknown':return (base,)*6
    entries=''.join(p.log for p in x[3:])
    silence=(x[-1].local is not None and 'Y' not in entries and 'NN' in entries and all(p.radio is None for p in x[3:]))
    if silence:return ('unknown',)+('outage',)*5
    # A three-vote claim needs at least three reference slots.
    if sum(t.reference is not None for t in x[3:])<3:return ('unknown',)*6
    votes=zip(*(detail(x,i)[0] for i in range(3,8)))
    return ('unknown','unknown',*('shared' if v.count(1)>=3 or v.count(-1)>=3 else 'unknown' for v in votes))
