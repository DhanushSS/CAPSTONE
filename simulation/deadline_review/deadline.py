"""Exploratory equal-deadline evaluation. Run from extracted VerdictTrace_Simulation."""
from pathlib import Path
import os,sys,tempfile,hashlib,gzip,csv,json,random,io
from collections import Counter
from unittest.mock import patch
from dataclasses import replace
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
HERE=Path(__file__).resolve().parent
ROOT=Path.cwd().resolve()
sys.path[:0]=[str(ROOT/'bias_study'),str(ROOT/'extension'),str(ROOT)]
import numpy as np
import bias_simulation as bs
from inputs import build
from train import (LABELS,export,top,RandomForestClassifier,StandardScaler,
                   LogisticRegression,make_pipeline)
from advisory import decision
from features import observe
from score import interval
from sklearn.metrics import f1_score,confusion_matrix
PLAN='3ffc1d33c6623663540aa5b38c7d7f75de91d52b05b207d617540f95cbe74b8d'
MODES=['RF79','RF19','LR79','LR19','RF79_open']
def train_all(dest):
    fit,cal=build('fit'),build('cal')
    ids=set(fit['ids'])|set(cal['ids'])
    assert len(ids)==200
    models={}
    for key in MODES[:-1]:
        width=int(key[2:])
        model=RandomForestClassifier(n_estimators=200,random_state=9137,max_depth=12,
                min_samples_leaf=8,max_features="sqrt",n_jobs=1) if key.startswith('RF') else make_pipeline(
                StandardScaler(),LogisticRegression(C=1.,max_iter=2500))
        model.fit(fit['x'][:,:width],fit['y'])
        assert model.classes_.tolist()==list(range(7))
        pred,_,bins=top(model,cal['x'][:,:width])
        n=np.bincount(bins,minlength=35)
        hits=np.bincount(bins,weights=pred==cal['y'],minlength=35)
        rel=np.where(n>=20,(hits+1)/(n+2),0.).round(8)
        models[key]=(model,width,n,rel)
    export(models['RF79'],dest)
    assert (dest/'model.json.gz').read_bytes()==bs.MODEL.read_bytes()
    print('Exact forest regenerated. Training and calibration sessions:',len(ids),flush=True)
    return models,ids
def session(group,i):
    if group=='route':return bs.road.make(50000+i)
    with patch.object(bs.drives,'key',lambda *p:bs.scenes.key('vt-equal-deadline-1',*p)),patch.dict(bs.drives.SESSIONS,{'transfer':120}):
        return bs.drives.generate('transfer',i)
def scenario(d,delayed):
    rng=random.Random('tail-test-'+d.session)
    radio=tuple(replace(p,seen_ms=p.seen_ms+120) if delayed and rng.random()<.1 else p for p in d.radio)
    return d.local,radio
def extract(s,axis,tick,limit):
    clipped=[tuple(v for v in side if tick-50<=v.tick<=tick) for side in s]
    views=[bs.visible(side,tick,limit) for side in clipped]
    for side,original in zip(views,clipped):
        valid={p.tick for p in original if p.tick<=tick and p.seen_ms<=tick*100+limit}
        assert all(p.tick in valid for p in side)
    return observe(*views,axis,tick)
def predict_all(models,x):
    complete=(x[:,8]>0)&(x[:,9]>0)
    out={}
    for key in MODES:
        model,width,n,rel=models[key.split('_')[0]]
        p,_,bins=top(model,x[:,:width])
        q=rel[bins]
        reasons=np.array([decision(LABELS[i],ok,int(size),float(prob),key!='RF79_open') for i,ok,size,prob in zip(p,complete,n[bins],q)])
        ans=np.where(reasons=='answered',p,-1)
        allowed=complete & (~np.isin(p,[0,5]) if key!='RF79_open' else True)
        out[key]=p,q,reasons,ans,allowed
    return out
def rate(num,den):
    return round(float(num)/float(den),9) if den else None
def ratio(n,d):
    return np.divide(n,d,out=np.full(len(n),np.nan),where=d>0)
def estimate(x):
    return dict(estimate=round(float(x[0]),9) if np.isfinite(x[0]) else None,ci=interval(x[1:]))
def rank(y,p,q,allowed,ties):
    order=np.flatnonzero(allowed)
    quota=len(y)//4
    if len(order)<quota:return None
    selected=order[np.lexsort((ties[order],-q[order]))][:quota]
    cutoff=q[selected[-1]]
    hard=allowed&(q>cutoff)
    tie=allowed&(q==cutoff)
    left=quota-hard.sum()
    wrong=(p!=y)
    base=(hard&wrong).sum()
    bad=int(wrong[selected].sum())
    lo=int(base+max(0,left-(tie&~wrong).sum()))
    hi=int(base+min(left,(tie&wrong).sum()))
    assert lo<=bad<=hi
    return dict(n=quota,wrong=bad,min_wrong=lo,max_wrong=hi,tied=int(tie.sum()),taken=int(left),cutoff=float(cutoff))
