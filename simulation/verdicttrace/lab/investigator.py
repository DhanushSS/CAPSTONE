"""Verify the parent evidence before projecting a minimal analyst view."""
from collections import Counter
import json
from pathlib import Path
from time import perf_counter_ns
import subprocess
import sys
from .. import endpoint
from ..io import canonical
from . import inspector
from .vault import verify_package


def project(record):
    return dict(event=record["event"], outcome=record["outcome"],
                gate={k:record["gate"][k] for k in ("action","decision_ms")},
                trace=dict(events=record["trace"]["events"]),
                counts={k:dict(status=record["counts"][k]["status"]) for k in ("members","sources")},
                model={k:record["model"][k] for k in ("answer","eligible","runner_up","forced","confidence","bin_size")})


def resolve(obj,field):
    for k in field.split("."):
        obj=obj[int(k)] if isinstance(obj,list) else obj[k]
    return obj


def inspect_verified(records,receipts,anchor,question="report",event=None):
    verify_package(records,receipts,anchor)
    question=inspector.intent(question)
    chosen=[r for r in records if r["schema"]=="incident-1" and (event is None or r["event"]==event)]
    if not chosen:
        raise ValueError("no matching event")
    result=subprocess.run([sys.executable,"-I","-S","-B",str(Path(inspector.__file__).resolve())],
                          input=canonical(dict(question=question,rows=[project(r) for r in chosen])),
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60,check=True)
    answers=json.loads(result.stdout)
    for r,report in zip(chosen,answers,strict=True):
        if report["event"]!=r["event"] or not report["claims"]:
            raise ValueError("wrong reference")
        for c in report["claims"]:
            if canonical(c["value"])!=canonical(resolve(r,c["path"])):
                raise ValueError("unverifiable citation")
    return answers


def audit(rows,reports,answers):
    """Check structured assertions against source fields. No human usability inference."""
    c=Counter()
    lat=[]
    for r,note in zip(rows,reports,strict=True):
        start=perf_counter_ns()
        inspector.explain(project(r))
        lat.append((perf_counter_ns()-start)/1e6)
        c["events"]+=1
        fields={x["path"]:x["value"] for x in note["claims"]}
        timeline=[v["value"] for v in note["claims"] if v["path"].startswith("trace.events.")]
        c["timeline_match"]+=timeline==r["trace"]["events"] and fields["gate.action"]==r["gate"]["action"]
        c["delivery_match"]+=fields["outcome"]==endpoint.reconcile(r["trace"])
        c["unresolved_delivery"]+=r["outcome"]=="unknown"
        c["unresolved_preserved"]+=r["outcome"]=="unknown" and fields["outcome"]=="unknown"
        c["model_abstained"]+=r["model"]["answer"]=="unknown"
        c["abstentions_preserved"]+=r["model"]["answer"]=="unknown" and fields["model.answer"]=="unknown"
        if fields["model.answer"]!="unknown":
            c["hypotheses"]+=1
            c["hypothesis_correct"]+=fields["model.answer"]==answers[r["event"]]["pattern"]
        for claim in note["claims"]:
            c["citations"]+=1
            c["matched"]+=canonical(resolve(r,claim["path"]))==canonical(claim["value"])
            c["baseline_fields"]+=claim["section"] in ("delivery","timeline")
    return dict(c), round(sorted(lat)[int(len(lat)*.95)],4)
