"""Fresh-seed paired comparison after the first simulation exposed false holds.

The primary decision rules and signed pilot remain fixed. This second experiment
tests the trade-off of requiring independent local corroboration for a hold.
"""
from dataclasses import asdict,replace
from collections import Counter
from .. import endpoint,ghosttrace
from ..io import canonical,write_json
from . import scenes,motion,study,VERSION

METHODS = ("radio","track","wide","cautious")
EXTRA = ("lagged_speed","no_local_check")


def calibration(seed):
    """Learn upper residual references from a separate set of noisy benign trials."""
    out = {}
    for axis in motion.AXES:
        ll,rr,gg = [],[],[]
        for j in range(scenes.CAL_GROUPS):
            drive = scenes.Drive(seed^41729,j,axis,"stress","calibration")
            k = ("active","abrupt","calm")[j%3]
            l = motion.visible(drive.stream(k,"local"))
            r = motion.visible(drive.stream(k,"radio"))
            ll.append(motion.discrepancy(l,axis))
            rr.append(motion.discrepancy(r,axis))
            gg.append(round(abs(l[-1].rate-r[-1].rate),6))
        out[axis] = dict(local=scenes.quantile(ll),radio=scenes.quantile(rr),gap=scenes.quantile(gg))
    return out


def additional(d,base):
    """Two challenges kept outside the first simulation and all fitting."""
    positive,negative = base["genuine"],base["distortion"]
    # The current report is correct, but the state estimate is lagged.
    delayed = d.stream("calm","radio")
    r = tuple(replace(x,state=y.state) for x,y in zip(positive.radio,delayed,strict=True))
    yield replace(positive,event=scenes.key(d.base,EXTRA[0]),radio=r,
                  truth=dict(positive.truth,family=EXTRA[0],layer="radio"))
    # A suspect external observation without an eligible second view.
    yield replace(negative,event=scenes.key(d.base,EXTRA[1]),local=(),
                  truth=dict(negative.truth,family=EXTRA[1]))


def cautious(l,r,axis,gap):
    """Only hold a contradictory external report when the separate view refutes it."""
    check = motion.decide(l,r,"track",gap)
    if check.action=="NO_INPUT":
        return check,False
    if (check.joined and l.status=="consistent" and r.status=="inconsistent"
            and l.series[-1].rate < motion.MIN_RATE[axis]
            and r.series[-1].rate >= motion.MIN_RATE[axis]
            and r.series[-1].rate-l.series[-1].rate > gap):
        return motion.Decision("QUARANTINE",True,"corroborated_mismatch","radio"),False
    review = check.reason in ("short_history","disagree","radio_mismatch","local_mismatch","no_match")
    return motion.Decision("ALLOW",check.joined,"manual_review" if review else "consistent","unknown"),review


def attempt(s,cuts,wide):
    l = motion.evaluate(s.local,s.axis,cuts["local"])
    r = motion.evaluate(s.radio,s.axis,cuts["radio"])
    ll = motion.evaluate(s.local,s.axis,wide["local"])
    rr = motion.evaluate(s.radio,s.axis,wide["radio"])
    pred = {m:(motion.decide(l,r,m,cuts["gap"]),False) for m in ("track","radio")}
    pred["wide"] = (motion.decide(ll,rr,"radio",wide["gap"]),False)
    pred["cautious"] = cautious(ll,rr,s.axis,wide["gap"])
    methods = {}
    for m in METHODS:
        d,review = pred[m]
        trace = endpoint.transport(d,s.channel)
        methods[m] = dict(decision=asdict(d),review=review,capture=trace,delivery=endpoint.reconcile(trace))
    return dict(event=s.event,axis=s.axis,channel=s.channel,methods=methods,
                input_digest=ghosttrace.digest(canonical([[asdict(x) for x in xx] for xx in (s.local,s.radio)])))


def generate(seed,groups):
    initial = scenes.calibrate(seed)["cuts"]
    wide = calibration(seed)
    independent_seed = seed^75103
    header = dict(schema=VERSION,design="followup-1",seed=seed,groups=groups,
                  independent_seed=independent_seed,primary_cuts=initial,wide_cuts=wide)
    records = [header]
    truth = {}
    for i in range(groups):
        profile = study.profile(i)
        batch = []
        for axis in motion.AXES:
            d = scenes.Drive(independent_seed,i,axis,profile)
            base = {s.truth["family"]:s for s in d.scenes()}
            for s in (*base.values(),*additional(d,base)):
                batch.append(attempt(s,initial[axis],wide[axis]))
                if s.event in truth:
                    raise ValueError("duplicate event ID")
                truth[s.event] = s.truth
        records.append(dict(group=i,profile=profile,cases=batch))
    return [*records,dict(answers=truth)]


def report(rows):
    def split(part):
        values = {}
        for m in METHODS:
            values[m] = {}
            for label in study.LABELS:
                selected = [r for r in part if r["truth"]["validity"]==label]
                values[m][label] = dict(study.counts(selected,m),
                                        review=sum(r["methods"][m]["review"] for r in selected))
        return values
    def tally(part):
        return {m:dict(study.counts(part,m),review=sum(r["methods"][m]["review"] for r in part))
                for m in METHODS}
    primary = [r for r in rows if r["truth"]["family"] not in EXTRA]
    pairs = {}
    for label in study.LABELS:
        matrix = Counter()
        for row in rows:
            if row["truth"]["validity"]==label:
                a,b = (row["methods"][m]["delivery"]=="blocked" for m in ("track","cautious"))
                matrix[("both" if b else "track_only") if a else ("cautious_only" if b else "neither")] += 1
        pairs[label] = dict(matrix)
    return dict(n=len(rows),overall=split(rows),original_families=split(primary),pairs=pairs,
                profiles={k:split([r for r in rows if r["profile"]==k])
                          for k in sorted({x["profile"] for x in rows})},
                challenges={k:tally([r for r in rows if r["truth"]["family"]==k]) for k in EXTRA})


def verified_records(path, seed, groups, **anchor):
    read = ghosttrace.read_verified(path,**anchor)
    expected = generate(seed,groups)
    if any(canonical(x)!=canonical(y) for x,y in zip(read,expected,strict=True)):
        raise ValueError("follow-up failed replay")
    return read


def verify(path,seed,groups,**anchor):
    return report(study.flatten(verified_records(path,seed,groups,**anchor)))


def run(path,seed,groups,signed):
    path.mkdir(exist_ok=False,parents=True)
    anchor = ghosttrace.seal(path,generate(seed,groups),signed=signed,retain=False)
    stats = verify(path,seed,groups,**anchor)
    write_json(path/"anchor.json",anchor)
    write_json(path/"summary.json",stats)
    return stats,anchor
