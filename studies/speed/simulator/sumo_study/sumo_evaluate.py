"""Join independently generated motion with the declared telemetry assumptions."""
from pathlib import Path
import csv,hashlib,gzip,io
from concurrent.futures import ProcessPoolExecutor
import traffic,packets,policies
from packets import ABSENT
from policies import evidence,keep,extend,conflict
HERE=Path(__file__).resolve().parent
PLAN='e7e7d6705a7e56d8adf10852302d1ab623b9f64049caadcd07d3a34c785fdda0'
GEN='0ed83943fd62a8e09a9589fc872ff10ddaf9ffd8ea2df329324083b55ce1c028'
METHODS=('first','single','review','receiver_gap','source_log','reference','combined','same_source','wrong_actor')
OUTPUT=['road','seed','profile','second','truth','reason40','reason100','local','radio','ref_a','ref_b',
        'sender_gap','receive_gap','flag_a','flag_same','flag_b','separated',*METHODS]
EVENTS=['road','seed','tick','sample_ms','local_recv','local_v','local_d','radio_sent','radio_v','radio_d',
        'ref_recv','ref_a','ref_b','ref_same','clear_start','clear_end','clear_recv','busy_start','busy_end','busy_recv']
def verify():
    if not __debug__:raise ValueError('enable assertions')
    for p,pin in [('PLAN.md',PLAN),('traffic.py',GEN)]:
        if hashlib.sha256((HERE/p).read_bytes()).hexdigest()!=pin:raise ValueError('unexpected file '+p)
    if packets.simpy.__version__!='4.1.1':raise ValueError('check SimPy version')
def seen(q,upper):
    return 0<=q<=upper
def one(job):
    global forest
    if 'forest' not in globals():forest=policies.model()
    road,seed,trace=job
    records,truth=packets.frames(trace,seed)
    emits=[q.emitted for q in records]
    links={mode:packets.timeline(emits,seed,mode) for mode in packets.PROFILES}
    l=[(f.tick,f.loc_at,f.loc_v,f.loc_d) for f in records]
    answer=[];events=[]
    for f,c,b in zip(records,links['clear'],links['busy'],strict=True):
        assert c.sent==b.sent
        events.append((road,seed,f.tick,c.sample,f.loc_at,
             f.loc_v if f.loc_at>=0 else '',f.loc_d if f.loc_at>=0 else '',
             c.sent,f.rad_v if f.emitted else '',f.rad_d if f.emitted else '',f.ref_at,
             f.ref_a if f.ref_at>=0 else '',f.ref_b if f.ref_at>=0 else '',f.ref_same if f.ref_at>=0 else '',
             c.start,c.end,c.received,b.start,b.end,b.received))
    for mode,log in links.items():
        r=[(f.tick,s.received,f.rad_v,f.rad_d) for f,s in zip(records,log,strict=True)]
        for sec in range(1,121):
            t=sec*10
            deadline=t*100+100
            span=slice(max(0,t-50),t+1)
            first,single=policies.core(forest,l[span],r[span],t)
            a,b=first['answer'],single['answer']
            review=keep(a,b)
            f=records[t]
            local=f.loc_v if seen(f.loc_at,deadline) else None
            radio=f.rad_v if seen(log[t].received,deadline) else None
            ref,swap,same=(f.ref_a,f.ref_b,f.ref_same) if seen(f.ref_at,deadline) else (None,None,None)
            recv=[seen(s.received,deadline) for s in log[t-2:t+1]]
            sent=[s.sent>=0 for s in log[t-2:t+1]]
            gap,naive,flag=evidence(t,local,radio,recv,sent,ref)
            flag_swap=conflict(local,radio,swap)
            flag_same=conflict(local,radio,same)
            answers=[a,b,review,extend(review,naive,False),extend(review,gap,False),
                     extend(review,False,flag),extend(review,gap,flag),extend(review,False,flag_same),
                     extend(review,False,flag_swap)]
            # Truth and the motion separation are joined only after all suggestions are frozen.
            y=truth[sec-1]
            sep=abs(round(trace[t][1]*1e6)-round(trace[t][3]*1e6))>640000
            if a!='unknown':assert all(q==a for q in answers[2:])
            assert not flag_same and (not flag or y=='shared') and (not gap or y=='outage')
            assert not (y=='shared' and sep and radio is not None and ref is not None) or flag
            if mode=='clear':assert review==b
            answer.append((road,seed,mode,sec,y,first['reason'],single['reason'],local,radio,ref,swap,
                       *map(int,(gap,naive,flag,flag_same,flag_swap,sep)),*answers))
    return events,answer
def run(dest,jobs=4,signals_only=False):
    verify()
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        from itertools import islice
        motion=traffic.read_motion(dest/"motion.csv.gz")
        items=pool.map(one,islice(motion,traffic.N) if signals_only else motion)
        cases=[]
        def events():
            for j,(meta,results) in enumerate(items):
                cases.extend(results)
                yield from meta
                if (j+1)%40==0:print(j+1,'traffic seeds evaluated',flush=True)
        traffic.save(dest/'telemetry.csv.gz',EVENTS,events())
        assert len(cases)==(28800 if signals_only else 57600)
        traffic.save(dest/'decisions.csv.gz',OUTPUT,cases)
if __name__=='__main__':
    run(HERE/'results')
