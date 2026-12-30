"""Isolated, read-only answer generation from projected, already verified records.

The worker has a single bounded vocabulary. It performs no file or network I/O
and cannot trigger a simulation, alter a verdict or pass text to another model.
"""
import json
import re
import sys

PATTERNS={
    "normal":"a stable signal", "cadence":"a benign rate change",
    "local":"local measurement drift", "external":"external measurement drift",
    "dual":"drift in both streams", "shared":"a shared observation error",
    "outage":"a missing external signal", "unknown":"unresolved cause"
}
OUTCOMES={"received":"arrived on time", "blocked":"confirmed gate stop",
          "unknown":"delivery unresolved","lost":"confirmed channel loss","late":"arrived late"}
ACTIONS={"ALLOW":"pass", "NO_INPUT":"no current message", "QUARANTINE":"hold"}
VOTES={"support":"support","oppose":"oppose","split":"split","insufficient":"too few eligible votes"}
EVENTS={"forward":"Forwarded", "receive":"Receiver observed", "gate_stop":"Stopped at gate",
        "channel_loss":"Channel loss"}
QUESTIONS={
    "timeline":"timeline", "what happened":"timeline","when did it arrive":"timeline",
    "delivery":"delivery", "did the receiver get it":"delivery","was it blocked":"delivery",
    "cause":"cause","why":"cause","what caused this":"cause",
    "witnesses":"witnesses","did the observers agree":"witnesses",
    "report":"report","all":"report"
}


def intent(text):
    key=text.lower().strip().rstrip("?").strip()
    if key not in QUESTIONS:
        raise ValueError("read-only question unavailable")
    return QUESTIONS[key]


def explain(row,question="report"):
    q=intent(question)
    ref=row["event"]
    if not re.fullmatch("[0-9a-f]{24}",ref):
        raise ValueError("bad event reference")
    sections=[]
    def claim(category,text,field,value):
        if q in ("report",category):
            sections.append(dict(section=category,statement=text,path=field,value=value))
    g=row["gate"]
    action=g["action"]
    if g["decision_ms"]!=1040:
        raise ValueError("unexpected time")
    claim("timeline","The decision deadline was 1,040 ms.","gate.decision_ms",g["decision_ms"])
    claim("timeline","The rule chose "+ACTIONS[action]+".","gate.action",action)
    previous=1040
    for i, (kind,ms) in enumerate(row["trace"]["events"]):
        if type(ms) is not int or not previous<=ms<=2000:
            raise ValueError("invalid event order")
        claim("timeline",f"{EVENTS[kind]} at {ms:,} ms.",f"trace.events.{i}",[kind,ms])
        previous=ms
    state=row["outcome"]
    claim("delivery","Delivery status — "+OUTCOMES[state]+".","outcome",state)
    for typ,word in (("members","Identity"),("sources","Source")):
        val=row["counts"][typ]["status"]
        claim("witnesses",word+" vote — "+VOTES[val]+".","counts."+typ+".status",val)
    model=row["model"]
    answer=model["answer"]
    if answer=="unknown":
        claim("cause","The model abstained. The cause remains unresolved.","model.answer",answer)
    else:
        claim("cause","The model suggests "+PATTERNS[answer]+". This is a hypothesis.","model.answer",answer)
    if model["eligible"]:
        conf=model["confidence"]
        if type(conf) not in (float,int) or not 0<=conf<=1:
            raise ValueError("invalid confidence")
        if model["bin_size"]>=20:
            claim("cause",f"Estimated reliability in the calibration group was {conf*100:.1f}%.",
                  "model.confidence",conf)
        else:
            claim("cause","Too few calibration examples for a confidence estimate.",
                  "model.bin_size",model["bin_size"])
        alt=model["runner_up"] if answer!="unknown" else model["forced"]
        claim("cause","An unconfirmed possibility is "+PATTERNS[alt]+".",
              "model.runner_up" if answer!="unknown" else "model.forced",alt)
    else:
        claim("cause","At least one current observation was missing.","model.eligible",False)
    open_question=("Can a separate receiver log establish delivery?" if state=="unknown" else
                   "Do the observers share a measurement source?" if row["counts"]["sources"]["status"]=="insufficient" else
                   "Can independent observations test the proposed explanation?")
    return dict(event=ref,claims=sections,open_question=open_question)


if __name__=="__main__":
    payload=json.load(sys.stdin)
    print(json.dumps([explain(r,payload["question"]) for r in payload["rows"]],sort_keys=True))
