"""Inference from visible observations only. Fixed-point SI microunits at 10 Hz."""
from typing import NamedTuple

E=1_500_000                  # position uncertainty per endpoint, micrometres
DIST=10*(2*E+120_000)        # tenths of a micrometre
INC=450_001                  # maximum per-tick change in speed
LOCAL=120_000
REF=200_000
BIAS=1_000_000
U,S='unknown','shared'


class Packet(NamedTuple):
    slot: int                # 1..50 in the logging block
    stamp: int | None        # acquisition tick relative to the same block
    x: int
    y: int
    speed: int


class Evidence(NamedTuple):
    low: int                 # lower and upper bounds on target speed at the checkpoint
    high: int
    bias_min: int
    bias_max: int
    state: str
    used: int


class Contract(NamedTuple):
    lane_and_pair: bool=False
    clocks: bool=False
    bounded_measurements: bool=False
    simulated_sources: bool=False
    fixed_offset: bool=False


def invalid(status,count=0):
    return Evidence(0,-1,0,-1,status,count)


def prepare(packets,mode='block',track=None):
    """Return intervals indexed by checkpoint slot. No supplied target classification.

    The fixed target lane is y=0. Each alternative lane is at least 3.6 m away.
    A missing moving track never supplies positive evidence. Where explicitly
    provided, a position conflict vetoes the whole block.
    """
    if mode not in ('block','bounded','untimed'):
        raise ValueError('Unknown reference model')
    samples=[]
    seen=set()
    def stop(reason):
        return [invalid(reason,len(samples))]*51
    for p in packets:
        if (any(type(v) is not int for v in (p.slot,p.x,p.y,p.speed))
                or not 1<=p.slot<=50 or p.slot in seen):
            return stop('bad_packet')
        seen.add(p.slot)
        if abs(p.y)>E:
            continue
        if mode!='untimed' and (type(p.stamp) is not int or not p.slot-3<=p.stamp<=p.slot):
            return stop('missing_time')
        if track is not None:
            if mode=='untimed':
                raise ValueError('Track veto requires acquisition ticks')
            point=track.get(p.stamp)
            if point is not None:
                tx,ty=point
                if abs(tx-p.x)>2*E or abs(ty-p.y)>2*E:
                    return stop('track_conflict')
        samples.append(p)
    if not samples:
        return stop('no_target_packets')
    if mode=='untimed':
        def free(k):
            a=max(p.speed-REF-BIAS-INC*max(abs(k-p.slot),abs(k-p.slot+3)) for p in samples)
            b=min(p.speed+REF+BIAS+INC*max(abs(k-p.slot),abs(k-p.slot+3)) for p in samples)
            if max(0,a)>b:
                return invalid('bad_speed',len(samples))
            return Evidence(max(0,a),b,-BIAS,BIAS,'ok',len(samples))
        return [free(k) if k%10==0 else invalid('not_checkpoint') for k in range(51)]
    # Indices 0..52 represent possible acquisition ticks -2 through 50.
    common=mode=='block'
    noise=REF if common else REF+BIAS
    lower=[-BIAS if common else 0]*53
    upper=[10**18]*53
    points={}
    for p in samples:
        j=p.stamp+2
        lower[j]=max(lower[j],p.speed-noise)
        upper[j]=min(upper[j],p.speed+noise)
        if common:
            small,large=points.get(j,(p.x,p.x))
            points[j]=min(p.x,small),max(p.x,large)
    for step,r in ((1,range(1,53)),(-1,range(51,-1,-1))):
        for j in r:
            lower[j]=max(lower[j],lower[j-step]-INC)
            upper[j]=min(upper[j],upper[j-step]+INC)
    if any(a>b for a,b in zip(lower,upper)):
        return stop('bad_speed')
    bot,top=(-BIAS,min(BIAS,min(upper))) if common else (0,0)
    if common:
        # Bound the common error by every complete displacement. Repeated
        # acquisition ticks tighten each endpoint and contribute no duration.
        lp,hp=[],[]
        sl=sh=0
        for a,b in zip(lower,upper):
            sl+=a
            sh+=b
            lp.append(sl)
            hp.append(sh)
        endpoints=sorted(points)
        for ix,j in enumerate(endpoints):
            jmin,jmax=points[j]
            if jmax-jmin>2*E:
                return stop('bad_position')
            for i in endpoints[:ix]:
                n=j-i
                if n>50:
                    continue
                imin,imax=points[i]
                # Largest start and smallest end give the largest lower bound.
                low=lp[j]-lp[i]-10*(jmin-imax)-DIST
                high=hp[j]-hp[i]-10*(jmax-imin)+DIST
                # Round outward so even a non-integral offset stays admissible.
                bot=max(bot,low//n)
                top=min(top,-((-high)//n))
            if bot>top:
                return stop('bad_position')
    return [Evidence(max(0,lower[i]-top),upper[i]-bot,
                     bot if common else -BIAS,top if common else BIAS,'ok',len(samples))
            for i in range(2,53)]


def decide(earlier,local,radio,ref,*,allow_missing_radio=False):
    """Internal evaluator. The caller validates the information assumptions."""
    if earlier!=U or ref.state!='ok' or ref.low>ref.high:
        return earlier
    if type(local) is not int or (radio is None and not allow_missing_radio):
        return earlier
    if radio is not None and type(radio) is not int:
        return earlier
    other=radio if radio is not None else local
    lower=max(0,max(local,other)-LOCAL)
    upper=min(local,other)+LOCAL
    if lower>upper:
        return earlier
    return S if upper<ref.low or lower>ref.high else U


def review(earlier,local,radio,packets,t,*,contract=Contract(),track=None,prefix=False):
    """Conservative entry point. Return earlier answer, or a new conditional claim.

    No assumptions are enabled by default. With unknown timestamps we ignore any
    stamps and use the 0..3-tick range supplied by the measurement contract.
    Set fixed_offset only with independent support for five-second persistence.
    """
    if earlier!=U or not all((contract.lane_and_pair,contract.bounded_measurements,contract.simulated_sources)):
        return earlier
    if t not in (10,20,30,40,50):
        raise ValueError('Checkpoint must be a one-second slot in this block')
    method='untimed' if not contract.clocks else 'block' if contract.fixed_offset else 'bounded'
    if track is not None and not contract.clocks:
        return earlier
    use=[p for p in packets if p.slot<=t] if prefix else packets
    e=prepare(use,method,track)[t]
    return decide(earlier,local,radio,e)
