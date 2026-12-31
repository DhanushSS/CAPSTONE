"""Frozen experiment runner. All detectors consume observations before labels are scored."""
from pathlib import Path
import sys, csv, gzip, io, argparse, json
import numpy as np
from drift import references,project,primary,flags,Support,AMP,RHO,INF
from series import ROOT,CASES,VALID,read,observations,schedule,DESIGN

RATES=(0,10000,25000,50000,100000,250000,500000,1000000,2000000)
BASE=('ref','raw','wide','bounded','constant','block','ideal')
KEYS=('cohort','scenario','ms','schedule','traffic')
SCORES=('open_fault','open_other','earlier_wrong','pair_fault','wide_only','bounded_only','both','neither','new_aux_missing')


def float5(x):return round(float(x),5)


def save(path,rows):
    with path.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows)


def old_one(refs,y,pair,opened):
    sys.path.insert(0,str(ROOT/'prior'))
    import one_change
    f=np.zeros_like(opened)
    valid=np.zeros_like(opened)
    for i,(packets,obs) in enumerate(zip(refs,y,strict=True)):
        result=one_change.solve(packets,[None if a==INF else int(a) for a in obs])
        ok=result.valid[:,:,None]
        inside=((pair.low[i].reshape(-1,1,5)<=result.upper)&
                (pair.high[i].reshape(-1,1,5)>=result.lower)&ok).any(axis=1)
        valid[i]=np.repeat(ok.any(axis=1),5)
        f[i]=opened[i]&pair.ok[i]&valid[i]&~inside.ravel()
    return f,valid


def block_support(refs,y):
    pieces=[]
    for a in range(0,len(refs),25):
        part=refs[a:a+25]
        b=references([[block] for r in part for block in r])
        g=project(b,y[a:a+25].reshape(-1,5))
        pieces.append([g.low.reshape(len(part),-1),g.high.reshape(len(part),-1),
                       np.repeat(g.ok,5,axis=1).reshape(len(part),-1)])
    return Support(*(np.vstack(v) for v in zip(*pieces)))


def methods(r,a,raw,blocks=True):
    b=references(r)
    res={'ref':b,'raw':project(b,a,0,0),'wide':project(b,a,2*AMP),
         'bounded':project(b,a),'constant':project(b,a,0)}
    if blocks:res['block']=block_support(r,a)
    res['ideal']=project(b,raw,0,0)
    return b,res


def check_bounds(target,truth):
    good=target.ok&(target.low<=truth)&(target.high>=truth)
    assert np.all(good)
    return good.size


def replay(dest):
    if not __debug__:raise RuntimeError('Enable assertions')
    dest.mkdir(exist_ok=False,parents=True)
    counts=[];sweep=[];audit={'containment':0,'new_drives':0,'rows':0}
    with (dest/'decisions.csv.gz').open('xb') as fb, gzip.GzipFile(filename='',fileobj=fb,mode='wb',
                mtime=0,compresslevel=5) as gz,io.TextIOWrapper(gz,newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['cohort','scenario','ms','schedule','seed','second','open','shared','earlier_wrong','pair',
                    'aux',*BASE,'earlier_one'])
        for dataset in ('data','historical'):
            rows,truth=read(dataset)
            fresh=dataset=='data'
            if fresh:audit['new_drives']=len(rows)
            for case in (CASES if fresh else ('twice','plus_one')):
                r,a,raw=observations(rows,case)
                ref,ests=methods(r,a,raw)
                if case in VALID:
                    for name in ('bounded','wide','ideal','block','ref'):
                        audit['containment']+=check_bounds(ests[name],truth)
                    if case!='triangle':
                        audit['containment']+=check_bounds(ests['constant'],truth)
                    assert np.all(ests['wide'].low<=ests['bounded'].low)
                    assert np.all(ests['wide'].high>=ests['bounded'].high)
                tests=[(400,'long')]
                if case=='joint':tests.extend([(100,'long'),(400,'mixed')])
                for ms,mode in tests:
                    obs,eligible,y,old=schedule(rows,mode)
                    pair=primary(obs,ms)
                    results={k:(flags(pair,target,eligible),np.broadcast_to(target.ok,y.shape)) for k,target in ests.items()}
                    if not fresh:results['earlier_one']=old_one(r,a,pair,eligible)
                    yes=eligible&y
                    no=eligible&~y
                    wide=results['wide'][0]
                    new=results['bounded'][0]
                    if case in VALID:
                        assert not (wide&~new).any() and not (new&no).any()
                        assert not (new&~results['ideal'][0]).any()
                        assert not (results['block'][0]&~new).any()
                        if case!='triangle':assert not (new&~results['constant'][0]).any()
                    metrics=[yes,no,old,pair.ok&yes,wide&~new&yes,new&~wide&yes,new&wide&yes,
                             ~new&~wide&yes,new&~wide&yes&(a==INF)]
                    unit=dict(zip(SCORES,[x.sum(axis=1) for x in metrics]))
                    saved=[]
                    for method in (*BASE,'earlier_one'):
                        if method not in results:
                            saved.append(np.full_like(yes,-2,dtype=np.int8))
                            continue
                        f,ok=results[method]
                        unit[method+'_hits']=(yes&f).sum(axis=1)
                        unit[method+'_false']=(no&f).sum(axis=1)
                        unit[method+'_infeasible']=(eligible&~ok).sum(axis=1)
                        saved.append(np.where(ok,f.astype(np.int8),-1))
                    obs_columns=np.stack([eligible,y,old,pair.ok,(a!=INF),*saved],axis=2)
                    for i,row in enumerate(rows):
                        group=('sumo' if i<(200 if fresh else 100) else
                               'stops' if i<400 or not fresh else 'close')
                        entry=dict(zip(KEYS,[dataset,case,ms,mode,group]),seed=row[0])
                        entry.update({key:int(v[i]) for key,v in unit.items()})
                        for k in ('hits','false','infeasible'):entry.setdefault('earlier_one_'+k,'')
                        counts.append(entry)
                        w.writerows([dataset,case,ms,mode,row[0],t+1,*arr] for t,arr in enumerate(obs_columns[i].tolist()))
                    audit['rows']+=y.size
                    if fresh and case in ('joint','triangle','step') and ms==400 and mode=='long':
                        for rate in RATES:
                            support=project(ref,a,rate)
                            pred=flags(pair,support,eligible)
                            for name,sl in (('main',slice(400)),('close',slice(400,None))):
                                sweep.append(dict(scenario=case,traffic=name,rate_m_s_per_s=rate/1e6,
                                    faults=int(yes[sl].sum()),other=int(no[sl].sum()),correct=int((pred&yes)[sl].sum()),
                                    wrong=int((pred&no)[sl].sum()),infeasible_drives=int((~support.ok[sl]).sum())))
                print(dataset,case,'completed',flush=True)
    assert audit['rows']==768000
    save(dest/'drives.csv',counts)
    save(dest/'rate_sensitivity.csv',sweep)
    with (dest/'checks.json').open('x') as f:json.dump(audit,f,indent=2,sort_keys=True)


