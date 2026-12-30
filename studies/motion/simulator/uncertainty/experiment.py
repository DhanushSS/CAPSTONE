"""Generate paired controls from fixed measurements and isolate the analyst inputs."""
from pathlib import Path
import gzip,csv,random,sys,io
from itertools import islice
from rules import Slot,NAMES,classify
HERE=Path(__file__).resolve().parent
CASES=('clean','wrong_1','wrong_5','age_100','missing_20','mixed','persistent','lost_blocks','age_300','false_silence')
def streams(seed):
    def vector(label,n):
        r=random.Random('vt-evidence-v1/'+str(seed)+'/'+label)
        return [r.random() for _ in range(n)]
    return (vector('id',1201),vector('lag',1201),vector('log',1201),
            vector('idblock',24),vector('dropblock',24),vector('falseblock',24))
def transform(clocks,rands,case):
    r_id,r_t,r_j,r_block,r_loss,r_false=rands
    shift=case in ('mixed','persistent','lost_blocks')
    inputs=[]
    for f in clocks:
        t=f[0];ix=(t-1)//50
        swapped=r_block[ix]<.01 if case=='persistent' else (
             r_id[t]<.05 if case=='wrong_5' else (case=='wrong_1' or shift) and r_id[t]<.01)
        age=3 if case=='age_300' else int(case=='age_100' or (shift and r_t[t]<.50))
        lost=r_loss[ix]<.2 if case=='lost_blocks' else (case=='missing_20' or shift) and r_j[t]<.20
        defect=case=='false_silence' and r_false[ix]<.10
        log='?' if lost else 'N' if defect or f[3]<0 else 'Y'
        # Slots hold A/B alternatives at age 0, 100 and 300 ms. Only a single value reaches the policy.
        ref=f[8+{0:0,1:2,3:4}[age]+int(swapped)]
        inputs.append((f[1],f[2],f[4],f[5],f[6],f[7],ref,log))
    return inputs
def visible(input_rows,deadline,profile):
    slots=[]
    for lrx,l,r,a,b,zrx,z,log in input_rows:
        arrival=a if profile=='clear' else b
        slots.append(Slot(l if 0<=lrx<=deadline else None,r if 0<=arrival<=deadline else None,
                          z if 0<=zrx<=deadline else None,log))
    return tuple(slots)
def baselines(folder,size=120):
    rows={}
    with gzip.open(folder/'initial.csv.gz','rt') as src:
        for r in csv.DictReader(src):
            k=(int(r['seed']),int(r['second']),r['profile'])
            assert k not in rows
            rows[k]=(r['truth'],r['review'],r['combined'])
    assert len(rows)==480*size
    return rows
def groups(folder,starts=(612000,614000),size=120):
    with gzip.open(folder/'slots.csv.gz','rt') as src:
        reader=csv.reader(src);next(reader)
        for road,start in zip(('signals','express'), starts):
            for seed in range(start,start+size):
                r=streams(seed)
                for sec in range(1,121):
                    block=[]
                    for tick in range(10*sec-5,10*sec+1):
                        name,num,*raw=next(reader)
                        assert name==road and int(num)==seed and int(raw[0])==tick
                        block.append(tuple(None if q=='' else int(q) for q in raw))
                    yield road,seed,sec,r,block
        assert next(reader,None) is None
def run(folder,source=None):
    source=source or folder
    use=baselines(source)
    with (folder/'predictions.csv.gz').open('xb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',compresslevel=5,mtime=0) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(('road','seed','second','condition','link','truth',*NAMES))
        for road,seed,second,r,clocks in groups(source):
            for case in CASES:
                evidence=transform(clocks,r,case)
                for profile in ('clear','busy'):
                    slots=visible(evidence,second*1000+100,profile)
                    truth,review,orig=use[seed,second,profile]
                    calls=classify(review,slots)
                    if case=='clean':assert calls[1]==orig
                    if review!='unknown':assert all(p==review for p in calls)
                    w.writerow((road,seed,second,case,profile,truth,*calls))
    print('Wrote 576,000 paired evaluation rows.')
if __name__=='__main__':run(HERE/'results')
