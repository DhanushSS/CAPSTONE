"""Paired corroboration study. Preserve signed claims and recompute every comparison."""
from collections import Counter, defaultdict
from dataclasses import asdict
import csv
import io
from pathlib import Path
from random import Random

from .. import endpoint, ghosttrace
from ..io import canonical, number, write_json
from . import corroboration, fleet, followup, history, motion, scenes
from . import observer_cases as design

RULES = ("members", "sources")
LABELS = ("genuine", "misleading")
DECISIVE = ("support", "oppose")
VERSION = "paired-observers-1"


def config(book, epoch, seeds, groups, historical):
    fleet.validate_book(book)
    if not isinstance(epoch, str) or len(epoch) != 32:
        raise ValueError("invalid run epoch")
    number(groups, 1, 120)
    if not 1 <= len(seeds) <= 3 or len(set(seeds)) != len(seeds):
        raise ValueError("expected one to three distinct evaluation seeds")
    if type(historical) is not bool or design.gen.SEEDS[0] in seeds:
        raise ValueError("reserved historical seed")
    return dict(schema=VERSION, book=book, epoch=epoch, groups=groups,
                seeds=[number(s, 0, 2**31-1) for s in seeds], historical=historical,
                historical_pin=design.OLD_PIN if historical else None,
                modes=list(design.MODES), registries={m:design.registry(m) for m in design.MODES},
                thresholds=motion.MIN_RATE, state_sd=design.STATE_SD,
                cuts=followup.calibration(51))


def scenarios(cfg):
    for seed in cfg["seeds"]:
        for group in range(cfg["groups"]):
            yield seed, group, list(design.group_pairs(seed, group))
    if cfg["historical"]:
        ids = design.historical_ids()
        for group in range(design.gen.GROUPS):
            seed = design.gen.SEEDS[0]
            yield seed, group, list(design.group_pairs(seed, group, ids))


def outcome(request, channel):
    decision, review = request
    capture = endpoint.transport(decision, channel)
    return dict(request=asdict(decision), review=review, capture=capture,
                delivery=endpoint.reconcile(capture))


def observation(cfg, case, drive, physical, mode, base, *, signer=None, stored=None):
    """Sign a fresh set or replay previously signed claims. Never re-sign on audit."""
    eid = scenes.key(VERSION, case.event, mode)
    readings = design.sensors(drive, physical, mode)
    if signer is None:
        votes = [fleet.Envelope(**v) for v in stored["votes"]]
    else:
        votes = [signer.issue(m, eid, case.axis, v["rate"] >= motion.MIN_RATE[case.axis],
                              arrival=v["arrival"]) for m,v in readings.items()]
    for (m, v), signed in zip(readings.items(), votes, strict=True):
        expected = (m, eid, case.axis, cfg["epoch"], 1000, v["rate"] >= motion.MIN_RATE[case.axis],
                    v["arrival"])
        seen = (signed.member, signed.event, signed.axis, signed.epoch, signed.t,
                signed.supports, signed.arrival)
        if canonical(expected) != canonical(seen):
            raise ValueError("signed claim differs from regenerated measurement")
    votes_by_rule = corroboration.assess(cfg["book"], cfg["epoch"], eid, case.axis, votes,
                                        cfg["registries"][mode])
    exclusions = {"late":2} if mode=="two_late" else {}
    if votes_by_rule["members"]["excluded"] != exclusions:
        raise ValueError("unexpected or unauthenticated claim")
    # The original decision is already fixed. Extra requests are counterfactuals only.
    requests = {k: corroboration.alternative(*base, votes_by_rule[k]["status"]) for k in RULES}
    results = {k: outcome(v,case.channel) for k,v in requests.items()}
    return dict(event=eid, mode=mode, readings=readings, votes=[asdict(v) for v in votes],
                verdicts=votes_by_rule, alternatives=results)


