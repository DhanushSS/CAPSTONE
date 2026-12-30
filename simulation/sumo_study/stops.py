"""Exploratory paired follow-up. The original 120 signal seeds are reused exactly."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile,hashlib,json,gzip,csv
import traffic,sumo_evaluate,count_results
from count_results import np,ci,rate
PIN='d3b50e65408357774d2728d80456320de81c26aef6232a685d6ff636c53032ee'
def generate(folder,jobs):
    assert hashlib.sha256((sumo_evaluate.HERE/'STOP_PLAN.md').read_bytes()).hexdigest()==PIN
    with tempfile.TemporaryDirectory() as tmp:
        net=traffic.build(Path(tmp),'signals')
        tree=traffic.ET.parse(net)
        assert len(tree.findall('tlLogic'))==13
        for light in tree.findall('tlLogic'):light.set('offset','0')
        tree.write(net)
        seeds=[traffic.FIRST['signals']+i for i in range(traffic.N)]
        def do(seed):return traffic.drive(net,'signals',seed)
        def rows():
            with ThreadPoolExecutor(max_workers=jobs) as p:
                for s,rr in zip(seeds,p.map(do,seeds)):
                    for r in rr:yield ('signals',s,*r)
        traffic.save(folder/'motion.csv.gz',traffic.COLUMNS,rows())
        print('Full-stop traffic traces regenerated',flush=True)
def compare(folder,prior):
    z=count_results.load(folder,roads=('signals',))
    z['follow_up']=PIN
    z['paired']={}
    # Every timing field is paired, regardless of the changed values inside packets.
    with gzip.open(folder/'telemetry.csv.gz','rt') as a,gzip.open(prior/'telemetry.csv.gz','rt') as b:
        r1,r2=csv.reader(a),csv.reader(b)
        skip=(5,6,8,9,11,12,13)
        for row in r1:
            other=next(r2)
            assert all(row[q]==other[q] for q in range(len(row)) if q not in skip)
    with gzip.open(folder/'decisions.csv.gz','rt') as a,gzip.open(prior/'decisions.csv.gz','rt') as b:
        base=list(csv.DictReader(b))[:28800]
        stop=list(csv.DictReader(a))
        assert len(base)==len(stop)==28800
        assert all(p[k]==q[k] for p,q in zip(base,stop) for k in ('seed','road','profile','second','truth'))
    w=np.random.default_rng(602312).multinomial(120,np.full(120,1/120),size=2000)
    for mode in ('clear','busy'):
        stats={}
        for m in sumo_evaluate.METHODS:
            diff=np.array([int(q[m]!='unknown')-int(p[m]!='unknown') for p,q in zip(base,stop) if p['profile']==mode])
            totals=w@diff.reshape(120,120).sum(1)
            stats[m]={'coverage_change':rate(diff.sum(),14400),'ci':ci(totals,np.full(2000,14400))}
        z['paired'][mode]=stats
    (folder/'results.json').write_text(json.dumps(z,indent=2,sort_keys=True,allow_nan=False)+'\n')
def run(dest,jobs):
    sub=dest/'stops'
    sub.mkdir()
    generate(sub,jobs)
    sumo_evaluate.run(sub,jobs,signals_only=True)
    compare(sub,dest)
if __name__=='__main__':run(sumo_evaluate.HERE/'results',4)
