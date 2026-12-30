"""SimPy packet transport. All event times are integer milliseconds since the end of warmup."""
from dataclasses import dataclass
from traffic import rnd
from itertools import accumulate
import simpy

ABSENT=-2
LOST=-1
PROFILES=('clear','busy')
@dataclass(frozen=True)
class Stamp:
    sample:int
    sent:int
    start:int
    end:int
    received:int

def timeline(emissions,seed,profile):
    if profile not in PROFILES:raise ValueError(profile)
    env=simpy.Environment()
    radio=simpy.Resource(env,capacity=1)
    n=len(emissions)
    status=[None]*n
    base,noise,load=[rnd(seed,key) for key in ('radio','transit','background')]
    def background(duration):
        with radio.request() as req:
            yield req
            yield env.timeout(duration)
    def competing():
        while True:
            delta=load.randint(700,1800)
            if env.now+delta>=100*n:return
            yield env.timeout(delta)
            env.process(background(load.randint(120,300)))
    def send(tick,service,transit,loss):
        clock=env.now
        assert clock==100*tick
        with radio.request() as req:
            yield req
            start=env.now
            yield env.timeout(service)
            end=env.now
        # Propagation occurs outside the queue, so a packet can arrive after its successor.
        if not loss:
            yield env.timeout(transit)
        status[tick]=Stamp(clock,clock,start,end,LOST if loss else env.now)
    def source():
        for k,emit in enumerate(emissions):
            duration=base.randint(4,12)
            latency=base.randint(6,32)
            lost=noise.random()<.02
            extra=noise.randint(105,205) if noise.random()<.08 else 0
            if emit:
                env.process(send(k,duration,latency+(extra if profile=='busy' else 0),lost and profile=='busy'))
            else:status[k]=Stamp(k*100,ABSENT,ABSENT,ABSENT,ABSENT)
            yield env.timeout(100)
    if profile=='busy':env.process(competing())
    env.process(source());env.run()
    last=-1
    for p in status:
        if p.sent==ABSENT:continue
        assert p.sent==p.sample and p.start>=max(last,p.sent) and 4<=p.end-p.start<=12
        assert p.received==LOST or p.received>=p.end+6
        last=p.end
    return status

@dataclass(frozen=True)
class Frame:
    tick:int
    loc_at:int
    loc_v:int
    loc_d:int
    rad_v:int
    rad_d:int
    ref_at:int
    ref_a:int
    ref_b:int
    ref_same:int
    emitted:bool

def frames(trace,seed):
    blocks=['normal','normal','cadence','local','external','dual','shared','outage']
    rnd(seed,'order').shuffle(blocks)
    drift=rnd(seed,'drift')
    offsets=[drift.choice([-1,1])*drift.randint(1200000,3000000) for _ in range(2)]
    local,radio,ref=[rnd(seed,k) for k in ('ls','rs','ref')]
    packets=[];truth=[]
    for k,av,aa,bv,ba in trace:
        label=blocks[(k-1)//150] if k else 'normal'
        if k and k%10==0:truth.append(label)
        raw,acc=(bv,ba) if label=='shared' else (av,aa)
        speed,dec=round(raw*1e6),-round(acc*1e6)
        ramp=min(30,1+(k-1)%150)/30 if k else 0.
        ld=round(ramp*offsets[0]) if label in ('local','dual') else 0
        rd=round(ramp*offsets[1]) if label in ('external','dual') else 0
        sampled=not (label=='cadence' and k%2)
        emitted=sampled and label!='outage'
        loc_at=100*k+local.randint(5,22) if sampled else ABSENT
        lv=speed+local.randint(-120000,120000)
        la=dec+ld+local.randint(-200000,200000)
        rv=speed+radio.randint(-120000,120000)
        ra=dec+rd+radio.randint(-200000,200000)
        ref_at=100*k+ref.randint(8,80) if ref.random()>=.1 else ABSENT
        noise=ref.randint(-200000,200000)
        packets.append(Frame(k,loc_at,lv,la,rv,ra,ref_at,round(av*1e6)+noise,round(bv*1e6)+noise,speed+noise,emitted))
    assert len(packets)==1201 and len(truth)==120
    return packets,truth
