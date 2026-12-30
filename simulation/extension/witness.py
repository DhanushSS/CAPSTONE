"""Optional, positive-only advisory evidence from synchronized virtual measurements."""
from math import isfinite
from advisory import SD, SLOTS, min_scatter

METHODS=("one","quorum","checked")
def direction(local,remote,observer,margin):
    """Require the same direction against both streams at both time points."""
    if any(len(v)!=2 or any(not isfinite(q) for q in v) for v in (local,remote,observer)):
        raise ValueError("invalid timed state")
    d=[z-x for pairs in (local,remote) for x,z in zip(pairs,observer,strict=True)]
    return 1 if min(d)>margin else (-1 if max(d)<-margin else 0)

def check(local,remote,packets,axis,cut):
    """Only for unresolved normal/shared suggestions with two timely primary samples."""
    if axis not in SD or not isfinite(cut) or not 0<cut<10 or not set(packets)<=set(SLOTS):
        raise ValueError("invalid observer group")
    admitted={}
    for m,(delay,pair) in packets.items():
        if type(delay) is not int or delay<0:
            raise ValueError("invalid packet delay")
        if delay<=40:
            admitted[m]=pair
    votes={m:direction(local,remote,v,5.*SD[axis]) for m,v in admitted.items()}
    agree=any(list(votes.values()).count(v)>=3 for v in (-1,1))
    all_here=len(admitted)==4
    value=min_scatter([[z/SD[axis] for z in admitted[m]] for m in SLOTS]) if all_here else None
    return dict(one=bool(votes.get("A")),quorum=agree,
                checked=bool(agree and all_here and value>cut),timely=len(admitted),
                score=None if value is None else round(value,9),votes=votes)

def add_evidence(original,local,remote,packets,axis,cut):
    """Use only optional additional measurements. Preserve prior definite answers."""
    if (original["answer"]!="unknown" or original["reason"]!="ambiguous"
            or original["forced"] not in ("normal","shared") or local is None or remote is None):
        return original["answer"]
    return "shared" if check(local,remote,packets,axis,cut)["checked"] else "unknown"
