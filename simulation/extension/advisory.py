"""Offline advisory inference and observer check. No training or action interface."""
from itertools import combinations
from math import isfinite
from pathlib import Path
import gzip, json, struct, sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from features import NAMES, observe
from verdicttrace.lab.drives import CAUSES
from verdicttrace.lab.origins import SD, HISTORY, summarize_observations
from verdicttrace.sim.fleet import SLOTS
from verdicttrace.sim.corroboration import origin_verdict

TAGS=("answered","missing","ambiguous","sparse","uncertain")
LABELS=list(CAUSES)
def decision(label,complete,n,reliability,guard=True):
    if not complete:
        return "missing"
    if guard and label in ("normal","shared"):
        return "ambiguous"
    if n<20:
        return "sparse"
    return "answered" if reliability>=.80 else "uncertain"

def read_model(path=None):
    file=Path(path) if path else HERE/"results"/"model.json.gz"
    with gzip.open(file,"rt",encoding="utf-8") as f:
        m=json.load(f)
    if (m["schema"]!="vt-advisory-1" or m["features"]!=NAMES or
        m["classes"]!=LABELS or len(m["trees"])!=200 or len(m["bins"])!=35):
        raise ValueError("unexpected model")
    return m

def predict(m,x):
    """Numerically mirror the fitted forest with no dependency on scikit-learn."""
    if len(x)!=len(NAMES) or not all(isfinite(v) for v in x):
        raise ValueError("invalid feature vector")
    # scikit-learn converts predictors to float32 and retains double thresholds.
    fmt="<"+str(len(x))+"f"
    z=struct.unpack(fmt,struct.pack(fmt,*x))
    sums=[0.]*len(LABELS)
    for tree in m["trees"]:
        row=tree[0]
        while row[0]!=-1:
            col,cut,left,right=row
            row=tree[left if z[col]<=cut else right]
        for j,v in enumerate(row[1:]):
            sums[j]+=v
    scores=[round(t/len(m["trees"]),8) for t in sums]
    first=min(range(len(LABELS)),key=lambda i:(-scores[i],LABELS[i]))
    name=LABELS[first]
    score=scores[first]
    n,p=m["bins"][5*first+min(4,int(5*score))]
    why=decision(name,bool(x[8] and x[9]),n,p)
    return dict(forced=name,score=score,reliability=p,samples=n,reason=why,
                answer=name if why=="answered" else "unknown")

def infer(m,local,radio,axis,tick):
    return predict(m,observe(local,radio,axis,tick))

def min_scatter(pairs):
    """Tightest triple's sum of squared deviations for two standardized readings."""
    if len(pairs)!=4 or any(len(q)!=2 or any(not isfinite(x) for x in q) for q in pairs):
        raise ValueError("need two finite readings from each of four observers")
    return min(sum(((a[j]-b[j])**2+(b[j]-c[j])**2+(c[j]-a[j])**2)/3.
                   for j in (0,1)) for a,b,c in combinations(pairs,3))

def inspect_votes(samples,axis,history_cut,event_cut,admitted=None):
    """Compare votes only if all four series arrive by the analysis deadline."""
    if axis not in SD or not (0<event_cut<10 and 0<history_cut<5):
        raise ValueError("invalid diagnostic parameters")
    if (set(samples)!=set(SLOTS) or
        any(len(v)!=HISTORY+2 or any(not isfinite(z) for z in v) for v in samples.values())):
        raise ValueError("four complete observer traces required")
    if admitted is not None and set(admitted)!=set(SLOTS):
        return dict(history="insufficient",event="insufficient",score=None,flag=False,checked=False)
    ids,claims=summarize_observations(samples,axis,history_cut)
    if admitted is not None and (not all(type(v) is bool for v in admitted.values()) or admitted!=claims):
        raise ValueError("vote inconsistent with recorded measurement")
    prev=origin_verdict(claims,ids)["status"]
    score=min_scatter([[u/SD[axis] for u in samples[m][-2:]] for m in SLOTS])
    flag=score<=event_cut
    return dict(history=prev,event="withheld" if flag else prev,score=round(score,9),
                flag=flag,checked=True)