def analyze(y,out40,out100,w,ties):
    results,arrays={},{}
    def totals(a):return w@a.reshape(-1,120).sum(axis=1)
    def unit(a):
        ok=a>=0
        bad=ok&(a!=y)
        return dict(answered=int(ok.sum()),wrong=int(bad.sum()),correct=int((ok&~bad).sum()),
                    unanswered=int((~ok).sum()),risk=rate(bad.sum(),ok.sum()),coverage=rate(ok.sum(),len(y)),
                    yield_correct=rate((ok&~bad).sum(),len(y)))
    def sing(p,a):
        return {**unit(a),'forced_macro_f1':round(float(f1_score(y,p,average='macro')),9),
                 'forced_matrix':confusion_matrix(y,p,labels=list(range(7))).tolist()}
    for tag in MODES:
        p0,q0,r0,a,_=out40[tag]
        p1,q1,r1,b,may=out100[tag]
        locked=np.where(a>=0,a,b)
        assert (locked[a>=0]==a[a>=0]).all()
        extra=(a<0)&(locked>=0)
        extra_bad=extra&(locked!=y)
        added,added_bad=totals(extra),totals(extra_bad)
        answer=totals(locked>=0)
        error=totals((locked>=0)&(locked!=y))
        t100=totals(b>=0)
        err100=totals((b>=0)&(b!=y))
        diff=locked!=b
        classes={}
        for j,name in enumerate(LABELS):
            f=(y==j)
            classes[name]=dict(total=int(f.sum()),answered=int((f&(locked>=0)).sum()),
                             wrong=int((f&(locked>=0)&(locked!=y)).sum()),added=int((extra&f).sum()),
                             added_wrong=int((extra_bad&f).sum()))
        z=dict(ms40=sing(p0,a),ms100=sing(p1,b),review=unit(locked),
               extra=int(extra.sum()),extra_wrong=int(extra_bad.sum()),added_correct=int((extra&~extra_bad).sum()),
               extra_sources=dict(Counter(r0[extra].tolist())),classes=classes,
               added_risk=estimate(ratio(added_bad,added)),gain=estimate(added/len(y)),
               different=int(diff.sum()),dropped=int(((a>=0)&(b<0)).sum()),revised=int((diff&(b>=0)).sum()),
               locked_minus_single_coverage=estimate((answer-t100)/len(y)),
               locked_minus_single_risk=estimate(ratio(error,answer)-ratio(err100,t100)),
               ranked_25=rank(y,p1,q1,may,ties))
        assert z['different']==z['dropped']+z['revised']
        z['point_target']=bool(added[0]>=.05*len(y) and added_bad[0]<=.01*added[0])
        results[tag]=z
        arrays[tag]=locked,answer,ratio(error,answer)
    c,a,r=arrays['RF79']
    for tag,(p,at,rt) in arrays.items():
        both=(c>=0)&(p>=0)
        results[tag]['candidate_minus_method']=dict(common=int(both.sum()),candidate_wrong=int((both&(c!=y)).sum()),
            method_wrong=int((both&(p!=y)).sum()),coverage=estimate((a-at)/len(y)),risk=estimate(r-rt))
    return results
def run(dest):
    if not __debug__ or hashlib.sha256((HERE/'PLAN.md').read_bytes()).hexdigest()!=PLAN:raise ValueError('Plan or interpreter settings changed')
    dest.mkdir(exist_ok=False,parents=True)
    bs.prepare()
    with tempfile.TemporaryDirectory() as t:
        models,ids=train_all(Path(t))
    known=bs.prior_ids()
    for f in (ROOT/'bias_study/results').glob('*.csv.gz'):
        with gzip.open(f,'rt') as stream:known.update(a['session'] for a in csv.DictReader(stream))
    assert len(known)==1320 and not known&ids
    known.update(ids)
    report=dict(plan=PLAN,labels=LABELS,groups={})
    for j,group in enumerate(['changed','route']):
        ds=[session(group,i) for i in range(120)]
        new={d.session for d in ds}
        assert len(new)==120 and not new&known
        known.update(new)
        y=np.array([LABELS.index(q) for d in ds for q in d.truth])
        ties=np.random.default_rng(290000+j).permutation(len(y))
        w=np.random.default_rng(870000+j).multinomial(120,np.full(120,1/120),size=2000)
        w=np.vstack([np.ones(120,dtype=int),w])
        for delayed in (False,True):
            label=group+('_tail' if delayed else '_native')
            x={k:[] for k in [40,100]}
            for d in ds:
                s=scenario(d,delayed)
                for sec in range(1,121):
                    for limit in x:
                        x[limit].append(extract(s,d.axis,sec*10,limit))
            p0,p1=[predict_all(models,np.array(x[k])) for k in x]
            results=analyze(y,p0,p1,w,ties)
            report['groups'][label]=results
            print(label,[(k,v['review']['answered'],v['review']['wrong'],v['different']) for k,v in results.items()],flush=True)
            buf=io.StringIO(newline='')
            writer=csv.writer(buf,lineterminator='\n')
            writer.writerow(['drive','second','axis','truth','tie',*[k+'_'+m+'_'+suffix for k in MODES for m in ('40','100') for suffix in ('forced','reliability','reason')]])
            for i in range(len(y)):
                d=ds[i//120]
                writer.writerow([d.session,i%120+1,d.axis,LABELS[y[i]],int(ties[i]),*[v for k in MODES for r in (p0,p1) for v in (LABELS[r[k][0][i]],r[k][1][i],r[k][2][i])]])
            (dest/(label+'.csv.gz')).write_bytes(gzip.compress(buf.getvalue().encode(),mtime=0))
    assert len(known)==1760
    (dest/'results.json').write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n')
if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'replication')
