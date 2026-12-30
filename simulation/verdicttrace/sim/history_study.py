"""Offline experiment. Each sealed group commits to a reproducible event stream."""
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from typing import NamedTuple
import csv
import io

from .. import endpoint, ghosttrace
from ..io import canonical, number, write_json
from . import followup, history, motion, study
from . import history_cases as gen

VERSION = "history-1"
METHODS = history.METHODS
LABELS = study.LABELS
TARGET = "200"
CAL_BASE = 51
BOOT_SEED = 93241


class Result(NamedTuple):
    action: str
    joined: bool
    reason: str
    review: bool
    delivery: str


class Row(NamedTuple):
    event: str
    group: int
    axis: str
    profile: str
    gap: int
    offset: int
    family: str
    label: str
    age: int | None
    context: str
    contradicts: bool
    methods: dict


def trial(case, cuts):
    """Inputs to the gate are separated from timing design, labels and delivery."""
    requests, prior = history.decide(case.local, case.radio, case.axis, cuts[case.axis])
    captures, results = {}, {}
    for method, (decision, review) in requests.items():
        if decision.action not in captures:
            captures[decision.action] = endpoint.transport(decision, case.channel)
        delivery = endpoint.reconcile(captures[decision.action])
        results[method] = Result(decision.action, decision.joined, decision.reason, review, delivery)
    # The simulator reuses the same channel for all identical actions on one case.
    observations = [[tuple(vars(x).values()) for x in seq] for seq in (case.local, case.radio)]
    evidence = [case.event, observations, prior.age, prior.reason, prior.contradicts,
                {m: [vars(d), flag] for m, (d, flag) in requests.items()}, case.channel, captures]
    row = Row(case.event, case.group, case.axis, case.profile, case.gap, case.offset,
              case.family, gen.FAMILIES[case.family], prior.age, prior.reason,
              prior.contradicts, results)
    return row, evidence


def design(seeds=gen.SEEDS, groups=gen.GROUPS):
    number(groups, 1, 120)
    if not 1 <= len(seeds) <= 3 or len(set(seeds)) != len(seeds):
        raise ValueError("choose one to three distinct seeds")
    return dict(schema=VERSION, seeds=[number(s, 0, 2**31-1) for s in seeds],
                groups=groups, methods=list(METHODS), primary=TARGET,
                schedule=[list(c) for c in gen.SCHEDULE], families=list(gen.FAMILIES),
                sample_fields=list(motion.Sample.__dataclass_fields__),
                calibration_base=CAL_BASE, cuts=followup.calibration(CAL_BASE))


def experiment(cfg):
    """Keep one group's full traces in memory. Commit to every input and outcome."""
    records, samples, keys = [cfg], [], []
    ids = set()
    for seed in cfg["seeds"]:
        rows = []
        for i in range(cfg["groups"]):
            traces, answers, scored = [], [], []
            for c in gen.cases(seed, i):
                if c.event in ids:
                    raise ValueError("repeated case")
                ids.add(c.event)
                row, trace = trial(c, cfg["cuts"])
                traces.append(trace)
                answers.append([c.event, c.family, row.label])
                scored.append(row)
            if len(scored) != len(motion.AXES)*len(gen.FAMILIES)*len(gen.SCHEDULE):
                raise ValueError("incomplete group")
            records.append(dict(seed=seed, group=i, n=len(scored),
                                trace_digest=ghosttrace.digest(canonical(traces)),
                                row_digest=ghosttrace.digest(canonical(scored))))
            keys.append(ghosttrace.digest(canonical(answers)))
            rows.extend(scored)
        samples.append(rows)
    records.append(dict(labels=gen.FAMILIES, answer_digests=keys))
    return records, samples


def tally(rows):
    counts = {m: {k: Counter() for k in LABELS} for m in METHODS}
    for row in rows:
        for method, result in row.methods.items():
            c = counts[method][row.label]
            c["n"] += 1
            c[result.delivery] += 1
            if result.review:
                c["review"] += 1
            if result.action == "NO_INPUT":
                c["no_input"] += 1
            if result.action == "QUARANTINE":
                c["requested"] += 1
                if result.delivery in ("received", "late"):
                    c["hold_but_arrived"] += 1
    fields = ("n", *study.OUTCOMES, "requested", "hold_but_arrived", "no_input", "review")
    return {m: {k: {f: c[f] for f in fields} for k, c in by_label.items()}
            for m, by_label in counts.items()}


def comparison(rows, method, label):
    """Descriptive paired block differences in percentage points per drive group."""
    sums, sizes = Counter(), Counter()
    added = removed = 0
    for row in rows:
        if row.label != label:
            continue
        change = (int(row.methods[method].delivery == "blocked")
                  - int(row.methods["current"].delivery == "blocked"))
        sizes[row.group] += 1
        sums[row.group] += change
        added += int(change == 1)
        removed += int(change == -1)
    if len(set(sizes.values())) != 1:
        raise ValueError("unbalanced comparison")
    totals = [sums[k] for k in sorted(sizes)]
    n = sum(sizes.values())
    ci = None
    if len(totals) >= 12:
        rng = Random(BOOT_SEED)
        draws = sorted(sum(rng.choices(totals, k=len(totals))) for _ in range(2000))
        ci = [round(draws[k]*100/n, 4) for k in (49, 1949)]
    return dict(n=n, added=added, removed=removed, groups=len(totals),
                difference_pp=round(100*(added-removed)/n, 4), interval_pp=ci)


