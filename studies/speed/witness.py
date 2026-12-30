"""Construct alternative healthy-primary worlds using only observations."""
E = 1_500_000
PRIMARY = 120_000
REFERENCE = 200_000
EXTRA = 1_000_000


def tighten(points, t, x, lo, hi):
    """Pairwise intersection constraints on the initial x interval.

    10*x_true(t) = x0_tenths + t*v. For two measured positions,
    |10*(x_t - x_s) - (t-s)*v| <= 20*E. No floating-point rounding.
    """
    for s, z in points:
        dt, dx = t-s, 10*(x-z)
        if dt < 0:
            dt, dx = -dt, -dx
        if dt == 0:
            if abs(dx) > 20*E:
                return None
        else:
            lo = max(lo, -((20*E-dx)//dt))
            hi = min(hi, (dx+20*E)//dt)
        if lo > hi:
            return None
    return lo, hi


def construct(rows, fixed=None):
    """A returned witness fits a constant-motion target with a common bias."""
    if len(rows) != 8 or fixed is not None and abs(fixed) > EXTRA:
        raise ValueError('Invalid window or bias')
    prim = [p[f] for p in rows for f in ('local','radio') if p[f] is not None]
    refs = [p['reference'] for p in rows if p['reference'] is not None]
    ys = [p[f] for p in rows for f in ('track_y','packet_y') if p[f] is not None]
    if not prim or not refs or not ys or max(ys)-min(ys) > 2*E:
        return None
    low_z, high_z = max(refs)-REFERENCE, min(refs)+REFERENCE
    if low_z > high_z:
        return None
    low = max(0, max(prim)-PRIMARY, low_z-(EXTRA if fixed is None else fixed))
    high = min(min(prim)+PRIMARY, high_z-(-EXTRA if fixed is None else fixed))
    if low > high:
        return None
    points = []
    for i, p in enumerate(rows):
        if p['track_x'] is not None:
            narrowed = tighten(points, i, p['track_x'], low, high)
            if narrowed is None:
                return None
            low, high = narrowed
            points.append((i,p['track_x']))
    packets = [(i,p['packet_x']) for i,p in enumerate(rows) if p['packet_x'] is not None]
    if not packets:
        return None

    def assign(idx, lo, hi, obs, lags):
        if idx == len(packets):
            v = (lo+hi)//2
            left = max(10*(x-E)-j*v for j,x in obs)
            right = min(10*(x+E)-j*v for j,x in obs)
            assert left <= right
            bias = fixed if fixed is not None else max(low_z-v, min(0, high_z-v))
            return dict(speed=v, bias=bias, x0_tenths=(left+right)//2,
                        y=(max(ys)+min(ys))//2, lags=lags)
        i, x = packets[idx]
        for lag in (0,1):
            j = i-lag
            interval = tighten(obs, j, x, lo, hi)
            if interval is None:
                continue
            times = lags.copy()
            times[i] = lag
            answer = assign(idx+1, *interval, obs+[(j,x)], times)
            if answer is not None:
                return answer
        return None
    return assign(0, low, high, points, [None]*8)


def find_world(rows):
    for b in (-EXTRA, EXTRA, 0, None):
        w = construct(rows, b)
        if w:
            return w
    return None
