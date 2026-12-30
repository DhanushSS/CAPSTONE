"""Post hoc mixture of the two recorded reference controls. No prevalence estimate."""
import csv,gzip,json
from pathlib import Path
from count_results import np,ci
HERE=Path(__file__).resolve().parent
def compute(folder):
    # Columns = good additions, bad additions, good errors, bad errors.
    methods=('reference','wrong_actor')
    profiles=('clear','busy')
    accum={p:np.zeros((2,120,4),dtype=np.int64) for p in profiles}
    with gzip.open(folder/'decisions.csv.gz','rt') as f:
        for r in csv.DictReader(f):
            if r['review']!='unknown':continue
            road=r['road']=='express'
            idx=int(r['seed'])-(604000 if road else 602000)
            for j,method in enumerate(methods):
                if r[method]=='unknown':continue
                z=accum[r['profile']][int(road),idx]
                z[j]+=1
                z[j+2]+=r[method]!=r['truth']
    random=np.random.default_rng(610129)
    w=np.stack([random.multinomial(120,np.full(120,1/120),size=2000) for _ in range(2)])
    def describe(x):
        # Ratio of expected counts under an independent per-checkpoint switch to vehicle B.
        total=np.vstack([x.sum(axis=(0,1)),(w@x).sum(axis=0)])
        good,bad,eg,eb=total.T
        assert np.all(eg==0) and np.all(eb==bad) and np.all(good>0) and np.all(bad>0)
        ceiling=good/(good+99*bad)
        out={'good':int(good[0]),'wrong':int(bad[0]),'crossover':float(ceiling[0]),
             'crossover_ci':list(map(float,np.quantile(ceiling[1:],[.025,.975]))),'grid':[]}
        for p in (0,.001,.0025,.005,.01,.02,.05,.10,1.):
            n=(1-p)*good+p*bad
            err=(1-p)*eg+p*eb
            out['grid'].append(dict(switch=p,risk=float(err[0]/n[0]),expected_added=float(n[0]),
                         expected_errors=float(err[0]),risk_ci=ci(err[1:],n[1:])))
        return out
    return {k:describe(x) for k,x in accum.items()}
if __name__=='__main__':
    print(json.dumps(compute(HERE/'results'),indent=2))
