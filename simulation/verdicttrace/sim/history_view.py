"""Create a self-contained inspector for changed requests without changing the gate."""
from pathlib import Path
from ..io import canonical
from . import history_cases as gen, history_study as study


def changed(row):
    return (row.methods["current"].action == "ALLOW"
            and row.methods[study.TARGET].action == "QUARANTINE")


def details(case, cuts):
    row, evidence = study.trial(case, cuts)
    return dict(row=row._asdict(), inputs=evidence[1], requests=evidence[5],
                channel=evidence[6], traces=evidence[7])


def find(cfg, event):
    """Rebuild a single event by identifier, with all sensor samples and actions."""
    for i in range(cfg["groups"]):
        for c in gen.cases(cfg["seeds"][0], i):
            if c.event == event:
                return details(c, cfg["cuts"])
    raise ValueError("case absent from first seed")


def queue(cfg, rows):
    """Select by observable disagreement only. Labels are for later teaching."""
    pending = {r.event: r for r in rows if changed(r)}
    items = []
    for i in range(cfg["groups"]):
        for c in gen.cases(cfg["seeds"][0], i):
            if c.event not in pending:
                continue
            row = pending.pop(c.event)
            data = details(c, cfg["cuts"])
            if data["row"] != row._asdict():
                raise ValueError("review case differs from replay")
            base = data["traces"]["ALLOW"]["events"]
            hold = data["traces"]["QUARANTINE"]["events"]
            # A trace may be unavailable. The observer never manufactures a stop.
            items.append(dict(id=c.event, g=i+1, axis=c.axis, gap=c.gap, off=c.offset,
                              age=row.age, label=row.label, family=c.family,
                              local=data["inputs"][0], radio=data["inputs"][1],
                              seen=row.methods["current"].delivery,
                              stop=row.methods["200"].delivery,
                              events=[base, hold]))
    if pending:
        raise ValueError("incomplete disagreement list")
    return sorted(items, key=lambda r: r["id"])


def payload(report, rows, old=None):
    cfg = report["config"]
    items = queue(cfg, rows)
    pair = {}
    for i, r in enumerate(items):
        if r["family"] in ("blind_lag", "blind_twin"):
            key = (r["g"], r["axis"], r["gap"], r["off"])
            if key in pair:
                j = pair[key]
                other = items[j]
                if any(r[x] != other[x] for x in ("local", "radio", "events")):
                    raise ValueError("matched controls lost input equivalence")
                r["twin"], other["twin"] = j, i
            else:
                pair[key] = i
    if any("twin" not in items[j] for j in pair.values()):
        raise ValueError("a twin control is absent")
    first = next((i for i, r in enumerate(items)
                  if "twin" in r and r["g"] == 1 and r["axis"] == "brake"
                  and r["gap"] == 100 and r["family"] == "blind_lag"), 0)
    return dict(cfg=cfg, decision=report["decision"], old=old,
                counts={l: sum(x["label"] == l for x in items) for l in study.LABELS},
                total=[r["overall"] for r in report["runs"]],
                timing=report["runs"][0]["timing"], items=items, first=first)


def render(report, rows, old=None):
    template = Path(__file__).with_name("history.template").read_text(encoding="utf-8")
    if template.count("/*DATA*/") != 1:
        raise ValueError("report template mismatch")
    data = canonical(payload(report, rows, old)).decode().replace("<", "\\u003c")
    return template.replace("/*DATA*/", data).encode("utf-8")
