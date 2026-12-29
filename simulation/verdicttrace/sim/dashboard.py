"""Export a static, offline trace reader. This view is derived and untrusted."""
from dataclasses import asdict
from pathlib import Path
import json
from . import scenes, study, followup, motion
from .. import __version__, ghosttrace
from ..io import canonical


def make_payload(cfg,rows,stats,anchors,second):
    # Reconstruct input traces from the separately sealed seed. Require an exact
    # match against the committed digest of each pair before publishing it.
    header = second[0]
    tapes = []
    cache = {}

    def tape(stream):
        value = tuple(tuple(s[k] for k in ("t","seen","actor","lane","position","state","rate"))
                      for s in stream)
        if value not in cache:
            cache[value] = len(tapes)
            tapes.append(value)
        return cache[value]

    def compact(row):
        methods = {}
        for name,bundle in row["methods"].items():
            d = bundle["decision"]
            methods[name] = [d["action"],d["joined"],d["reason"],d["layer"],
                             bundle["delivery"],bundle["capture"]["events"],bundle.get("review",False)]
        votes = row.get("fleet")
        meta = row["truth"]
        checks = row["checks"]
        return dict(g=row["group"],p=row["profile"],a=row["axis"],f=meta["family"],
                    y=meta["validity"],layer=meta["layer"],actual=meta["actual"],
                    id=row["event"],seq=row["seq"],l=tape(row["local"]),r=tape(row["radio"]),
                    m=methods,d=[checks["local"]["residual"],checks["radio"]["residual"]],
                    v=[votes["condition"],votes["verdict"]] if votes else None,
                    channel=row["channel"]["mode"])

    initial = [compact(r) for r in rows]
    fresh = study.flatten(second)
    indexed = {r["event"]:r for r in fresh}
    exported = []
    for i in range(cfg["groups"]):
        for axis in motion.AXES:
            d = scenes.Drive(header["independent_seed"],i,axis,study.profile(i))
            base = {s.truth["family"]:s for s in d.scenes()}
            for s in (*base.values(),*followup.additional(d,base)):
                pair = [[asdict(x) for x in stream] for stream in (s.local,s.radio)]
                row = indexed[s.event]
                if ghosttrace.digest(canonical(pair)) != row["input_digest"]:
                    raise ValueError("cannot display unverifiable inputs")
                checks = {k:{"residual":motion.discrepancy(motion.visible(t),axis)}
                          for k,t in (("local",s.local),("radio",s.radio))}
                exported.append(compact(dict(row,local=pair[0],radio=pair[1],checks=checks)))
    if len(exported)!=len(fresh):
        raise ValueError("incomplete follow-up")
    return dict(version=__version__,schema=cfg["schema"],groups=cfg["groups"],seed=cfg["seed"],
                next_seed=header["independent_seed"],anchors=anchors,
                cuts=[cfg["calibration"]["cuts"],header["wide_cuts"]],stats=stats,
                follow=followup.report(fresh),tapes=tapes,sets=[initial,exported])


def fallback(data):
    text = "<article><small>Offline summary</small><h1>VerdictTrace simulation results</h1>"
    text += "<p>Open this file in a browser with JavaScript enabled to explore individual traces.</p>"
    for title,results in (("Primary simulation",data["stats"]["methods"]),
                          ("Fresh simulated drives",data["follow"]["overall"])):
        text += f'<h2 class="gap">{title}</h2><div class="scroll"><table><thead><tr>'
        text += "<th>Policy</th><th>Valid blocked</th><th>Misleading blocked</th><th>For review</th></tr></thead><tbody>"
        for k,lab in (("radio","V2X only"),("clock","Time only"),("track","Event match"),
                      ("wide","Wide threshold"),("cautious","Cautious")):
            if k in results:
                x = results[k]
                a,b = x["valid"],x["misleading"]
                q = sum(t.get("review",0) for t in x.values())
                text += (f'<tr><th>{lab}</th><td>{a["blocked"]} / {a["n"]}</td>'
                         f'<td>{b["blocked"]} / {b["n"]}</td><td>{q}</td></tr>')
        text += "</tbody></table></div>"
    return text+"<p>Only observed blocks count. Unknown outcomes remain unresolved.</p></article>"


def render(out,cfg,rows,stats,anchors,second):
    data = make_payload(cfg,rows,stats,anchors,second)
    raw = json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    template = Path(__file__).with_name("lab.template").read_text(encoding="utf-8")
    if template.count("@@PAYLOAD@@")!=1:
        raise ValueError("incomplete template")
    out.write_bytes(template.replace("@@PAYLOAD@@",raw).replace("@@FALLBACK@@",fallback(data)).encode("utf-8"))
