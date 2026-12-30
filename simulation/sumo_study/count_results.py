"""Drive-level comparisons. Call on a directory with a saved motion, telemetry and case file."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,gzip,json,os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from sumo_evaluate import METHODS,PLAN
from traffic import FIRST

LABELS=('normal','cadence','local','external','dual','shared','outage')
def rate(n,d):
    return round(float(n)/int(d),9) if int(d)>0 else None
def ci(num,den):
    ok=den>0
    return [round(float(q),9) for q in np.quantile(num[ok]/den[ok],[.025,.975])] if ok.any() else None
def outcome(y,p):
    ans=p!='unknown'
    err=ans&(p!=y)
    n=int(ans.sum());b=int(err.sum())
    return dict(n=len(p),answers=n,wrong=b,correct=n-b,withheld=len(p)-n,coverage=rate(n,len(p)),
        error=rate(b,n),correct_per_case=rate(n-b,len(p)))
def score(rows,seed):
    assert len(rows)==14400
    w=np.random.default_rng(seed).multinomial(120,np.full(120,1/120),size=2000)
    def resample(mask):return w@mask.reshape(-1,120).sum(axis=1)
    def extra(y,p,v):
        assert np.all(p[v!='unknown']==v[v!='unknown'])
        add=(p!='unknown')&(v=='unknown')
        mistakes=add&(y!=p)
        counts=resample(add)
        err=resample(mistakes)
        return dict(added=int(add.sum()),wrong=int(mistakes.sum()),correct=int((add&~mistakes).sum()),
            coverage_gain=rate(add.sum(),len(p)),gain_ci=ci(counts,np.full(len(w),len(p))),
            added_error=rate(mistakes.sum(),add.sum()),error_ci=ci(err,counts))
    y=np.array([r['truth'] for r in rows])
    cases={key:np.array([r[key] for r in rows]) for key in METHODS}
    results={}
    for k,p in cases.items():
        item=outcome(y,p)
        item['classes']={a:outcome(y[y==a],p[y==a]) for a in LABELS}
        if k=='review':
            item['change']=extra(y,p,cases['first'])
            item['point_target']=bool(item['change']['coverage_gain']>=.05 and item['change']['added_error']<=.01)
        elif k not in ('first','single'):
            item['change']=extra(y,p,cases['review'])
        results[k]=item
    single=cases['single'];rev=cases['review']
    diff=single!=rev
    comp=dict(different=int(diff.sum()),lost_at_100=int((diff&(single=='unknown')).sum()),
        changed_label=int((diff&(single!='unknown')).sum()),
        review_correct_only=int(((rev==y)&diff).sum()),single_correct_only=int(((single==y)&diff).sum()))
    # An identical triple (A, A, B) has opposite interpretations depending on the target.
    normal=[r for r in rows if r['truth']=='normal']
    available=[r for r in normal if r['radio'] and r['ref_b'] and r['local']]
    far=[r for r in available if int(r['separated'])]
    assert all(int(r['flag_b']) for r in far)
    assert all(int(r['flag_a'])==0 for r in normal)
    pair=dict(scheduled=len(normal),available=len(available),separated=len(far),
           flagged_at_separation=sum(int(r['flag_b']) for r in far),
           discrepant=sum(int(r['flag_b']) for r in normal),
           newly_answered=sum(r['wrong_actor']=='shared' and r['review']=='unknown' for r in normal))
    return dict(methods=results,comparison=comp,normal_pairs=pair,
        reason40=dict(Counter(r['reason40'] for r in rows)),reason100=dict(Counter(r['reason100'] for r in rows)))
def load(folder,roads=None):
    roads=tuple(roads or FIRST)
    grouped=defaultdict(list)
    with gzip.open(folder/'decisions.csv.gz','rt') as s:
        for r in csv.DictReader(s):grouped[(r['road'],r['profile'])].append(r)
    assert len(grouped)==2*len(roads)
    stats={'plan':PLAN,'groups':{},'motion':{},'network':{},'profile_differences':{}}
    for (road,mode),rr in grouped.items():
        assert [(int(r['seed']),int(r['second'])) for r in rr]==[(FIRST[road]+i,j) for i in range(120) for j in range(1,121)]
        stats['groups'][road+'_'+mode]=score(rr,FIRST[road]+312)
    for road in roads:
        clear,busy=[grouped[road,mode] for mode in ('clear','busy')]
        assert [(x['seed'],x['second'],x['truth']) for x in clear]==[(x['seed'],x['second'],x['truth']) for x in busy]
        w=np.random.default_rng(FIRST[road]+312).multinomial(120,np.full(120,1/120),size=2000)
        def profile_diff(k):
            diff=np.array([int(b[k]!='unknown')-int(a[k]!='unknown') for a,b in zip(clear,busy)])
            q=w@diff.reshape((120,120)).sum(1)
            return dict(answers=int(diff.sum()),coverage=rate(diff.sum(),len(diff)),ci=ci(q,np.full(len(w),len(diff))))
        stats['profile_differences'][road]={k:profile_diff(k) for k in METHODS}
    values=defaultdict(list)
    with gzip.open(folder/'motion.csv.gz','rt') as s:
        for r in csv.DictReader(s):
            values[r['road']].append((float(r['a_speed']),float(r['a_accel']),float(r['b_speed'])))
    for k,z in values.items():
        v,a,b=np.array(z).T
        stats['motion'][k]=dict(samples=len(z),min_speed=float(v.min()),max_speed=float(v.max()),
             slow=int((v<.1).sum()),braking=int((a<-.5).sum()),speed_gap_over_bound=int((abs(v-b)>.6400001).sum()))
    delays=defaultdict(list);counters=defaultdict(Counter)
    with gzip.open(folder/'telemetry.csv.gz','rt') as s:
        for row in csv.DictReader(s):
            t=int(row['sample_ms'])
            for k in ('clear','busy'):
                group=row['road']+'_'+k
                c=counters[group]
                arrival=int(row[k+'_recv'])
                c['scheduled']+=1
                if arrival==-2:c['not_sent']+=1;continue
                c['sent']+=1
                if arrival==-1:c['lost']+=1;continue
                gap=arrival-t
                delays[group].append(gap)
                c['by40' if gap<=40 else 'by100_only' if gap<=100 else 'beyond100']+=1
    for k,c in counters.items():
        stats['network'][k]={**{tag:c[tag] for tag in ('scheduled','sent','not_sent','lost','by40','by100_only','beyond100')},
            'median_ms':float(np.median(delays[k])),'p95_ms':round(float(np.quantile(delays[k],.95)),2)}
    return stats
def write(path):
    data=load(path)
    (path/'results.json').write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n')
    for g,d in data['groups'].items():
        print(g,'40 / once / review / rx / source / ref / both / copy / wrong')
        print([(s['answers'],s['wrong']) for s in d['methods'].values()])
        print(d['methods']['review']['change'],d['comparison'])
    return data
if __name__=='__main__':write(Path(__file__).resolve().parent/'results')
