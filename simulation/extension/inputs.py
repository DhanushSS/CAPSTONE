"""Build fixed, disjoint training, calibration and test sets from three motion processes."""
from pathlib import Path
import hashlib, sys, time
from unittest.mock import patch
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verdicttrace.lab import drives
from verdicttrace.sim import scenes
from features import observe, NAMES
import road
HERE=Path(__file__).resolve().parent
PLAN="94c3cac56b56a35466fe17dbf8ceac7baaa006e4b41f8147d9b0721091bfd834"
PARTS={"old_train":80,"old_cal":40,"fit":120,"cal":80,"smooth":120,"changed":120,"route":120}
TEST=("smooth","changed","route")

def generate(part,i):
    if part not in PARTS or not 0<=i<PARTS[part]:
        raise ValueError("unknown drive")
    if part=="route":
        return road.make(i)
    if part in ("old_train","old_cal"):
        return drives.generate("train" if part=="old_train" else "calibration",i)
    shifted=part=="changed" or (part in ("fit","cal") and i>=PARTS[part]//2)
    group="transfer" if shifted else "holdout"
    with patch.object(drives,"key",lambda *a: scenes.key("vt-trial2",part,*a)),patch.dict(drives.SESSIONS,{group:120}):
        return drives.generate(group,i)

def build(part):
    xx,yy,ids,axes=[],[],[],[]
    for i in range(PARTS[part]):
        d=generate(part,i)
        ids.append(d.session)
        axes.append(d.axis)
        # The feature function has no access to the session, labels, split or hidden states.
        for sec in range(1,121):
            xx.append(observe(d.local,d.radio,d.axis,10*sec))
        yy.extend(drives.CAUSES.index(k) for k in d.truth)
    assert len(set(ids))==PARTS[part] and len(yy)==len(xx)==120*len(ids)
    assert len(xx[0])==len(NAMES)
    return dict(x=np.asarray(xx),y=np.asarray(yy),ids=np.array(ids),axes=np.array(axes))

def collect(folder):
    if hashlib.sha256((HERE/'PLAN.md').read_bytes()).hexdigest()!=PLAN:
        raise ValueError("protocol changed")
    folder.mkdir(exist_ok=True,parents=True)
    used=set()
    for k in PARTS:
        now=time.perf_counter()
        a=build(k)
        assert not set(a['ids'])&used
        used.update(a['ids'])
        np.savez(folder/(k+".npz"),**a)
        print(k,len(a["ids"]),"sessions in",round(time.perf_counter()-now,2),"s",flush=True)
    assert len(used)==sum(PARTS.values())

if __name__=="__main__":
    collect(Path(sys.argv[1]))
