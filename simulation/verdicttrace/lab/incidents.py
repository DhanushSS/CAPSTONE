"""An end-to-end simulation path. The working gate never reads model or observer outputs."""
from dataclasses import asdict
from .. import endpoint
from ..sim import fleet, history, motion, scenes
from . import attribution, drives, origins
from ..sim import corroboration as corroborate

SAMPLE_DRIVES=6
SPACING=5


def adapt(series,tick,position):
    """Express the last second in the gate's 0..1000 ms event clock."""
    start=tick-10
    return tuple(motion.Sample((x.tick-start)*100,x.seen_ms-start*100,71,1,
                 position[x.tick],x.state,x.rate) for x in series if x.tick>=start)


def positions(d):
    # The scenario provides perfect actor, lane and along-path association.
    out=[0.]
    # Integrate past measured speed only. The hidden physical excursion is
    # deliberately inaccessible to both the rule and the learned classifier.
    speeds={a.tick:a.state for a in d.local}
    speed=16.
    for t in range(drives.HZ*drives.DURATION):
        if d.axis=="brake":
            speed=speeds.get(t,speed)
        out.append(round(out[-1]+speed/drives.HZ,6))
    return out


def build(cfg,model,signer=None,stored=None):
    records=[]
    answers={}
    if (signer is None)==(stored is None):
        raise ValueError("use either fresh keys or stored claims")
    for split in ("holdout","transfer"):
        for i in range(SAMPLE_DRIVES):
            drive=drives.generate(split,i)
            pos=positions(drive)
            for sec in range(SPACING,drives.DURATION+1,SPACING):
                serial=len(records)
                tick=sec*drives.HZ
                event=scenes.key("lab-v1",drive.session,sec)
                left,right=(drives.present(seq,tick) for seq in (drive.local,drive.radio))
                axis=drive.axis
                x=drives.features(left,right,axis)
                local,radio=adapt(left,tick,pos),adapt(right,tick,pos)
                methods,_=history.decide(local,radio,axis,cfg["cuts"][axis])
                gate,review=methods["current"]
                channel=dict(mode=scenes.CHANNELS[(i+sec//5)%len(scenes.CHANNELS)],
                             delay_ms=scenes.rng(event,"delay").randint(7,44))
                trace=endpoint.transport(gate,channel)
                outcome=endpoint.reconcile(trace)
                # Observer measurements are made after freezing the original action.
                times=[*range(tick-14,tick-2),tick-2,tick]
                mode=origins.MODES[serial%len(origins.MODES)]
                samples=origins.draw(event,[drive.states[t] for t in times],axis,mode)
                mapping,claims=origins.summarize_observations(samples,axis,cfg["cut"])
                if signer:
                    votes=[signer.issue(m,event,axis,v,arrival=1041 if mode=="late" and m in "CD" else 1018)
                           for m,v in claims.items()]
                else:
                    votes=[fleet.Envelope(**a) for a in stored[serial]["votes"]]
                for m,v in zip(fleet.SLOTS,votes,strict=True):
                    arrival=1041 if mode=="late" and m in "CD" else 1018
                    if (v.member!=m or v.supports is not claims[m] or v.arrival!=arrival
                            or v.t!=1000 or v.event!=event or v.axis!=axis or v.epoch!=cfg["epoch"]):
                        raise ValueError("changed observation")
                counts=corroborate.assess(cfg["book"],cfg["epoch"],event,axis,votes,mapping)
                if counts["members"]["excluded"]!=({"late":2} if mode=="late" else {}):
                    raise ValueError("unexpected vote failure")
                pred=attribution.infer(model,x)
                entry=dict(schema="incident-1",event=event,session=drive.session,split=split,
                           axis=axis,second=sec,features=list(x),
                           views=dict(local=[asdict(z) for z in local],radio=[asdict(z) for z in radio]),
                           gate=asdict(gate),review=review,channel=channel,trace=trace,
                           outcome=outcome,observers=samples,origins=mapping,
                           votes=[asdict(v) for v in votes],counts=counts,model=pred)
                records.append(entry)
                answers[event]=dict(pattern=drive.truth[sec-1],source_test=mode)
    if len(answers)!=len(records):
        raise ValueError("duplicate identifier")
    return records,answers
