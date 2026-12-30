"""An at-most-one-change reference model. No gap assumption on primary faults."""
from checkpoint import prepare,decide,Contract,U,S


def alternatives(packets,k,base=None,left=None,right=None):
    """Return the surviving support intervals, preserving both if disjoint."""
    if k not in (10,20,30,40,50):
        raise ValueError('Expected a one-second checkpoint within the block')
    if base is None:
        base=prepare(packets,'bounded')[k]
    if base.state!='ok':
        return ()
    if left is None:
        left=prepare([p for p in packets if p.slot<=k])[k]
    if right is None:
        right=prepare([p for p in packets if p.slot>=k])[k]
    choices=[]
    for e in [left,right]:
        if e.state=='no_target_packets':
            return (base,)
        if e.state not in ('ok','bad_position','bad_speed'):
            return ()
        if e.state=='ok':
            low=max(base.low,e.low)
            high=min(base.high,e.high)
            if low<=high:
                choices.append(e._replace(low=low,high=high))
    return tuple(choices)


def classify(earlier,local,radio,options):
    if earlier!=U or not options:
        return earlier
    if all(decide(earlier,local,radio,e)==S for e in options):
        return S
    return earlier


def review(earlier,local,radio,packets,t,*,contract=Contract(),at_most_one_change=False):
    if earlier!=U or not all([contract.lane_and_pair,contract.clocks,
                contract.bounded_measurements,contract.simulated_sources,at_most_one_change]):
        return earlier
    return classify(earlier,local,radio,alternatives(packets,t))
