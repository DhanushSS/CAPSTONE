"""Original observation functions from the identity study. Imports reduced for offline replay."""
import random
from position import Observation
def streams(seed):
    def vector(label,n):
        r=random.Random('vt-evidence-v1/'+str(seed)+'/'+label)
        return [r.random() for _ in range(n)]
    return (vector('id',1201),vector('lag',1201),vector('log',1201),
            vector('idblock',24),vector('dropblock',24),vector('falseblock',24))
def rand(seed,kind):return random.Random('vt-position-v1/'+str(seed)+'/'+kind)
def options(cache,forced=None):
    seed=cache['seed']
    ri,rt,rj,rb,_,_=streams(seed)
    a,b,c=(rand(seed,name) for name in ('track','packet','unavailable'))
    noise=[a.randint(-1500000,1500000) if c.random()>=.10 else None for _ in range(1201)]
    packet=[b.randint(-1500000,1500000) for _ in range(1201)]
    pos=cache['positions'];speed=cache['speeds']
    def build(case,k,t,link):
        lrx,local,send,radio,zrx,ref_a,clear,busy=cache['events'][k]
        block=(k-1)//50
        perturbed=case not in ('clean','stale')
        swap=(ri[k]<.01 if case=='mixed' else perturbed and rb[block]<.01)
        if forced is not None:swap=forced[block]
        lag=3 if case=='stale' else int(4*rt[k]) if case=='variable' else int(perturbed and rt[k]<.5)
        log='?' if perturbed and rj[k]<.20 else ('N' if send<0 else 'Y')
        age_index=k-lag
        # For the very first checkpoint the first three ticks only supply primary and track readings.
        if age_index<0:raise ValueError('unavailable warm-up tick')
        deadline=t*100+100
        arrival=busy if link=='busy' else clear
        z=None;zx=None
        if 0<=zrx<=deadline:
            z=speed[age_index][int(swap)] + (ref_a-speed[k][0])
            zx=pos[age_index][int(swap and case!='split')]+packet[k]
        anchor=None if noise[k] is None else pos[k][int(swap and case=='coupled')]+noise[k]
        return Observation(local if 0<=lrx<=deadline else None,radio if 0<=arrival<=deadline else None,z,anchor,zx,log)
    return build
