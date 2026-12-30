"""Post-review single-vote comparison. Reuse the exact fresh test inputs and score after decisions."""
import gzip,csv,io,sys,json,hashlib
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
LINKS=('busy','clear')
from check_fresh import CASES,HEAD
from position import decide
from exclude import classify,excludes,vote,target_interval,SPACE
ROOT=Path(__file__).resolve().parent
ALL=CASES+('isolated_glitch','block_glitch')
KEYS=('single','one_of_three','all_three')
def alternative(journal,x,lat):
    if journal!='unknown':return journal
    bounds=target_interval([a for a,b in lat])
    return 'shared' if any(excludes(bounds,lat[i][1],SPACE) and vote(x,lat,i) for i in range(3,8)) else 'unknown'
def run_drive(job):
    from score_position import streams,rand,options
    folder,seed,fingerprint=job
    raw=gzip.decompress((folder/f'{seed}.json.gz').read_bytes())
    assert hashlib.sha256(raw).hexdigest()==fingerprint
    data=json.loads(raw);assert data['seed']==seed
    close=[abs(a-b)<=6000000 for a,b in data['positions'][1::50]]
    blocks=[v<.01 for v in streams(seed)[3]]
    patterns={k:([False]*24 if k in ('reference_ok','isolated_glitch','block_glitch') else blocks if k=='blocks' else close) for k in ALL}
    builders={k:options(data,x) for k,x in patterns.items()}
    gr=rand(seed,'lat-track');gz=rand(seed,'lat-packet')
    track=[gr.randint(-1500000,1500000) for _ in range(1201)]
    packet=[gz.randint(-1500000,1500000) for _ in range(1201)]
    def faults(tag,length):
        r=rand(seed,tag)
        return [r.choice((-1000000,1000000)) if r.random()<.01 else 0 for _ in range(length)]
    outage=faults('review-block-glitch',24)
    transient=faults('review-slot-glitch',1201)
    rows=[]
    for sec in range(1,121):
        t=sec*10;block=(sec-1)//5
        for link in LINKS:
            b,y=data['base'][link][sec-1]
            for key in ALL:
                wrong=patterns[key][block];common=key=='near_coupled';split=key=='split'
                kind='coupled' if common else 'split' if split else 'persistent'
                height=2800000 if key=='overstated' else SPACE
                x=[];lat=[]
                for k in range(t-7,t+1):
                    p=builders[key](kind,k,t,link)
                    if p.reference is not None:
                        if key=='isolated_glitch':p=p._replace(reference=p.reference+transient[k])
                        if key=='block_glitch':p=p._replace(reference=p.reference+outage[block])
                    x.append(p)
                    lat.append((track[k]+height*int(wrong and common) if p.track_x is not None else None,
                                packet[k]+height*int(wrong and not split) if p.packet_x is not None else None))
                journal=decide(b,x)[1]
                single=alternative(journal,x,lat)
                _,one,three=classify(journal,x,lat,SPACE)
                if three!='unknown':assert three==one
                if one!='unknown':assert one==single
                rows.append((seed,sec,link,key,y,b,journal,single,one,three))
    return rows
def counts(source,rows):
    tables={k+'/'+l:{m:Counter() for m in KEYS} for l in LINKS for k in ALL}
    with gzip.open(source/'decisions.csv.gz','rt') as f,gzip.open(rows,'rt') as g:
        orig=csv.reader(f);assert next(orig)==list(HEAD)
        sample=csv.reader(g);next(sample)
        for seed in range(630000,630300):
            for sec in range(1,121):
                for link in LINKS:
                    for k in ALL:
                        row=next(sample)
                        assert row[:4]==[str(seed),str(sec),link,k]
                        y,b,j,s,o,u=row[4:]
                        if k in CASES:
                            old=next(orig)
                            assert old[:4]==row[:4] and old[5:8]==[y,b,j] and old[-2:]==[o,u]
                        if b!='unknown':assert b==s==o==u
                        if u!='unknown':assert s==o==u
                        if o!='unknown':assert s==o
                        tab=tables[k+'/'+link]
                        for key,v in zip(KEYS,(s,o,u)):
                            a=tab[key];a['n']+=1
                            a['answered']+=int(v!='unknown');a['correct']+=int(v==y)
                            a['wrong_added']+=int(b=='unknown' and v!='unknown' and v!=y)
                            a['speed_claims']+=int(v=='shared' and b=='unknown')
                            a['all_errors']+=int(v!='unknown' and v!=y)
        assert next(orig,None) is None and next(sample,None) is None
    return tables
def run(folder,dest):
    source=ROOT/'fresh_results'
    dest.mkdir(parents=True,exist_ok=False)
    jobs=[(folder,int(r['seed']),r['input_hash']) for r in csv.DictReader((source/'drives.csv').open())]
    path=dest/'decisions.csv.gz'
    with path.open('xb') as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=4) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(('seed','second','link','condition','truth','review','journal',*KEYS))
        with ProcessPoolExecutor(max_workers=6) as pool:
            for rows in pool.map(run_drive,jobs):writer.writerows(rows)
    result=counts(source,path)
    (dest/'summary.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    for key in ALL:
        print(key,[(k,v['answered'],v['wrong_added'],v['correct']) for k,v in result[key+'/busy'].items()])
if __name__=='__main__':
    if len(sys.argv)==1:
        source=ROOT/'fresh_results'
        dest=ROOT/'review_results'
        assert counts(source,dest/'decisions.csv.gz')==json.loads((dest/'summary.json').read_text())
        print('576,000 rows checked. Every original decision reproduced.')
    else:run(Path(sys.argv[1]),Path(sys.argv[2]))
