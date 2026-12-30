"""Full-record variant for a constant additive error in the extra distance channel."""
from dataclasses import dataclass
import evidence as ev

MAX_BIAS = 1_250_000
BAD_SECONDS = 24
HALF = 10 * (ev.DISTANCE + ev.TRAVEL + ev.LOCAL)


@dataclass(frozen=True)
class Fit:
    # All bounds are in tenths of a micrometre per one-second distance reading.
    low: int
    high: int
    used: int
    intervals: tuple
    status: str


def residuals(local,travel):
    if len(local)!=1201:
        raise ValueError("Calibration needs one complete two-minute recording")
    for t,distance in travel.items():
        if type(t) is not int or not 10<=t<=1200 or t%10:
            raise ValueError("Bad closing tick")
        if distance is None:
            continue
        if type(distance) is not int:
            raise ValueError("Bad distance observation")
        values = local[t-9:t+1]
        if None in values:
            continue
        if any(type(x) is not int for x in values):
            raise ValueError("Bad local observation")
        if min(values) < -ev.LOCAL:
            continue
        r = 10*distance - sum(values)
        yield t, r-HALF, r+HALF


def fit(rows,budget):
    """If the budget is met, a true constant offset survives both endpoint trims."""
    if type(budget) is not int or not 0<=budget<=120:
        raise ValueError("Specify the maximum number of contaminated seconds")
    values = tuple(rows)
    if len({r[0] for r in values})!=len(values):
        raise ValueError("Duplicate second")
    n = len(values)
    bound = 10*MAX_BIAS
    if n<=budget:
        return Fit(-bound,bound,n,(),"too_few")
    lower = sorted(x for _,x,_ in values)
    upper = sorted(y for _,_,y in values)
    low = max(-bound,lower[-1-budget])
    high = min(bound,upper[budget])
    if low>high:
        return Fit(low,high,n,(),"inconsistent")
    support = tuple(ev.Support(t-9,t,"distance") for t,x,y in values if x>high or y<low)
    if len(support)>budget:
        return Fit(low,high,n,(),"over_budget")
    return Fit(low,high,n,support,"ok")


def inspect_record(previous,tick,local_stream,radio_stream,reports,travel,*,
                   contract=ev.Assumptions(),constant_bias=False,budget=None):
    """Return the ordinary rule unless the caller explicitly authorizes calibration.

    When enabled, use the complete log without assuming a clean extra distance
    channel. This interface uses the original 100 ms primary deadlines.
    """
    if previous!=ev.UNKNOWN:
        return ev.Review(previous,"earlier",(),0)
    if not constant_bias or budget is None or not contract.local_bounds_and_sources:
        return ev.inspect(previous,tick,local_stream,radio_stream,reports,travel,contract=contract)
    if contract.separate_distance_bound:
        raise ValueError("Choose either clean or constant-bias travel")
    if type(tick) is not int or not 1<=tick<=1200:
        raise ValueError("Invalid checkpoint")
    local = ev.received(local_stream,100)
    model = fit(residuals(local,travel),budget)
    items = model.intervals
    if contract.radio_and_reference_bounds and contract.acquisition_and_pairing:
        radio = ev.received(radio_stream,100)
        items += ev.speed_support(local,radio,ev.reference_bounds(reports,1200))
    result = ev.Index(items).review(previous,tick,contract.healthy_gap_ticks)
    # In this implementation every new review waits for the end of the log.
    return result._replace(wait_ms=(1200-tick)*100, reason="full_record/"+result.reason)
