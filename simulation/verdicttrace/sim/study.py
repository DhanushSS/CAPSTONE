"""Assemble, verify, and grade software-only trials in a fixed order."""
from collections import Counter,defaultdict
from dataclasses import asdict
from pathlib import Path
from random import Random
from .. import endpoint, ghosttrace
from ..io import number, canonical, write_json
from ..metrics import ratio
from . import VERSION, motion, fleet, scenes, ambiguity

LABELS = ("valid","misleading","fault")
OUTCOMES = ("blocked","received","late","lost","unknown")
DEFAULT_SEED = 51
DEFAULT_GROUPS = 60


def profile(group):
    # Adjacent blocks of six each contain the same endpoint schedule for both axes.
    return scenes.PROFILES[(group//6)%2]


def condition(group,axis):
    # Cycle through all twelve vote checks within each profile, with an axis offset.
    return fleet.CASES[((group//12)*6+group%6+6*motion.AXES.index(axis))%12]


def local_trial(event,axis,local,radio,channel,cuts):
    """Establish all three decisions before the simulated channel is applied."""
    left = motion.evaluate(local,axis,cuts["local"])
    right = motion.evaluate(radio,axis,cuts["radio"])
    preds = {m:motion.decide(left,right,m,cuts["gap"]) for m in motion.METHODS}
    results = {}
    for m,p in preds.items():
        capture = endpoint.transport(p,channel)
        results[m] = dict(decision=asdict(p),capture=capture,delivery=endpoint.reconcile(capture))
    def detail(view):
        return dict(status=view.status,residual=view.residual,used=[s.t for s in view.series])
    return dict(event=event,axis=axis,local=[asdict(s) for s in local],
                radio=[asdict(s) for s in radio],channel=channel,
                checks=dict(local=detail(left),radio=detail(right)),methods=results)


def make_batch(seed,groups,observers):
    number(groups,1,120)
    calibration = scenes.calibrate(seed)
    config = dict(schema=VERSION,seed=seed,groups=groups,calibration=calibration,
                  registry=observers.book if observers else None,
                  epoch=observers.epoch if observers else None)
    records = [config]
    answers = {}
    for i in range(groups):
        batch = []
        for axis in motion.AXES:
            drive = scenes.Drive(seed,i,axis,profile(i))
            for s in drive.scenes():
                row = local_trial(s.event,axis,s.local,s.radio,s.channel,calibration["cuts"][axis])
                # Votes are additional evidence only. The gate has already run.
                row["peers"] = list(s.peers)
                row["fleet"] = (observers.sample(s.event,axis,s.peers,condition(i,axis))
                                if observers else None)
                if s.event in answers:
                    raise ValueError("duplicate scene ID")
                answers[s.event] = s.truth
                batch.append(row)
        records.append(dict(group=i,profile=profile(i),cases=batch))
    # The answer key has its own final sealed record, outside the detector API.
    return [*records,dict(answers=answers)]


def check_batch(records):
    """Check seed replay, method outputs and all vote decisions from sealed bytes."""
    cfg = records[0]
    n = number(cfg["groups"],1,120)
    if cfg["schema"] != VERSION or len(records) != n+2:
        raise ValueError("incompatible or incomplete run")
    seed = cfg["seed"]
    if scenes.calibrate(seed) != cfg["calibration"]:
        raise ValueError("calibration changed")
    book = cfg["registry"]
    if book is not None:
        fleet.validate_book(book)
        if not isinstance(cfg["epoch"],str) or len(cfg["epoch"]) != 32:
            raise ValueError("incident epoch missing")
    elif cfg["epoch"] is not None:
        raise ValueError("unexpected epoch")
    all_answers = records[-1]["answers"]
    seen = set()
    for i,block in enumerate(records[1:-1]):
        if block["profile"] != profile(i) or block["group"] != i:
            raise ValueError("incorrect group")
        expected = [s for a in motion.AXES for s in scenes.Drive(seed,i,a,profile(i)).scenes()]
        for row,s in zip(block["cases"],expected,strict=True):
            if row["event"] in seen or s.event != row["event"]:
                raise ValueError("scene identity mismatch")
            seen.add(s.event)
            expected_row = local_trial(s.event,s.axis,s.local,s.radio,s.channel,
                                       cfg["calibration"]["cuts"][s.axis])
            check = {k:v for k,v in row.items() if k not in ("peers","fleet")}
            if (canonical(check)!=canonical(expected_row) or list(s.peers)!=row["peers"]
                    or all_answers[s.event]!=s.truth):
                raise ValueError("scene did not reproduce")
            observed = row["fleet"]
            if book is None:
                if observed is not None:
                    raise ValueError("unsigned run cannot count votes")
            else:
                if observed is None or observed["condition"]!=condition(i,s.axis):
                    raise ValueError("wrong observer condition")
                votes = [fleet.Envelope(**v) for v in observed["envelopes"]]
                v = fleet.tally(book,cfg["epoch"],s.event,s.axis,votes)
                if canonical(v)!=canonical(observed["verdict"]):
                    raise ValueError("vote result did not reproduce")
    if seen!=set(all_answers):
        raise ValueError("mismatched answer key")


def flatten(records):
    answers = records[-1]["answers"]
    return [dict(row,group=b["group"],profile=b["profile"],seq=b["group"]+2,
                 truth=answers[row["event"]]) for b in records[1:-1] for row in b["cases"]]


def counts(rows,method):
    outcomes = Counter(r["methods"][method]["delivery"] for r in rows)
    actions = Counter(r["methods"][method]["decision"]["action"] for r in rows)
    holds = [r["methods"][method] for r in rows
             if r["methods"][method]["decision"]["action"]=="QUARANTINE"]
    return dict(n=len(rows),**{k:outcomes[k] for k in OUTCOMES},
                no_input=actions["NO_INPUT"],requested=len(holds),
                hold_but_arrived=sum(h["delivery"] in ("late","received") for h in holds),
                confirmed_rate=ratio(outcomes["blocked"],len(rows)),
                possible_rate=ratio(outcomes["blocked"]+outcomes["unknown"],len(rows)))


def attribute(rows,method):
    matrix = defaultdict(Counter)
    for r in rows:
        matrix[r["truth"]["layer"]][r["methods"][method]["decision"]["layer"]] += 1
    answers = sum(n for col in matrix.values() for k,n in col.items() if k!="unknown")
    errors = sum(n for y,col in matrix.items() for k,n in col.items() if k!="unknown" and k!=y)
    return dict(matrix={k:dict(v) for k,v in matrix.items()},answers=answers,
                errors=errors,coverage=ratio(answers,len(rows)),risk=ratio(errors,answers))


def comparison(rows,base,label):
    """Paired differences by complete drive. The resampling unit is a whole drive."""
    pairs = defaultdict(list)
    joined_only = baseline_only = 0
    for r in rows:
        if r["truth"]["validity"]!=label:
            continue
        a,b = [r["methods"][k]["delivery"]=="blocked" for k in ("track",base)]
        joined_only += int(a and not b)
        baseline_only += int(b and not a)
        pairs[r["group"]].append(int(a)-int(b))
    totals = [sum(v) for v in pairs.values()]
    n = sum(map(len,pairs.values()))
    if len(set(map(len,pairs.values()))) != 1:
        raise ValueError("incomplete drive")
    result = dict(n=n,drive_count=len(pairs),additional=joined_only,avoided=baseline_only,
                  delta=ratio(sum(totals),n),bootstrap=None)
    if len(pairs)>=12:
        r = Random(3217)
        samples = sorted(sum(r.choices(totals,k=len(totals)))/n for _ in range(2000))
        result["bootstrap"] = [round(samples[49],6),round(samples[1949],6)]
    return result


def vote_stats(rows):
    if not rows[0]["fleet"]:
        return None
    statuses, rejected = Counter(),Counter()
    shape, by_case = defaultdict(Counter),defaultdict(Counter)
    messages = size = wrong = resolved = 0
    for row in rows:
        q = row["fleet"]
        d = q["verdict"]
        status = d["status"]
        statuses[status]+=1
        rejected.update(d["excluded"])
        size += d["json_bytes"]
        messages += d["envelopes"]
        condition = shape[q["condition"]]
        family = by_case[row["truth"]["family"]]
        condition["total"] += 1
        family["total"] += 1
        condition[status] += 1
        family[status] += 1
        if status in ("support","oppose"):
            resolved += 1
            correct = (status=="support") == (row["truth"]["validity"]=="valid")
            if not correct:
                wrong += 1
                condition["wrong"] += 1
                family["wrong"] += 1
    return dict(statuses=dict(statuses),excluded=dict(rejected),decisive=resolved,wrong=wrong,
                coverage=ratio(resolved,len(rows)),risk=ratio(wrong,resolved),envelopes=messages,
                json_bytes=size,by_condition=dict(shape),by_family=dict(by_case))


def summarize(rows):
    def split(part):
        return {m:{k:counts([r for r in part if r["truth"]["validity"]==k],m)
                   for k in LABELS} for m in motion.METHODS}
    result = dict(n=len(rows),methods=split(rows),ambiguity=ambiguity.analyze(rows),
        comparisons={m:{k:comparison(rows,m,k) for k in LABELS} for m in ("radio","clock")},
        attribution={m:attribute(rows,m) for m in motion.METHODS},fleet=vote_stats(rows))
    for key in ("axis","profile"):
        result[key] = {v:split([r for r in rows if r[key]==v]) for v in sorted({x[key] for x in rows})}
    result["family"] = {v:{m:counts([r for r in rows if r["truth"]["family"]==v],m)
                            for m in motion.METHODS} for v in scenes.FAMILIES}
    return result


def verify_and_grade(path, *, pin=None, public_key=None):
    records = ghosttrace.read_verified(Path(path),pin=pin,public_key=public_key)
    check_batch(records)
    data = flatten(records)
    return records[0], data, summarize(data)


def run(out,seed=DEFAULT_SEED,groups=DEFAULT_GROUPS,signed=False):
    out = Path(out)
    if out.exists():
        raise FileExistsError("choose a fresh run directory")
    records = make_batch(seed,groups,fleet.Observers() if signed else None)
    out.mkdir(parents=True,exist_ok=False)
    anchor = ghosttrace.seal(out,records,signed=signed,retain=False)
    cfg,data,stats = verify_and_grade(out,**anchor)
    write_json(out/"summary.json",stats)
    write_json(out/"anchor.json",anchor)
    return cfg,data,stats,anchor