def block(cfg, seed, group, pairs, *, signer=None, stored=None):
    cases, answers = [], {}
    if stored is not None and len(stored["cases"]) != 2*len(pairs):
        raise ValueError("lost observations")
    for pair in pairs:
        a, b = pair.worlds
        pid = scenes.key("pair", a.event, b.event)
        preds, _ = history.decide(a.local, a.radio, a.axis, cfg["cuts"][a.axis])
        base = preds["current"]
        original = outcome(base, a.channel)
        obs = [[vars(s) for s in seq] for seq in (a.local, a.radio)]
        inputs = ghosttrace.digest(canonical(obs))
        for case, physical in zip((a,b), ("active", "calm"), strict=True):
            old = None if stored is None else stored["cases"][len(cases)]["conditions"]
            details = [observation(cfg, case, pair.drive, physical, m, base, signer=signer,
                                   stored=old[j] if old is not None else None)
                       for j,m in enumerate(design.MODES)]
            cases.append(dict(event=case.event, pair=pid, axis=case.axis, gap=case.gap,
                              profile=case.profile, input_digest=inputs,
                              original=original, channel=case.channel, conditions=details))
            actual = pair.drive.trajectories[physical][-1][3]
            answers[case.event] = LABELS[0 if actual>=motion.MIN_RATE[case.axis] else 1]
    return dict(seed=seed, group=group, cases=cases), answers


def assemble(cfg, *, signer=None, stored=None):
    if (stored is None) == (signer is None):
        raise ValueError("choose signing or replay")
    data, key = [cfg], {}
    for seed, group, pairs in scenarios(cfg):
        old = stored[len(data)] if stored is not None else None
        record, answers = block(cfg, seed, group, pairs, signer=signer, stored=old)
        if old is not None and canonical(old) != canonical(record):
            raise ValueError("signed study failed replay")
        if key.keys() & answers.keys():
            raise ValueError("duplicate scenario key")
        key.update(answers)
        data.append(record)
    data.append(dict(answers=key))
    n = 4*cfg["groups"]*len(cfg["seeds"]) + (426 if cfg["historical"] else 0)
    if len(key) != n or (stored is not None and (
            len(data)!=len(stored) or canonical(data[-1])!=canonical(stored[-1]))):
        raise ValueError("unexpected number of cases or incorrect answer key")
    return data


def flatten(records):
    labels = records[-1]["answers"]
    for rec in records[1:-1]:
        for c in rec["cases"]:
            base = c["original"]
            for d in c["conditions"]:
                row = dict(seed=rec["seed"], group=rec["group"], axis=c["axis"], gap=c["gap"],
                           profile=c["profile"], pair=c["pair"], scenario=c["event"],
                           event=d["event"], mode=d["mode"], label=labels[c["event"]],
                           observers=len(d["votes"]), original_action=base["request"]["action"],
                           original_delivery=base["delivery"], original_review=base["review"])
                for k in RULES:
                    v, out = d["verdicts"][k], d["alternatives"][k]
                    row.update({k+"_status":v["status"], k+"_yes":v["yes"], k+"_no":v["no"],
                                k+"_action":out["request"]["action"], k+"_delivery":out["delivery"],
                                k+"_review":out["review"]})
                yield row


def delivery(part, rule):
    d = Counter(r[rule+"_delivery"] for r in part)
    counts = {k:d[k] for k in ("blocked","received","late","lost","unknown")}
    return dict(n=len(part), **counts, requested=sum(r[rule+"_action"]=="QUARANTINE" for r in part),
                review=sum(r[rule+"_review"] for r in part))


def paired_interval(groups):
    """Sample whole drives, including both axes and any repeated historical gaps."""
    if len(groups)<12:
        return None
    values = [(sum(g),len(g)) for g in groups.values()]
    rng = Random(54106)
    samples = []
    for _ in range(2000):
        draw = rng.choices(values, k=len(values))
        samples.append(sum(v[0] for v in draw)/sum(v[1] for v in draw))
    ordered = sorted(samples)
    return [round(ordered[i],6) for i in (49,1949)]


