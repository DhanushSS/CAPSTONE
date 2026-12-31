"""Follow-up. Allow one arbitrary auxiliary-bias transition at an unknown second."""
import argparse,csv,json,random,gzip
from pathlib import Path
from collections import Counter
import numpy as np
from series import ROOT,observations,schedule,read
from drift import Support,project,references,flags,primary,close,AMP,INF,Q,E,RHO
from run import save,float5
from proofs import graph,shortest


def union_models(base,aux):
    """Return a lower and upper speed for every possible break at each second.

    Time x drive x candidate break. No labels or break locations as inputs.
    """
    n,T=aux.shape
    if T<2:raise ValueError('Need at least two seconds')
    cuts=np.arange(1,T)
    shape=(T,n,T-1)
    def inflate(x):return np.broadcast_to(x.T[:,:,None],shape).copy()
    m=(inflate(base.low),inflate(base.high),np.full(shape,-AMP,dtype=np.int64),
       np.full(shape,AMP,dtype=np.int64),inflate(np.where(aux==INF,-INF,aux-E)),
       inflate(np.where(aux==INF,INF,aux+E)))
    ok=np.broadcast_to(base.ok,(n,T-1)).copy()
    for direction in (range(T),range(T-1,-1,-1)):
        last=None
        for j in direction:
            cur=tuple(mat[j] for mat in m)
            if last is not None:
                r=np.where(cuts==max(j,last),2*AMP,RHO)
                widths=(10*Q,10*Q,r,r,r+10*Q,r+10*Q)
                cur=tuple(np.minimum(x,mat[last]+delta) if k%2 else np.maximum(x,mat[last]-delta)
                          for k,(x,mat,delta) in enumerate(zip(cur,m,widths)))
            step=close(cur)
            ok &= (step[0]<=step[1])&(step[2]<=step[3])&(step[4]<=step[5])
            for part,entry in zip(m,step):part[j]=np.where(ok,entry,0)
            last=j
    return Support(m[0].transpose(1,0,2),m[1].transpose(1,0,2),ok[:,None,:])


def decide(family,pair,opened):
    """Do not treat an empty set of candidate trajectories as a diagnosis."""
    possible=(family.ok & (family.low<=pair.high[:,:,None]) & (pair.low[:,:,None]<=family.high)).any(axis=2)
    valid=family.ok.any(axis=2)
    return opened&pair.ok&valid&~possible,valid


def confirmation(rows):
    with gzip.open(ROOT/'confirmation/drives.jsonl.gz','rt') as f:
        new=[json.loads(s) for s in f]
    with gzip.open(ROOT/'confirmation/truth.csv.gz','rt') as f:
        truth={(int(r['seed']),int(r['second'])):int(r['target_um_s']) for r in csv.DictReader(f)}
    allids=[*(r[0] for r in rows+new)]
    allmotion=[*(r[1] for r in rows+new)]
    assert [r[0] for r in new]==[s+i for s in (720000,722000) for i in range(100)]
    assert len(set(allids))==len(set(allmotion))==len(allids)==700
    return new,np.array([[truth[r[0],j] for j in range(1,121)] for r in new])


def jump(seed,case):
    rng=random.Random('vt-confirm-reset/'+str(seed))
    cut=rng.randrange(1,120)
    sign=rng.choice((-1,1))
    size=rng.randint(550000,850000)
    phase=rng.randrange(20)
    def bias(j):
        periodic=150000-30000*abs((j+phase)%20-10)
        flips=int(j>=cut) if case=='one_jump' else int(40<=j<80)
        return sign*size*(-1 if flips else 1)+periodic
    return [bias(i) for i in range(120)]


def alternate_check(model,i,packets,aux,stats):
    n,edges=graph(packets,aux)
    for cut in (1,24,60,75,119):
        start=len(aux)*10+3+cut
        trial=[(u,v,2000000 if min(u,v)==start and max(u,v)==start+1 else w) for u,v,w in edges]
        stats['partitions']+=1
        try:
            upper,_=shortest(n,trial,False)
            lower,_=shortest(n,trial,True)
        except ValueError:
            assert not model.ok[i,0,cut-1]
            stats['infeasible']+=1
            continue
        assert model.ok[i,0,cut-1]
        for j in range(120):
            k=13+j*10
            assert lower[k]==model.low[i,j,cut-1] and upper[k]==model.high[i,j,cut-1]
            stats['endpoints']+=2


