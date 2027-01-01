"""Compare alert rules on identical observations. Cache arrays never enter the public kit."""
import argparse,csv,json,sys
from collections import deque
from pathlib import Path
import numpy as np
from policy import BASE,CARRY,NEAR_STOP,NS
HERE=Path(__file__).resolve().parent


def contexts(meta,speed,p):
    # Compute all comparison masks in a single pass, resetting per receiver.
    f=np.zeros((5,len(p)),dtype=bool)
    rx=-1
    for i,((r,k,s,t),v,q) in enumerate(zip(meta.tolist(),speed.tolist(),p.tolist(),strict=True)):
        if r!=rx:
            rx=r
            last={}
            unrestricted={}
            moving={}
            speed_trace={}
        hit=q>=BASE
        prior=unrestricted.get(k)
        if prior:
            while prior and prior[0][0]<t-5*NS:prior.popleft()
            f[0,i]=any(at<t and origin<s for at,origin in prior)
        if hit:
            if prior is None:prior=unrestricted[k]=deque()
            prior.append((t,s))
        segment=moving.pop(k,None)
        if v>=NEAR_STOP:
            hits=deque()
            if segment is not None:
                origin,when,events=segment
                if 20_000_000<=s-origin<=2_500_000_000 and 0<t-when<=2_500_000_000:
                    hits=events
            while hits and t-hits[0]>5*NS:hits.popleft()
            f[3,i]=len(hits)>=2
            if hit:hits.append(t)
            moving[k]=(s,t,hits)
        end=speed_trace.get(k)
        sharp=False
        if end and v<NEAR_STOP:
            send,arrival,prev_v,prev_sharp=end
            if 20_000_000<=s-send<=2_500_000_000 and 0<t-arrival<=2_500_000_000:
                sharp=prev_sharp if prev_v<NEAR_STOP else prev_v-v>=1 and (prev_v-v)*NS>=4*(s-send)
        speed_trace[k]=(s,t,v,sharp)
        f[4,i]=sharp
        old=last.pop(k,None)
        if v<NEAR_STOP:
            if old:
                prev,recv,anchor=old
                if (20_000_000<=s-prev<=2_500_000_000 and 0<t-recv<=2_500_000_000
                        and t-anchor<=15*NS):
                    last[k]=(s,t,anchor)
                    f[1,i]=t-anchor<=5*NS
                    f[2,i]=True
            if hit:
                last[k]=(s,t,t)
    return {'carry':f[0],'stopped_now':f[0]&(speed<NEAR_STOP),'episode':f[1],'episode15':f[2],'dual':f[2]|f[3],
            'onset':(f[2]&f[4])|f[3]}


def fit_cut(batches,limit,conditional=False):
    # No threshold can split a score tie. Consider a no-extra-alert option.
    options=np.unique(np.concatenate([p[ok] for p,y,ok in batches]+[[1.01]]))
    if conditional:
        options=np.unique(np.r_[options[options<BASE],BASE])
    else:
        options=options[options>=BASE]
    objective=np.zeros(len(options))
    feasible=np.ones(len(options),bool)
    for p,y,ok in batches:
        base=p>=BASE if conditional else np.zeros_like(y)
        def count(label):
            ordered=np.sort(p[label&ok&~base])
            return int((base&label).sum())+len(ordered)-np.searchsorted(ordered,options)
        tp=count(y)
        fp=count(~y)
        feasible&=fp<=limit*(~y).sum()
        objective+=2*tp/(y.sum()+tp+fp)
    if not feasible.any():
        raise ValueError('No feasible cutoff')
    return float(options[np.flatnonzero(feasible&(objective==objective[feasible].max()))[-1]])


def fit(cache,manifest):
    pool=[]
    for m in manifest:
        if m['split']!='Validation': continue
        assert m['scene'].startswith('highway_') and m['cut']==BASE
        with np.load(cache/m['file']) as z:
            p,y=z['p'],z['y']
            ctx=contexts(z['meta'],z['speed'],p)
            pool.append((p,y,ctx['episode']))
    assert len(pool)==10
    hold=fit_cut([(p,y,np.ones_like(y)) for p,y,_ in pool],.001)
    tune=fit_cut(pool,.01,True)
    return dict(strict=hold,episode=tune)


def rules(p,ctx,cuts):
    base=p>=BASE
    return {'current':base,**{name:base|(mask&(p>=CARRY)) for name,mask in ctx.items()},
            'episode_tuned':base|(ctx['episode']&(p>=cuts['episode'])),
            'strict':p>=cuts['strict']}


def scores(y,h,weight):
    tp,fp,fn,tn=[int(t.sum()) for t in (h&y,h&~y,~h&y,~h&~y)]
    weighted=2*weight[h&y].sum()/(weight[y].sum()+weight[h].sum())
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,fpr=fp/(fp+tn),precision=tp/(tp+fp) if tp+fp else None,
           recall=tp/(tp+fn),f1=2*tp/(2*tp+fp+fn),weighted_f1=weighted)


def save(path,records):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=records[0])
        w.writeheader()
        w.writerows(records)


def run(cache,dest,allow_partial=False):
    manifest=json.loads((cache/'manifest.json').read_text())
    if not allow_partial and len(manifest)<22: raise ValueError('Incomplete primary cache')
    dest.mkdir(parents=True,exist_ok=True)
    cuts=fit(cache,manifest)
    print(cuts,flush=True)
    (dest/'cuts.json').write_text(json.dumps(cuts,indent=2)+'\n')
    with (HERE.parent/'fleet/guarded.csv').open() as f:
        prior={(r['split'],r['scene'],float(r['position_error_m']),float(r['channel_error'])):r for r in csv.DictReader(f)
              if r['rule']=='carry' and r['policy']=='guard' and r['delay_ms']=='200'}
    values=[]
    for m in manifest:
        with np.load(cache/m['file']) as z:
            y,p,weight=z['y'],z['p'],z['weights']
            ctx=contexts(z['meta'],z['speed'],p)
            found=rules(p,ctx,cuts)
            key=(m['split'],m['scene'],m['jitter'],m['error'])
            for name,h in found.items():
                if name=='carry' and key in prior:
                    old=prior[key]
                    assert int(old['tp'])==int((y&h).sum()) and int(old['fp'])==int((~y&h).sum())
                result=scores(y,h,weight)
                if m['split']=='Validation' and name in ('current','carry','episode_tuned','strict'):
                    assert result['fpr']<=(.001 if name=='strict' else .01)
                values.append(dict(**{k:v for k,v in m.items() if k!='file'},method=name,**result))
            if m['split']!='Validation':
                print(m['scene'],m['jitter'],m['error'],[(v['method'],round(v['f1'],4),v['fp']) for v in values[-len(found):]],flush=True)
    save(dest/'scores.csv',values)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep assertions enabled')
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('cache',type=Path)
    a.add_argument('dest',type=Path)
    a.add_argument('--partial',action='store_true')
    args=a.parse_args()
    run(args.cache,args.dest,args.partial)
