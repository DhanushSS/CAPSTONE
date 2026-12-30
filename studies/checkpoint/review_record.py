"""Run a recorded checkpoint after its reference block has closed. Standard library only."""
from typing import NamedTuple
from checkpoint import U, S, Contract, decide, prepare
from one_change import alternatives, classify


class Review(NamedTuple):
    label: str
    evidence: str
    extra_wait_ms: int
    intervals: tuple


def inspect(earlier,local,radio,arrival_ms,packets,k,*,contract=Contract(),
            one_switch=False,late=False,track=None):
    """Timing is relative to the checkpoint. The standard radio deadline is 100 ms.

    The optional extra second is for the ORIGINAL radio sample. The caller must
    pair it with the correct checkpoint. The target reference block is assumed
    available by its last report plus 100 ms. The returned delay is a reporting
    budget for the evidence used, rather than a CPU benchmark.
    """
    if earlier!=U:
        return Review(earlier,'earlier_decision',0,())
    if k not in (10,20,30,40,50):
        raise ValueError('Invalid checkpoint slot')
    if not all((contract.simulated_sources,contract.lane_and_pair,
                contract.bounded_measurements,contract.clocks)):
        return Review(U,'insufficient_contract',0,())
    if type(local) is not int or type(radio) is not int or type(arrival_ms) is not int:
        return Review(U,'missing_primary',0,())
    if not 0<=arrival_ms<=(1100 if late else 100):
        return Review(U,'radio_unavailable',0,())
    wait=max(100*(50-k),arrival_ms-100)
    if min(local,radio)<-120000 or abs(local-radio)>240000:
        return Review(U,'incompatible_primary',wait,())
    if one_switch and contract.fixed_offset:
        raise ValueError('Choose one of the two offset models')
    if one_switch:
        base=prepare(packets,'bounded',track)[k]
        if base.state!='ok':
            return Review(U,base.state,wait,())
        allowed=alternatives(packets,k,base=base)
        policy='one_change'
    else:
        policy='fixed_offset' if contract.fixed_offset else 'bounded'
        e=prepare(packets,'block' if contract.fixed_offset else 'bounded',track)[k]
        if e.state!='ok':
            return Review(U,e.state,wait,())
        allowed=(e,)
    if not allowed:
        return Review(U,'inconsistent_reference',wait,())
    label=classify(earlier,local,radio,allowed)
    return Review(label,policy if label==S else 'overlapping_intervals',wait,
                  tuple((e.low,e.high) for e in allowed))


if __name__=='__main__':
    # The same pair is missing at 100 ms but received at 220 ms.
    from checkpoint import Packet
    ref=[Packet(i,i,i*2100000,0,21000000) for i in range(1,51)]
    trust=Contract(True,True,True,True,False)
    for allow in (False,True):
        print(inspect(U,16000000,16000000,220,ref,50,contract=trust,late=allow))