def evaluate(dest):
    inputs,truth=read()
    confirm,t_new=confirmation(inputs)
    summaries=[];per_drive=[];verification=Counter()
    state=np.random.default_rng(720722)
    for cohort,rows,speeds,cases in [('exploration',inputs[:400],truth[:400],('joint','triangle','step','two_jumps')),
                                    ('confirmation',confirm,t_new,('one_jump','two_jumps','joint'))]:
        half=len(rows)//2
        weights=[state.multinomial(half,[1/half]*half,size=10000).astype(float) for _ in range(2)]
        for case in cases:
            ref,aux,ideal=observations(rows,'joint' if case in ('one_jump','two_jumps') else case)
            if case in ('one_jump','two_jumps'):
                shift=np.array([jump(r[0],case) for r in rows],dtype=np.int64)
                aux=np.where(ideal==INF,INF,ideal+shift)
            base=references(ref)
            y,opened,truth_label,old=schedule(rows,'long')
            pos=opened&truth_label;neg=opened&~truth_label
            pair=primary(y,400)
            wide=project(base,aux,2*AMP);slow=project(base,aux)
            wide_f=flags(pair,wide,opened);slow_f=flags(pair,slow,opened)
            assert not (wide_f&neg).any()
            new=np.zeros_like(pos);supported=np.zeros_like(slow.ok)
            for start in range(0,len(rows),40):
                sl=slice(start,start+40)
                def part(s):return Support(s.low[sl],s.high[sl],s.ok[sl])
                models=union_models(part(base),aux[sl])
                new[sl],supported[sl]=decide(models,part(pair),opened[sl])
                if case!='two_jumps':
                    true=speeds[sl,:,None]
                    assert (models.ok & (models.low<=true)&(true<=models.high)).any(axis=2).all()
                if cohort=='confirmation' and start in (0,120):
                    alternate_check(models,0,ref[start],aux[start],verification)
            if case!='two_jumps':
                assert not (wide_f&~new).any() and not (new&neg).any()
            if case in ('joint','triangle'):assert not (new&~slow_f).any()
            counts=dict(fault=pos,other=neg,old=old,wide_correct=pos&wide_f,wide_false=neg&wide_f,
                slow_correct=pos&slow_f,slow_false=neg&slow_f,slow_empty=~slow.ok,
                reset_correct=pos&new,reset_false=neg&new,reset_empty=~supported,
                reset_only=pos&new&~wide_f,wide_only=pos&wide_f&~new)
            counts={k:v.sum(axis=1) for k,v in counts.items()}
            for i,row in enumerate(rows):
                per_drive.append(dict(cohort=cohort,case=case,seed=row[0],traffic='sumo' if i<half else 'stops',
                                      **{k:int(v[i]) for k,v in counts.items()}))
            delta=counts['reset_only']-counts['wide_only']
            def weighted(x):return [w@z for w,z in zip(weights,(x[:half],x[half:]))]
            a,b=weighted(delta),weighted(counts['fault'])
            for name,sl,num,den in [('sumo',slice(half),a[0],b[0]),('stops',slice(half,None),a[1],b[1]),
                                    ('main',slice(None),a[0]+a[1],b[0]+b[1])]:
                agg={k:int(v[sl].sum()) for k,v in counts.items()}
                lo,hi=np.percentile(100*num/den,[2.5,97.5])
                summaries.append(dict(cohort=cohort,case=case,traffic=name,drives=len(rows[sl]),**agg,
                    gain_pp=float5(100*delta[sl].sum()/agg['fault']),lo=float5(lo),hi=float5(hi),
                    reset_pct=float5(100*agg['reset_correct']/agg['fault']),
                    drives_improved=int((delta[sl]>0).sum()),drives_with_reset_errors=int((counts['reset_false'][sl]>0).sum())))
            print('Completed',cohort,case,flush=True)
    save(dest/'reset_drives.csv',per_drive)
    save(dest/'reset.csv',summaries)
    with (dest/'reset_audit.json').open('x') as f:json.dump(verification,f,indent=2,sort_keys=True)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('dest',type=Path)
    evaluate(p.parse_args().dest)
