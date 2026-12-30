"""Fresh evaluation of lateral exclusion. Ground truth is joined after the rules."""
from pathlib import Path
import csv,gzip,json,hashlib,io,sys
from concurrent.futures import ProcessPoolExecutor
from score_position import rand,streams,LINKS,options
from parallel import check_axes
from position import decide
from exclude import classify,SPACE
from check_fresh import CASES,NAMES,summarize,HEAD
def test_drive(job):
    folder,seed=job
    raw=gzip.decompress((folder/f'{seed}.json.gz').read_bytes())
    cache=json.loads(raw)
    assert (cache['seed'],cache['pair'])==(seed,'parallel')
    pos=cache['positions']
    near=[abs(pos[k][0]-pos[k][1])<=6000000 for k in range(1,1201,50)]
    every=streams(seed)
    switch=[v<.01 for v in every[3]]
    patterns={k:([False]*24 if k=='reference_ok' else switch if k=='blocks' else near) for k in CASES}
    builders={k:options(cache,s) for k,s in patterns.items()}
    gen1=rand(seed,'lat-track');gen2=rand(seed,'lat-packet')
    n1=[gen1.randint(-1500000,1500000) for i in range(1201)]
    n2=[gen2.randint(-1500000,1500000) for i in range(1201)]
    examples={};rows=[]
    for second in range(1,121):
        t=10*second;block=(second-1)//5
        for link in LINKS:
            review,truth=cache['base'][link][second-1]
            for condition in CASES:
                wrong=patterns[condition][block]
                bad_track=condition=='near_coupled'
                bad_packet=condition=='split'
                height=2800000 if condition=='overstated' else SPACE
                kind='coupled' if bad_track else 'split' if bad_packet else 'persistent'
                x=tuple(builders[condition](kind,k,t,link) for k in range(t-7,t+1))
                lateral=[(n1[k]+height*int(wrong and bad_track) if p.track_x is not None else None,
                          n2[k]+height*int(wrong and not bad_packet) if p.packet_x is not None else None)
                         for k,p in zip(range(t-7,t+1),x)]
                earlier=decide(review,x)
                both,one,three=classify(earlier[1],x,lateral,SPACE)
                assert check_axes(earlier[1],x,lateral)==both
                r=(seed,second,link,condition,int(near[block]),truth,review,earlier[1],earlier[2],earlier[-1],both,one,three)
                rows.append(r)
                if link=='busy' and review=='unknown':
                    what=None
                    if both=='shared' and one=='unknown':what='withheld_correct' if truth=='shared' else 'avoided'
                    if one=='shared' and truth!='shared':what='failure'
                    if one=='shared' and three=='unknown' and truth=='shared':what='retained'
                    if what:examples.setdefault(condition+'/'+what,dict(row=dict(zip(HEAD,r)),observed=[p._asdict() for p in x],lateral=lateral))
    info=(seed,sum(near),min(abs(a-b) for a,b in pos[1:]),cache['motion_sha'],hashlib.sha256(raw).hexdigest())
    return rows,info,examples
def run(src,out,jobs=6):
    out.mkdir(parents=True,exist_ok=True)
    examples={}
    with (out/'decisions.csv.gz').open('xb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=3) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as f,(out/'drives.csv').open('x',newline='') as idx:
        w=csv.writer(f,lineterminator='\n');w.writerow(HEAD)
        manifest=csv.writer(idx,lineterminator='\n');manifest.writerow(['seed','target_blocks','min_gap_um','motion_hash','input_hash'])
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for rows,info,examples1 in pool.map(test_drive,[(src,s) for s in range(630000,630300)]):
                w.writerows(rows);manifest.writerow(info)
                for key,v in examples1.items():examples.setdefault(key,v)
    (out/'examples.json').write_text(json.dumps(examples,sort_keys=True,indent=2)+'\n')
    summary=summarize(out)
    (out/'summary.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
    print(summary['affected'],summary['blocks'])
    for k in CASES:
        print(k,[(m,v['answers'],v['shared'],v['wrong']) for m,v in summary['tables'][k+'/busy/all'].items()])
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
