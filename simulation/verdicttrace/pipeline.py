"""Make decisions, simulate delivery, seal observations, then score separately."""
from dataclasses import asdict
from pathlib import Path
from . import REPLAY_SCHEMA, endpoint, fixtures, ghosttrace, io, metrics, policy


def replay(inputs, out):
    can = io.read_can(inputs/"can.csv")
    radio = io.read_v2x(inputs/"v2x.jsonl")
    cases = sorted(set(can) | set(radio))
    if not cases:
        raise ValueError("no observations")
    predictions = {k: {m: policy.decide(can.get(k, ()), radio.get(k, ()), m)
                       for m in policy.METHODS} for k in cases}
    io.write_rows(out/"decisions.jsonl",
                  ({"case": k, **asdict(d)} for k in cases for d in predictions[k].values()))
    # Endpoint schedule is deliberately opened only AFTER predictions are frozen.
    channels = list(io.read_rows(inputs/"channel.jsonl"))
    if (any(set(x) != {"case", "mode", "delay_ms"} for x in channels)
            or len(channels) != len(cases) or {x["case"] for x in channels} != set(cases)):
        raise ValueError("need exactly one channel condition per case")
    by_id = {x["case"]: x for x in channels}
    records = []
    for k in cases:
        history = {}
        for method, d in predictions[k].items():
            capture = endpoint.transport(d, by_id[k])
            history[method] = dict(decision=asdict(d), capture=capture,
                                   delivery=endpoint.reconcile(capture))
        records.append(dict(case=k, version=REPLAY_SCHEMA,
            can=[asdict(x) for x in can.get(k, ())], v2x=[asdict(x) for x in radio.get(k, ())],
            methods=history))
    io.write_rows(out/"endpoint.jsonl",
        (dict(case=r["case"], method=m, capture=v["capture"], delivery=v["delivery"])
         for r in records for m, v in r["methods"].items()))
    return records


def score_verified(records, truth):
    matched = []
    for idx, r in enumerate(records, 1):
        matched.append(dict(seq=idx, **r))
    scored = metrics.grade(matched, truth)
    scored.sort(key=lambda r: (r["truth"]["group"], r["seq"]))
    stats = {}
    for m in policy.METHODS:
        stats[m] = metrics.summarize(
            [dict(truth=r["truth"], **r["methods"][m]) for r in scored])
    return scored, stats


def run(out, *, groups=12, seed=51, inputs=None, signed=False, retain=True):
    out = Path(out)
    out.mkdir(exist_ok=False, parents=True)
    if inputs is None:
        inputs = out/"inputs"
        fixtures.build(inputs, groups, seed)
    inputs = Path(inputs)
    records = replay(inputs, out)
    anchor = ghosttrace.seal(out, records, signed=signed, retain=retain)
    verified = ghosttrace.read_verified(out, **anchor)
    # The answer key enters here, after all decisions and evidence are fixed.
    scored, stats = score_verified(verified, inputs/"truth.jsonl")
    io.write_rows(out/"scored.jsonl", scored)
    io.write_json(out/"summary.json", stats)
    return scored, stats, anchor
