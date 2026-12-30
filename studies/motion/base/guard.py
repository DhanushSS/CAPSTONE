"""Conditional speed claims. Integer inputs only. No truth, IDs, scenario or timing metadata."""
NOMINAL = 320_000
LIMIT = 1_320_000
EPSILON = 1_500_000
MIN_DISTANCE = 3_600_000
UNKNOWN = 'unknown'
SHARED = 'shared'


def compare_rules(rows):
    """Return nominal, wide, guarded results assuming the stated two-track bounds.

    The caller must establish applicability. Only unresolved cases reach this hook.
    Every pair in the data contract is present or missing together.
    """
    if len(rows) != 8:
        raise ValueError('Expected 8 observations')
    lateral = [r['track_y'] for r in rows if r['track_y'] is not None]
    if not lateral or max(lateral) - min(lateral) > 2*EPSILON:
        return UNKNOWN, UNKNOWN, UNKNOWN
    low = max(lateral) - EPSILON
    high = min(lateral) + EPSILON
    votes = {-1: [], 1: []}
    for i in range(3, 8):
        packet = rows[i]
        z, px, py = packet['reference'], packet['packet_x'], packet['packet_y']
        if None in (z, px, py):
            continue
        possible = []
        matched = False
        for obs in rows[i-3:i+1]:
            tx, ty = obs['track_x'], obs['track_y']
            if tx is not None and ty is not None:
                if max(abs(px-tx), abs(py-ty)) > 2*EPSILON:
                    continue
                matched = True
            if obs['local'] is None or obs['radio'] is None:
                possible = []
                break
            possible.append((obs['local'] - z, obs['radio'] - z))
        if not possible or not matched:
            continue
        direction = 1 if possible[0][0] > 0 else -1
        margins = [(direction*a, direction*b) for a, b in possible]
        weakest = min(min(a, b) for a, b in margins)
        if weakest <= NOMINAL:
            continue
        # For every possible age, at least one channel must exceed the bound.
        witness = min(max(a, b) for a, b in margins)
        certified = max(py+EPSILON-low, high-py+EPSILON) < MIN_DISTANCE
        votes[direction].append((certified, weakest > LIMIT, witness > LIMIT))

    for group in votes.values():
        if len(group) < 3 or not any(cert for cert, _, _ in group):
            continue
        wide = (sum(w for _, w, _ in group) >= 3 and
                any(cert and w for cert, w, _ in group))
        guarded = any(cert and strong for cert, _, strong in group)
        # There are only five voting slots, so no other sign can reach three.
        return SHARED, SHARED if wide else UNKNOWN, SHARED if guarded else UNKNOWN
    return UNKNOWN, UNKNOWN, UNKNOWN


def review(previous, rows, *, bounds_justified=False, independent_track=False,
           fixed_geometry=False, paired_packet=False, valid_ages=False):
    """Withhold any new speed claim unless all guard assumptions are justified."""
    if previous != UNKNOWN or not all((bounds_justified, independent_track,
                                       fixed_geometry, paired_packet, valid_ages)):
        return previous
    return compare_rules(rows)[2]