def breakdown(rows, field):
    sets = defaultdict(list)
    for r in rows:
        sets[str(getattr(r, field))].append(r)
    return {name: tally(part) for name, part in sorted(sets.items())}


def summarize(rows, detailed=True):
    main = tally(rows)
    paired = {m: {k: comparison(rows, m, k) for k in LABELS} for m in METHODS[1:]}
    out = dict(n=len(rows), overall=main, paired=paired)
    if detailed:
        for f in ("profile", "axis", "family", "offset", "gap"):
            out[f] = breakdown(rows, f)
        out["timing"] = {f"{gap}/{off}": tally([r for r in rows if (r.gap, r.offset) == (gap, off)])
                         for gap, off in gen.SCHEDULE}
        out["contexts"] = dict(Counter(r.context for r in rows))
    return out


def criteria(results):
    baseline, target = results[0]["overall"]["current"], results[0]["overall"][TARGET]
    def total(table, key):
        return sum(x[key] for x in table.values())
    checks = dict(
        more_misleading_stops=target["misleading"]["blocked"] > baseline["misleading"]["blocked"],
        no_more_valid_stops=target["valid"]["blocked"] <= baseline["valid"]["blocked"],
        no_more_valid_requests=target["valid"]["requested"] <= baseline["valid"]["requested"],
        no_more_unknown=total(target, "unknown") <= total(baseline, "unknown"),
        no_more_review=total(target, "review") <= total(baseline, "review"),
        repeat_valid_stops=len(results) == 3 and all(
            r["overall"][TARGET]["valid"]["blocked"] <= r["overall"]["current"]["valid"]["blocked"]
            for r in results[1:]))
    return dict(checks=checks, meets_criteria=all(checks.values()))


def recheck(path, pin, public_key=None):
    """Assess information loss on the original on-time histories, without voting."""
    cfg, rows, stats = study.verify_and_grade(Path(path), pin=pin, public_key=public_key)
    cuts = followup.calibration(CAL_BASE)
    limits = {}
    buckets = {limit: defaultdict(list) for limit in history.LIMITS}
    retained = Counter()
    for r in rows:
        local, radio = [tuple(motion.Sample(**s) for s in r[k]) for k in ("local", "radio")]
        axis = r["axis"]
        view = motion.evaluate(radio, axis, cuts[axis]["radio"])
        if not view.series:
            continue
        current = motion.visible(local)
        prior = history.inspect(local, view, axis, cuts[axis])
        for limit in history.LIMITS:
            past = prior.series if prior.eligible(limit) else ()
            retained[limit] += bool(past)
            # No family, labels, outcome, vote, late sample or event ID in the key.
            key = (r["group"], axis, current, view.series, past)
            buckets[limit][key].append(r["truth"]["validity"] == "valid")
    for limit in history.LIMITS:
        losses = [min(sum(s), len(s)-sum(s)) for s in buckets[limit].values()]
        limits[str(limit)] = dict(retained=retained[limit], forced_errors=sum(losses),
                                  mixed_sets=sum(x > 0 for x in losses))
    return dict(pin=pin, groups=cfg["groups"], selected=stats["ambiguity"]["selected"],
                all=stats["ambiguity"]["all"], history=limits)


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    out = csv.writer(stream, lineterminator="\n")
    out.writerow([*Row._fields[:-1], *(f"{m}_{f}" for m in METHODS for f in Result._fields)])
    for r in rows:
        out.writerow([*r[:-1], *(v for m in METHODS for v in r.methods[m])])
    return stream.getvalue().encode("utf-8")


def products(cfg, samples):
    results = [summarize(rows, detailed=i == 0) for i, rows in enumerate(samples)]
    report = dict(config=cfg, runs=results, decision=criteria(results))
    return report, csv_bytes(samples[0])


def run(out, cfg, signed=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    records, samples = experiment(cfg)
    anchor = ghosttrace.seal(out, records, signed=signed, retain=False)
    if ghosttrace.read_verified(out, **anchor) != records:
        raise ValueError("sealed run differs")
    report, raw = products(cfg, samples)
    write_json(out/"summary.json", report)
    write_json(out/"anchor.json", anchor)
    (out/"primary.csv").write_bytes(raw)
    return report, samples[0], anchor


def verify(out, pin, public_key=None, *, required=None):
    out = Path(out)
    records = ghosttrace.read_verified(out, pin=pin, public_key=public_key)
    cfg = records[0]
    if required is not None and canonical(required) != canonical(cfg):
        raise ValueError("unexpected experiment design")
    expected = design(cfg["seeds"], cfg["groups"])
    if canonical(cfg) != canonical(expected):
        raise ValueError("unexpected experiment configuration")
    generated, samples = experiment(expected)
    if canonical(generated) != canonical(records):
        raise ValueError("simulated evidence does not reproduce")
    report, raw = products(expected, samples)
    if ((out/"summary.json").read_bytes() != canonical(report) + b"\n"
            or (out/"primary.csv").read_bytes() != raw):
        raise ValueError("derived outputs differ from recomputed events")
    return report, samples[0]
