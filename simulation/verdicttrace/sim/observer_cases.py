"""Isolated generation of additional physical observations for matched scenarios."""
from dataclasses import dataclass
from pathlib import Path
from .. import ghosttrace
from ..io import canonical
from . import history_cases as gen, history_study, history_view, motion, scenes, study, fleet

SEEDS = (731041, 731042, 731043)
MODES = ("independent", "one_missing", "two_missing", "two_late", "severe_noise",
         "shared", "three_copies", "hidden")
KINDS = ("blind_lag", "blind_twin")
ROOT = Path(__file__).resolve().parents[2]
# Check against an independent copy of the history-study anchors.
OLD_PIN = "bc2307f4c06983ebeef8c6c42528b4915e579e360a2667e8e0dea773edb65e3e"
OLD_KEY = "d436c64f83ca1b7d0992b1e97549552e3fa4436f24ece36c51ec6bc1ac2a72d8"
STATE_SD = {"brake": .08, "turn": .13}


@dataclass(frozen=True)
class Pair:
    drive: scenes.Drive
    worlds: tuple


def historical_ids():
    """Select disagreement cases only after exact reconstruction of their signed rows."""
    signed = ghosttrace.read_verified(ROOT/"history_reference", pin=OLD_PIN, public_key=OLD_KEY)
    cfg = history_study.design()
    if canonical(signed[0]) != canonical(cfg):
        raise ValueError("history configuration changed")
    first = dict(cfg, seeds=[gen.SEEDS[0]])
    rebuilt, samples = history_study.experiment(first)
    n = gen.GROUPS
    if (canonical(signed[1:n+1]) != canonical(rebuilt[1:-1])
            or signed[-1]["answer_digests"][:n] != rebuilt[-1]["answer_digests"]
            or signed[-1]["labels"] != rebuilt[-1]["labels"]):
        raise ValueError("history group replay failed")
    keep = {r.event for r in samples[0] if history_view.changed(r) and r.family in KINDS}
    if len(keep) != 426:
        raise ValueError("historical pair count changed")
    return keep


def group_pairs(seed, group, selected=None):
    """Only the simulator chooses the two latent worlds. Both share input histories."""
    pairs = {}
    for c in gen.cases(seed, group):
        if c.family not in KINDS:
            continue
        if selected is None:
            # Each axis sees both gaps in both stress profiles over a full schedule.
            block = group // 6
            gap = 100 + 100 * ((block + block//2 + motion.AXES.index(c.axis)) % 2)
            if (c.gap, c.offset) != (gap, 0):
                continue
        elif c.event not in selected:
            continue
        pairs.setdefault((c.axis, c.gap, c.offset), {})[c.family] = c
    for (axis, _, _), cases in pairs.items():
        if set(cases) != set(KINDS):
            raise ValueError("unpaired observation")
        a, b = (cases[k] for k in KINDS)
        if (a.local, a.radio, a.channel) != (b.local, b.radio, b.channel):
            raise ValueError("the two original views or channels differ")
        yield Pair(scenes.Drive(seed, group, axis, study.profile(group)), (a,b))


def registry(mode):
    if mode not in MODES:
        raise ValueError("unknown condition")
    if mode == "shared":
        return dict.fromkeys(fleet.SLOTS, "common")
    if mode == "three_copies":
        return {m: "common" if m != "D" else "D" for m in fleet.SLOTS}
    return {m: m for m in fleet.SLOTS}


def measurement(drive, kind, source, severe=False):
    """Generate a separate noisy state difference using two physical sample times."""
    if kind not in ("active", "calm"):
        raise ValueError("invalid physical track")
    trace = {t: state for t, _, state, _ in drive.trajectories[kind]}
    rng = scenes.rng("observer-1", drive.base, source)
    sd = STATE_SD[drive.axis] * drive.scale * (3 if severe else 1)
    start, end = (round(trace[t] + rng.gauss(0, sd), 6) for t in (800, 1000))
    rate = round(motion.SIGN[drive.axis] * (end - start) / .2, 6)
    return dict(start=start, end=end, rate=rate)


def sensors(drive, kind, mode):
    """Common errors affect physical estimates before any identity signs a claim."""
    if mode not in MODES:
        raise ValueError("unknown condition")
    result = {}
    for m in fleet.SLOTS:
        if (mode == "one_missing" and m == "D") or (mode == "two_missing" and m in "CD"):
            continue
        copied = mode in ("shared", "hidden") or (mode == "three_copies" and m != "D")
        reading = measurement(drive, "active" if copied else kind, "common" if copied else m,
                              severe=mode=="severe_noise")
        delay = scenes.rng("observer-delay", drive.base, m).randint(8,38)
        arrival = 1041 if mode == "two_late" and m in "CD" else 1000+delay
        result[m] = dict(**reading, arrival=arrival)
    return result
