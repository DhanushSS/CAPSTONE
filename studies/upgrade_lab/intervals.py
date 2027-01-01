"""Offline consistency tests. Inputs are observations and admissible error bounds only."""
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bias'))
from drift import Support, project, flags, AMP, E, Q, RHO, INF


def reachable(lo, hi, budget, rate):
    """Bias intervals at each checkpoint for paths with at most k resets."""
    if lo.ndim != 2 or lo.shape != hi.shape or budget < 0 or rate < 0 or not lo.shape[1]:
        raise ValueError('Invalid interval problem')
    n, length = lo.shape
    lower = np.empty((length, budget+1, n), dtype=np.int64)
    upper = np.empty_like(lower)
    lower[0] = lo[:,0]
    upper[0] = hi[:,0]
    for t in range(1, length):
        alive = lower[t-1] <= upper[t-1]
        left = np.where(alive, lower[t-1]-rate, INF)
        right = np.where(alive, upper[t-1]+rate, -INF)
        # A feasible prefix with a spare reset permits the full current interval.
        left[1:] = np.where(alive[:-1], -INF, left[1:])
        right[1:] = np.where(alive[:-1], INF, right[1:])
        lower[t] = np.maximum(lo[:,t], left)
        upper[t] = np.minimum(hi[:,t], right)
    return lower, upper


def bias_possible(lo, hi, allowed_low, allowed_high, budget=2, rate=RHO):
    """Intersect every allocation of the reset budget across past and future."""
    forward_lo, forward_hi = reachable(lo,hi,budget,rate)
    back_lo, back_hi = reachable(lo[:,::-1],hi[:,::-1],budget,rate)
    lower = np.maximum(forward_lo, back_lo[::-1,::-1])
    upper = np.minimum(forward_hi, back_hi[::-1,::-1])
    supported = (lower <= upper).any(axis=1).T
    left = np.maximum(lower, allowed_low.T[:,None,:])
    right = np.minimum(upper, allowed_high.T[:,None,:])
    return (left <= right).any(axis=1).T, supported


def budget_flags(base, aux, pair, opened, budget=2):
    """Conservative outer approximation. A feasible point does not prove a good sensor."""
    speed = project(base, aux, 2*AMP)
    wide = flags(pair, speed, opened)
    def bias_range(low, high):
        return (np.where(aux == INF, -AMP, np.maximum(-AMP, aux-E-high)),
                np.where(aux == INF, AMP, np.minimum(AMP, aux+E-low)))
    lo,hi = bias_range(speed.low, speed.high)
    a,b = bias_range(np.maximum(pair.low, speed.low), np.minimum(pair.high, speed.high))
    possible, supported = bias_possible(lo,hi,a,b,budget)
    conflict = opened & pair.ok & speed.ok & supported & ~possible
    return wide | conflict, (speed.ok & supported)[:,0]


def inertial_bounds(base, distances, changes, present, error):
    """Constrain endpoint speed with noisy 10 Hz speed differences and 1 s travel."""
    if changes.shape != (*base.low.shape,10) or present.shape != base.low.shape:
        raise ValueError('Each second needs ten increments and a presence mask')
    if error < 0 or distances.shape != base.low.shape:
        raise ValueError('Invalid distance or velocity-change bound')
    # Ten times the endpoint velocity. The independent travel error is at most
    # 0.20 m and the ten-tick numerical integration discrepancy at most 0.12 m.
    measured = 10*distances + changes @ np.arange(10,dtype=np.int64)
    margin = 10*320000 + 45*error
    use = present & (distances != INF)
    low = np.where(use, np.maximum(base.low, (measured-margin)//10), base.low)
    high = np.where(use, np.minimum(base.high, (measured+margin+9)//10), base.high)
    step = changes.sum(axis=2)
    dl = np.where(present, np.maximum(-10*Q,step-10*error), -10*Q)
    dh = np.where(present, np.minimum(10*Q,step+10*error), 10*Q)
    for t in range(1,low.shape[1]):
        low[:,t] = np.maximum(low[:,t],low[:,t-1]+dl[:,t])
        high[:,t] = np.minimum(high[:,t],high[:,t-1]+dh[:,t])
    for t in range(low.shape[1]-1,0,-1):
        low[:,t-1] = np.maximum(low[:,t-1],low[:,t]-dh[:,t])
        high[:,t-1] = np.minimum(high[:,t-1],high[:,t]-dl[:,t])
    valid = base.ok & (low<=high).all(axis=1,keepdims=True)
    return Support(np.where(valid,low,0),np.where(valid,high,0),valid)
