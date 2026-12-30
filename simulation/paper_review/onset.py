"""New, matched, synthetic evidence timing controls. No change to the original policy."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from verdicttrace.lab import origins as o
from verdicttrace.sim import scenes, motion, corroboration, fleet
from collections import Counter

N=2000
def experiment():
    stats={}
    cut=o.calibration()
    assert cut==.645746
    for i in range(N):
        axis=motion.AXES[i%2]
        active=i%4<2
        rate=scenes.rng("onset-clips-v1",i).uniform(*((1.2,2.2) if active else (-.15,.15)))*motion.MIN_RATE[axis]
        sign=motion.SIGN[axis]
        ref=[15+sign*rate*t/10 for t in [*range(-14,-2),-2,0]]
        r=scenes.rng("onset-readings-v1",i)
        noise=lambda: [r.gauss(0,o.SD[axis]) for _ in ref]
        common=noise()
        own={a:noise() for a in fleet.SLOTS}
        target="support" if active else "oppose"
        for label,bias in [("independent",False),("common_clean",False),("common_bias",True)]:
            old=None
            for prior in ([0] if label=="independent" else [0,3,6,9,12]):
                data={}
                for m in fleet.SLOTS:
                    vals=[s+(common[j] if (label!="independent" and j>=12-prior) else own[m][j]) for j,s in enumerate(ref)]
                    if bias:
                        vals[-1]+=sign*.4*motion.MIN_RATE[axis]
                    data[m]=[round(x,6) for x in vals]
                groups,claims=o.summarize_observations(data,axis,cut)
                if old is not None: assert old==claims
                old=claims
                verdict=lambda ids:corroboration.origin_verdict(claims,ids)["status"]
                result=verdict(groups)
                raw=verdict({k:k for k in fleet.SLOTS})
                c=stats.setdefault(label,{}).setdefault(str(prior),Counter())
                c["n"]+=1
                c["flagged"]+=len(set(groups.values()))<4
                c["wrong_identity"]+=raw in ("support","oppose") and raw!=target
                c["answered"]+=result in ("support","oppose")
                c["wrong"]+=result in ("support","oppose") and result!=target
                c["abstained"]+=result not in ("support","oppose")
                c["missed_active"]+=active and result=="oppose"
                c["false_support"]+=not active and result=="support"
                c["abstain_active"]+=active and result not in ("support","oppose")
                c["abstain_calm"]+=not active and result not in ("support","oppose")
    for condition in stats.values():
        for r in condition.values():
            assert r["answered"]+r["abstained"]==N
            assert r["wrong"]==r["false_support"]+r["missed_active"]
            r["risk"]=round(r["wrong"]/r["answered"],7) if r["answered"] else None
            r["coverage"]=r["answered"]/N
    return stats

if __name__=="__main__":
    result=experiment()
    Path(__file__).with_name("onset.json").write_text(json.dumps(result,indent=2)+'\n')
    for k,v in result.items():
        print(k,[(i,r["flagged"],r["answered"],r["wrong"],r["risk"]) for i,r in v.items()])
