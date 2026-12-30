"""Collect positions as well as the original speeds. The base forest and network are unchanged."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import sys,gzip,hashlib,json,tempfile,math,argparse
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'sumo_study'))
import traffic, sumo_evaluate as old
ET=traffic.ET
PLAN='375e304ff25d1bfccadc3b060723a6ea31f2cf05a9e6a68e026b6eadd1a90ecb'
STRATA=(('signals','middle',620000),('express','middle',622000),
        ('signals','adjacent',624000),('express','adjacent',626000))
def digest(x):return hashlib.sha256(x).hexdigest()
def verify():
    if not __debug__:raise RuntimeError('Enable assertions')
    assert digest((ROOT/'PLAN.md').read_bytes())==PLAN
    old.verify()
    for lab,files in [('sumo_study',['traffic.py','sumo_evaluate.py','policies.py','packets.py']),
                      ('uncertainty',['rules.py','experiment.py'])]:
        folder=ROOT.parent/lab
        hashes={k:v for v,k in [line.split('  ',1) for line in (folder/'MANIFEST.sha256').read_text().splitlines()]}
        for f in files:assert hashes[f]==digest((folder/f).read_bytes())
def motion(network,road,pair,seed):
    with tempfile.TemporaryDirectory() as name:
        tmp=Path(name)
        if pair=='parallel':
            from lanes import vehicles
            rs=vehicles(seed)
        else:
            rs=traffic.routes(road,seed)
        if pair=='adjacent':
            rs.remove(rs.find("vehicle[@id='middle']"))
        traffic.emit(tmp/'vehicles.xml',rs)
        args=['-n',str(network),'-r','vehicles.xml','--seed',str(seed),'--end','165.1','--step-length','0.1',
              '--fcd-output','states.xml','--fcd-output.acceleration','true','--device.fcd.explicit','a,b',
              '--fcd-output.attributes','id,speed,acceleration,x','--precision','6','--no-step-log','true',
              '--xml-validation','never','--time-to-teleport','-1','--collision-output','collisions.xml']
        _,stderr=traffic.sim('sumo',tmp,args)
        if ET.parse(tmp/'collisions.xml').find('.//collision') is not None:raise ValueError(f'collision in {seed}')
        if stderr.strip():raise ValueError(stderr[:350])
        trace=[];positions=[]
        for rec in ET.parse(tmp/'states.xml').iterfind('timestep'):
            k=int(round(float(rec.get('time'))*10))-450
            if k<0:continue
            actors={car.get('id'):car for car in rec if car.get('id') in ('a','b')}
            assert len(actors)==2 and k==len(trace)
            v=[float(actors[who].attrib[f]) for who in ('a','b') for f in ('speed','acceleration')]
            assert all(math.isfinite(x) for x in v) and min(v[0],v[2])>=0
            trace.append((k,*v))
            positions.append([round(float(actors[who].attrib['x'])*1e6) for who in ('a','b')])
        assert len(trace)==1201
        return trace,positions
def one(job):
    path,road,pair,seed,dst=job
    trace,x=motion(path,road,pair,seed)
    events,records=old.one((road,seed,trace))
    assert len(records)==240
    # Keep the initial answers separate from the raw observables.
    base={p:[] for p in ['busy','clear']}
    for row in records:
        r=dict(zip(old.OUTPUT,row))
        assert len(base[r['profile']])==r['second']-1
        base[r['profile']].append((r['review'],r['truth']))
    cache=dict(road=road,pair=pair,seed=seed,base=base,positions=x,
        speeds=[[round(t[1]*1e6),round(t[3]*1e6)] for t in trace],
        events=[[e[i] for i in (4,5,7,8,10,11,16,19)] for e in events],
        motion_sha=digest(repr(trace).encode()))
    raw=json.dumps(cache,separators=(',',':')).encode()
    target=dst/f'{seed}.json.gz'
    with target.open('xb') as f:f.write(gzip.compress(raw,compresslevel=2,mtime=0))
    return seed
def generate(dst,jobs=6,n=250):
    verify();dst=Path(dst)
    dst.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        assert traffic.sim('sumo',root,['--version'])[0].splitlines()[0].endswith('1.26.0')
        nets={r:traffic.build(root/r,r) for r in ('signals','express')}
        doc=ET.parse(nets['signals'])
        assert len(doc.findall('tlLogic'))==13
        for light in doc.findall('tlLogic'):light.set('offset','0')
        doc.write(nets['signals'])
        todo=[(nets[road],road,pair,start+i,dst) for road,pair,start in STRATA for i in range(n)
              if not (dst/f'{start+i}.json.gz').exists()]
        errors=[]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            futures={pool.submit(one,item):item[3] for item in todo}
            for j,f in enumerate(as_completed(futures),1):
                try:f.result()
                except Exception as ex:
                    errors.append((futures[f],repr(ex)))
                    print(errors[-1],flush=True)
                    if len(errors)>5:
                        for future in futures:future.cancel()
                        break
                if j%50==0 or j==len(todo):print(j,'of',len(todo),flush=True)
        if errors:raise RuntimeError(errors)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path);p.add_argument('--jobs',type=int,default=6)
    p.add_argument('--sample',type=int,choices=range(1,251),metavar='N',default=250)
    a=p.parse_args()
    generate(a.cache.resolve(),a.jobs,a.sample)
