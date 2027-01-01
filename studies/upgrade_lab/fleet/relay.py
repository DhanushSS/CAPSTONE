"""Offline peer corroboration with explicit time and provenance restrictions."""
from bisect import insort, bisect_left
from collections import deque,defaultdict
import numpy as np

NS=1_000_000_000
WINDOW=5*NS

def peer_levels(active,receiver,stamp):
    # Active holds (-score, index, receiver, sent). For two reports, two distinct
    # receivers and two distinct source timestamps suffice for a matching.
    first_rx=first_stamp=None
    receiver_score=both=0.
    two_rx=two_stamp=False
    for minus,_,rx,ts in active:
        if rx==receiver or ts>=stamp:
            continue
        if first_rx is None:
            first_rx,first_stamp=rx,ts
            continue
        if not two_rx and rx!=first_rx:
            two_rx=True
            receiver_score=-minus
        if ts!=first_stamp:
            two_stamp=True
        if two_rx and two_stamp:
            both=-minus
            break
    return receiver_score,both

def relay(meta,conf,cut,delay_ms,window=WINDOW):
    """Rows hold receive time, send time, alias and receiver. Neither labels nor sender IDs."""
    if delay_ms<=0 or window<=0 or len(meta)!=len(conf):
        raise ValueError('Need aligned records and positive delays')
    result=np.zeros((3,len(meta)))
    wait=delay_ms*1000000
    by_alias=defaultdict(list)
    for i,(_,_,alias,_) in enumerate(meta):
        by_alias[alias].append(i)
    for ids in by_alias.values():
        ids.sort(key=lambda i:meta[i][0])
        pending=deque()
        arrivals=deque()
        active=[]
        own=defaultdict(deque)
        for i in ids:
            now,sent,_,receiver=meta[i]
            while pending and pending[0][0]+wait<=now:
                t,entry=pending.popleft()
                insort(active,entry)
                arrivals.append((t,entry))
            while arrivals and arrivals[0][0]<now-window:
                _,entry=arrivals.popleft()
                j=bisect_left(active,entry)
                if active.pop(j)!=entry:
                    raise RuntimeError("Relay expiration mismatch")
            prior=own[receiver]
            while prior and prior[0][0]<now-window:
                prior.popleft()
            result[0,i]=max((p for t,ts,p in prior if ts<sent and t<now),default=0.)
            result[1,i],result[2,i]=peer_levels(active,receiver,sent)
            if conf[i]>=cut:
                pending.append((now,(-float(conf[i]),i,receiver,sent)))
                prior.append((now,sent,conf[i]))
    return dict(carry=result[0],naive=result[1],distinct=result[2],combined=np.maximum(result[0],result[2]))
