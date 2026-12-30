"""Check the limits of x-only binding on close passes, with an added lateral cue."""
import csv,io,sys,json,gzip,hashlib
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from pathlib import Path
from score_position import rand,options,streams,LINKS
from position import Observation,decide,sign,agree,POSITION_BOUND
CASES=('reference_ok','blocks','near_target','near_coupled')
NAMES=('review','journal','prior','aligned','two_axes')
HEAD=('seed','second','link','condition','target_window','truth',*NAMES)
def check_axes(base,x,lateral):
    if base!='unknown':return base
    votes=[]
    for i in range(3,8):
        passed=False;sgn=[]
        for j in range(i,i-4,-1):
            if x[i].packet_x is not None and x[j].track_x is not None:
                if abs(x[i].packet_x-x[j].track_x)>POSITION_BOUND or abs(lateral[i][1]-lateral[j][0])>POSITION_BOUND:continue
                passed=True
            sgn.append(sign(x[j].local,x[j].radio,x[i].reference))
        if passed:votes.append(agree(sgn))
    return 'shared' if votes.count(1)>=3 or votes.count(-1)>=3 else 'unknown'
def run_one(item):
    path,seed=item
    raw=gzip.decompress((path/f'{seed}.json.gz').read_bytes())
    cache=json.loads(raw)
    assert (cache['seed'],cache['pair'])==(seed,'parallel')
    pos=cache['positions']
    close=[abs(pos[t][0]-pos[t][1])<=6000000 for t in range(1,1201,50)]
    each=any(close)
    rt=streams(seed)
    swaps={'reference_ok':[False]*24,'blocks':[r<.01 for r in rt[3]],'near_target':close,'near_coupled':close}
    g1=rand(seed,'lat-track');g2=rand(seed,'lat-packet')
    noise1=[g1.randint(-1500000,1500000) for i in range(1201)]
    noise2=[g2.randint(-1500000,1500000) for i in range(1201)]
    build={k:options(cache,v) for k,v in swaps.items()}
    rows=[];examples={}
    for s in range(1,121):
        slot=(s-1)//5
        t=10*s
        for link in LINKS:
            b,y=cache['base'][link][s-1]
            for case in CASES:
                flip=swaps[case][slot];coupled=case=='near_coupled'
                xx=tuple(build[case]('coupled' if coupled else 'persistent',k,t,link) for k in range(t-7,t+1))
                lat=[(noise1[k]+(3600000 if coupled and flip else 0) if v.track_x is not None else None,
                      noise2[k]+(3600000 if flip else 0) if v.packet_x is not None else None)
                      for k,v in zip(range(t-7,t+1),xx)]
                v=decide(b,xx)
                both=check_axes(v[1],xx,lat)
                row=(seed,s,link,case,int(close[slot]),y,v[0],v[1],v[2],v[-1],both)
                rows.append(row)
                if link=='busy' and case=='near_target' and b=='unknown' and y!='shared' and v[-1]=='shared':
                    tag='still_wrong' if both=='shared' else 'avoided'
                    examples.setdefault(tag,dict(row=dict(zip(HEAD,row)),observed=[u._asdict() for u in xx],lateral=lat))
    info=(seed,sum(close),min(abs(j-k) for j,k in pos[1:]),cache['motion_sha'],hashlib.sha256(raw).hexdigest())
    return rows,info,examples
def run(src,dst,jobs=6):
    dst.mkdir(parents=True,exist_ok=True)
    keep={}
    with (dst/'decisions.csv.gz').open('xb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=3,mtime=0) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as f,(dst/'drives.csv').open('x',newline='') as idx:
        w=csv.writer(f,lineterminator='\n');w.writerow(HEAD)
        manifest=csv.writer(idx,lineterminator='\n');manifest.writerow(['seed','target_blocks','min_gap_um','motion_hash','input_hash'])
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for rows,info,examples in pool.map(run_one,[(src,k) for k in range(628000,628200)]):
                w.writerows(rows);manifest.writerow(info)
                for k,v in examples.items():keep.setdefault(k,v)
    (dst/'examples.json').write_text(json.dumps(keep,indent=2,sort_keys=True)+'\n')
    from check_parallel import summarize
    doc=summarize(dst)
    (dst/'summary.json').write_text(json.dumps(doc,indent=2,sort_keys=True)+'\n')
    print(doc['affected'],doc['blocks'])
    for case in CASES:print(case,[(k,v['answers'],v['wrong']) for k,v in doc['tables'][case+'/busy/all'].items()])
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