def summarize(dest):
    with (dest/'drives.csv').open() as f:units=list(csv.DictReader(f))
    rng=np.random.default_rng(710712714)
    intervals=[];rates=[]
    weights={n:rng.multinomial(n,[1/n]*n,size=(2,10000)).astype(float) for n in (100,200)}
    for key in dict.fromkeys(tuple(r[k] for k in KEYS[:4]) for r in units):
        context=dict(zip(KEYS[:4],key))
        subset=[r for r in units if all(r[k]==v for k,v in context.items())]
        groups={};draws={}
        for name in ('sumo','stops','close'):
            records=[r for r in subset if r['traffic']==name]
            if not records:continue
            cols=[k for k in records[0] if k not in (*KEYS,'seed') and records[0][k]!='']
            vals=np.array([[int(x[k]) for k in cols] for x in records])
            groups[name]=dict(zip(cols,vals.T))
            matrix=weights[len(vals)][int(name=='stops')]@vals
            draws[name]=dict(zip(cols,matrix.T))
        groups['main']={k:np.concatenate((groups['sumo'][k],groups['stops'][k])) for k in groups['sumo']}
        draws['main']={k:draws['sumo'][k]+draws['stops'][k] for k in draws['sumo']}
        for g,stats in groups.items():
            totals={k:int(a.sum()) for k,a in stats.items()}
            res=draws[g]
            pair=totals['bounded_only']-totals['wide_only']
            assert totals['bounded_hits']-totals['wide_hits']==pair
            assert totals['open_fault']==sum(totals[k] for k in SCORES[4:8])
            den=totals['open_fault'];base=totals['open_other']
            lo,hi=np.percentile((res['bounded_only']-res['wide_only'])*100/res['open_fault'],[2.5,97.5])
            meta={**context,'traffic':g,'drives':len(stats['open_fault'])}
            intervals.append(dict(**meta,**{k:totals[k] for k in SCORES},gain_pp=float5(100*pair/den),
                    ci_low=float5(lo),ci_high=float5(hi),
                    positive_drives=int((stats['bounded_only']>stats['wide_only']).sum()),
                    negative_drives=int((stats['bounded_only']<stats['wide_only']).sum())))
            for name in (*BASE,'earlier_one'):
                col=name+'_hits'
                if col not in stats:continue
                hits=totals[col];wrong=totals[name+'_false']
                lower,upper=np.percentile(100*res[col]/res['open_fault'],[2.5,97.5])
                rates.append(dict(**meta,method=name,faults=den,correct=hits,recovery_pct=float5(100*hits/den),
                    ci_low=float5(lower),ci_high=float5(upper),other_open=base,false=wrong,
                    false_pct=float5(100*wrong/base),drives_with_false=int((stats[name+'_false']>0).sum()),
                    infeasible_open=totals[name+'_infeasible'],drives_with_infeasibility=int((stats[name+'_infeasible']>0).sum()),
                    other_abstentions=den+base-hits-wrong-totals[name+'_infeasible']))
    for case,expected in (('twice',671),('plus_one',9491)):
        result=[a for a in rates if a['cohort']=='historical' and a['traffic']=='main' and
                a['scenario']==case and a['method']=='earlier_one']
        assert len(result)==1 and result[0]['false']==expected
    save(dest/'paired.csv',intervals)
    save(dest/'rates.csv',rates)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('dest',type=Path)
    args=p.parse_args()
    replay(args.dest)
    summarize(args.dest)
