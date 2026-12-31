"""Optional hybrid test using pinned, local VeReMi NextGen speed series.

Only aggregate counts leave this script. No original sender identifier, message
or source trajectory is stored. See SOURCES.md for archive attribution.
"""
from pathlib import Path
from collections import defaultdict
from zipfile import ZipFile
from bisect import bisect_left
import io,json,random,hashlib,argparse,math
import numpy as np
import drift
from series import jumps,aux_shift
from run import methods,save

PINS={'highway':'248e81a6ba14bbcbb7c6a7c39f4db8ddb619a627823d66b4d23e699bbce8f00e',
      'urban':'57771389d5e0c555be03c51e89a890c4bd3f01b5e2d68c00c3647565690a5993'}
SEC=10**9


def extract(points):
    ts=sorted(points)
    for i,start in enumerate(ts):
        last=bisect_left(ts,start+20*SEC,lo=i)
        if last==len(ts):return None
        if any(ts[j]-ts[j-1]>SEC for j in range(i+1,last+1)):continue
        y=[round(points[start]*1e6)]
        if y[0]<0:continue
        for t in range(1,201):
            now=start+t*100000000
            j=bisect_left(ts,now,lo=i+1)
            x,z=ts[j-1],ts[j]
            val=round(1e6*(points[x]+(points[z]-points[x])*(now-x)/(z-x)))
            if val<0 or abs(val-y[-1])>450001:break
            y.append(val)
        if len(y)==201:return y
    return None


def clips(folder,scene):
    path=folder/f'InTAS_{scene}_2_feignedBraking.zip'
    with path.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==PINS[scene]
    seen=defaultdict(dict);bad=set();received=0
    with ZipFile(path) as outer:
        parts=[n for n in outer.namelist() if '/Test/' in n and n.endswith('.zip')]
        assert len(parts)==1
        with ZipFile(io.BytesIO(outer.read(parts[0]))) as archive:
            for name in sorted(archive.namelist()):
                if not name.endswith('.json'):continue
                for r in json.loads(archive.read(name)):
                    received+=1
                    user=r['sender_id'];t=r['sendTime'];v=r['sender']['spd']
                    assert isinstance(t,int) and math.isfinite(v)
                    if r['attacker'] or seen[user].get(t,v)!=v:bad.add(user)
                    seen[user].setdefault(t,v)
    clips=[]
    for user in sorted(seen):
        if user in bad:continue
        y=extract(seen[user])
        if y is not None:clips.append(y)
    order=random.Random('vt-transfer-motion-2/'+scene)
    order.shuffle(clips)
    meta=dict(scene=scene,received=received,unique_sender_times=sum(map(len,seen.values())),
              senders=len(seen),excluded=len(bad),qualified_clips=len(clips),pairs=len(clips)//2)
    return list(zip(clips[::2],clips[1::2])),meta


def inject(pair,scene,idx):
    # Pairing is synthetic. Ignore original attack labels after source filtering.
    target,other=pair
    key=f'transfer/{scene}/{idx}'
    rng=random.Random('telemetry/'+key)
    shift=aux_shift(key,20,'joint')
    p=[];a=[];q=[];labels=[]
    for j,z in enumerate(jumps(key,4)):
        block=[]
        for slot in range(1,51):
            if rng.random()<.1:continue
            k=slot-rng.randrange(2)
            v=target[j*50+k]+rng.randint(-200000,200000)+z[slot-1]
            block.append((slot,k,v))
        p.append(block)
    for sec in range(1,21):
        a.append(None if rng.random()<.1 else target[10*sec]+rng.randint(-200000,200000))
        is_fault=6<=sec<=15
        x=(other if is_fault else target)[10*sec]
        q.append((x+rng.randint(-120000,120000),x+rng.randint(-120000,120000),0))
        labels.append(is_fault)
    return p,a,shift,q,labels,target[10::10]


def run(folder,dest):
    scenarios=[];res=[]
    for scene in PINS:
        pairs,meta=clips(folder,scene)
        scenarios.append(meta)
        print(meta,flush=True)
        if not pairs:continue
        refs,a,shift,seq,y,truth=zip(*(inject(p,scene,k) for k,p in enumerate(pairs)))
        values=drift.auxiliary(a)
        obs=np.where(values==drift.INF,drift.INF,values+np.array(shift))
        pair=drift.primary(seq,400)
        labels=np.array(y)
        truth=np.array(truth)
        _,est=methods(refs,obs,values)
        for m,tgt in est.items():
            h=drift.flags(pair,tgt,np.ones_like(labels))
            if m!='raw':
                assert np.all(tgt.ok & (tgt.low<=truth)&(truth<=tgt.high))
                assert not (h&~labels).any()
            tp=int((labels&h).sum())
            res.append(dict(scene=scene,method=m,pairs=len(pairs),faults=int(labels.sum()),
                 hits=tp,recovery_pct=round(100*tp/int(labels.sum()),5),
                 other=int((~labels).sum()),false=int((h&~labels).sum()),
                 infeasible=int((~np.broadcast_to(tgt.ok,labels.shape)).sum())))
    save(dest/'motion_counts.csv',scenarios)
    save(dest/'transfer.csv',res)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('dest',type=Path)
    a=p.parse_args()
    run(a.folder,a.dest)