def rates(part, rule):
    pairs, groups, statuses = defaultdict(dict), defaultdict(list), Counter()
    for r in part:
        status = r[rule+"_status"]
        pair = pairs[(r["group"],r["pair"])]
        if r["label"] in pair:
            raise ValueError("duplicate world")
        pair[r["label"]] = status
        statuses[status] += 1
    correct = 0
    for (group,_), p in pairs.items():
        if set(p)!=set(LABELS):
            raise ValueError("missing world")
        good = (p["genuine"]=="support",p["misleading"]=="oppose")
        groups[group].append(int(all(good)))
        correct += sum(good)
    answered = statuses["support"] + statuses["oppose"]
    return dict(n=len(part), pairs=len(pairs), resolved=sum(map(sum,groups.values())),
                interval=paired_interval(groups), answered=answered, correct=correct,
                wrong=answered-correct, split=statuses["split"], insufficient=statuses["insufficient"],
                coverage=round(answered/len(part),6),
                error=round((answered-correct)/answered,6) if answered else None,
                by_label={label:dict(Counter(r[rule+"_status"] for r in part if r["label"]==label))
                          for label in LABELS})


def report(records):
    rows = list(flatten(records))
    by_seed = {}
    for r in rows:
        by_seed.setdefault(r["seed"],{}).setdefault(r["mode"],[]).append(r)
    results = {}
    for seed, data in by_seed.items():
        results[str(seed)] = {}
        for mode, part in data.items():
            outcomes = {k:{l:delivery([r for r in part if r["label"]==l],k) for l in LABELS}
                        for k in ("original",*RULES)}
            results[str(seed)][mode] = dict(**{k:rates(part,k) for k in RULES}, outcomes=outcomes)
    cfg = records[0]
    fresh = [results[str(s)] for s in cfg["seeds"]]
    checks = dict(
        three_seeds=len(fresh)==3,
        more_misleading_stops=all(x["independent"]["outcomes"]["sources"]["misleading"]["blocked"]
                              > x["independent"]["outcomes"]["original"]["misleading"]["blocked"]
                              for x in fresh),
        no_extra_genuine_requests=all(v["outcomes"]["sources"]["genuine"]["requested"]
                                  <=v["outcomes"]["original"]["genuine"]["requested"]
                                  for x in results.values() for v in x.values()),
        no_wrong_hidden=all(x["hidden"]["sources"]["wrong"]==0 for x in results.values()))
    summary = dict(schema=VERSION, seeds=cfg["seeds"], historical=cfg["historical"],
                   groups=cfg["groups"], scenarios=len(records[-1]["answers"]),
                   comparisons=len(rows), envelopes=sum(r["observers"] for r in rows),
                   checks=checks, eligible_for_gate=all(checks.values()), results=results)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return summary, stream.getvalue().encode("utf-8")


def run(folder, seeds=design.SEEDS, groups=60, historical=True):
    if folder.exists():
        raise FileExistsError("select a fresh output directory")
    signer = fleet.Observers()
    cfg = config(signer.book, signer.epoch, seeds, groups, historical)
    records = assemble(cfg, signer=signer)
    folder.mkdir(parents=True,exist_ok=False)
    pin = ghosttrace.seal(folder, records, signed=True, retain=False)
    read = ghosttrace.read_verified(folder, **pin)
    summary, csv_bytes = report(read)
    write_json(folder/"anchor.json", pin)
    write_json(folder/"summary.json", summary)
    (folder/"observations.csv").write_bytes(csv_bytes)
    return summary, pin


def verify(folder, pin, public_key, *, reference=False):
    if not pin or not public_key:
        raise ValueError("supply both the independent receipt pin and public key")
    records = ghosttrace.read_verified(folder, pin=pin,public_key=public_key)
    cfg = records[0]
    args = (design.SEEDS,60,True) if reference else (cfg["seeds"],cfg["groups"],cfg["historical"])
    expected = config(cfg["book"],cfg["epoch"],*args)
    if canonical(expected)!=canonical(cfg):
        raise ValueError("unexpected observer configuration")
    if ((folder/"witness/public.hex").read_text(encoding="ascii").strip()!=public_key
            or (folder/"anchor.json").read_bytes()!=canonical(dict(pin=pin,public_key=public_key))+b"\n"):
        raise ValueError("unexpected anchor metadata")
    assemble(cfg, stored=records)
    summary, csv_bytes = report(records)
    if ((folder/"summary.json").read_bytes()!=canonical(summary)+b"\n"
            or (folder/"observations.csv").read_bytes()!=csv_bytes):
        raise ValueError("derived output differs from the signed study")
    return summary
