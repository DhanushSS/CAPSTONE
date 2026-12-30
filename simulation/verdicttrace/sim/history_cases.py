"""Matched software controls for the local-history study. No device access."""
from dataclasses import dataclass, replace
from . import scenes, study
from .motion import AXES, EVENT_MS

SEEDS = (612031, 612032, 612033)
GROUPS = 60
GAPS = (100, 200, 300, 500)
OFFSETS = (-40, 0, 40)
SCHEDULE = ((0, 0),) + tuple((g, c) for g in GAPS for c in OFFSETS)
FAMILIES = {
    "genuine": "valid", "sudden_lag": "valid", "state_lag": "valid",
    "blind_lag": "valid", "lane_change": "valid", "other_actor": "valid",
    "position_shift": "valid", "no_local": "valid", "radio_late": "valid",
    "brief": "misleading", "sustained": "misleading", "blind_twin": "misleading",
    "plausible": "misleading", "shared_error": "misleading", "bias": "fault",
}


@dataclass(frozen=True)
class Case:
    event: str
    group: int
    axis: str
    profile: str
    gap: int
    offset: int
    family: str
    local: tuple
    radio: tuple
    channel: dict


def shift(track, gap, offset):
    """Gap is a physical truncation. Stamp and arrival are different clocks."""
    if (gap, offset) not in SCHEDULE:
        raise ValueError("unknown timing condition")
    if not gap:
        return track
    return tuple(replace(x, t=x.t + offset, seen=x.seen + 40) for x in track
                 if x.t <= EVENT_MS - gap and x.t + offset >= 0)


def alternatives(d):
    active, quiet = d.stream("active", "local"), d.stream("calm", "local")
    genuine, calm = d.stream("active", "radio"), d.stream("calm", "radio")

    def lagged(stream):
        return tuple(replace(x, state=y.state) for x, y in zip(stream, calm, strict=True))

    lag = lagged(genuine)
    changed = tuple(replace(x, lane=x.lane + 1) if x.t < EVENT_MS else x for x in active)
    yield "genuine", active, genuine
    yield "sudden_lag", d.stream("abrupt", "local"), lagged(d.stream("abrupt", "radio"))
    yield "state_lag", active, lag
    yield "blind_lag", quiet, lag
    yield "lane_change", changed, lag
    yield "other_actor", d.stream("calm", "local", other=True), lag
    yield "position_shift", tuple(replace(x, position=x.position + 6) for x in quiet), lag
    yield "no_local", (), genuine
    yield "radio_late", active, d.stream("active", "radio", "late")
    yield "brief", quiet, d.stream("calm", "radio", "bad_rate")
    yield "sustained", quiet, tuple(replace(x, rate=d.rate) if x.t >= 600 else x for x in calm)
    # Deliberately equal sensor streams in two different constructed worlds.
    yield "blind_twin", quiet, lag
    yield "plausible", quiet, genuine
    yield "shared_error", active, genuine
    yield "bias", quiet, tuple(replace(x, rate=round(x.rate + d.rate * max(0, x.t-500)/500, 5))
                               for x in calm)


def common_noise(d):
    """Share one extra state/rate disturbance per tick across both sensors."""
    if d.profile != "stress":
        return lambda rows: rows
    r = scenes.rng(d.base, "common")
    state_sd, rate_sd = (.035, .16) if d.axis == "brake" else (.070, .30)
    errors = {t: (r.gauss(0, state_sd), r.gauss(0, rate_sd))
              for t in range(0, EVENT_MS+1, 100)}

    def apply(rows):
        return tuple(replace(s, state=round(s.state+errors[s.t][0], 5),
                             rate=round(s.rate+errors[s.t][1], 5)) for s in rows)
    return apply


def cases(seed, group):
    for axis in AXES:
        d = scenes.Drive(seed, group, axis, study.profile(group))
        noise = common_noise(d)
        idx = (group + AXES.index(axis)*3) % len(scenes.CHANNELS)
        channel = dict(mode=scenes.CHANNELS[idx], delay_ms=d.delay)
        pairs = [(f, noise(l), noise(r)) for f, l, r in alternatives(d)]
        if tuple(f for f, _, _ in pairs) != tuple(FAMILIES):
            raise ValueError("scenario list changed")
        for gap, offset in SCHEDULE:
            for family, left, right in pairs:
                yield Case(scenes.key("history-1", d.base, gap, offset, family), group,
                           axis, d.profile, gap, offset, family,
                           shift(left, gap, offset), right, channel)
