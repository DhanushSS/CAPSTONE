"""Test changes in observer independence using matched, controlled sensor traces."""
from math import sqrt
import csv, gzip, io, json
from pathlib import Path
from random import Random
import numpy as np
from advisory import inspect_votes, min_scatter, SLOTS, SD, HERE
from verdicttrace.sim.motion import AXES,MIN_RATE,SIGN
from verdicttrace.lab.origins import calibration

N=4000
LEVELS=(0.,.5,.9,.99,1.)
MODES=[(f"{'bias' if offset else 'clean'}_{int(100*rho)}",rho,offset)
       for offset in (False,True) for rho in LEVELS]+[("three_copy",1.,True),("quiet",0.,False)]

def event_threshold():
    r=Random("vt-event-cal-2026-12")
    values=[min_scatter([[r.gauss(0,1),r.gauss(0,1)] for _ in SLOTS]) for _ in range(10000)]
    return sorted(values)[99]

def clips(i):
    axis=AXES[i%2]
    active=i%4<2
    a=Random(f"vt-fresh-event-{i}")
    u=a.uniform(1.2,2.2) if active else a.uniform(-.15,.15)
    s=SIGN[axis]*MIN_RATE[axis]
    truth=[15+s*u*j/10 for j in [*range(-14,-2),-2,0]]
    common=[a.gauss(0,SD[axis]) for _ in truth]
    own={m:[a.gauss(0,SD[axis]) for _ in truth] for m in SLOTS}
    for mode,rho,offset in MODES:
        readings={}
        for m in SLOTS:
            data=[]
            for j,val in enumerate(truth):
                noise=own[m][j]
                affected=(mode!="three_copy" or m!="D")
                if j>=12 and affected:
                    noise=sqrt(rho)*common[j]+sqrt(1.-rho)*noise
                    if j==13 and offset:
                        noise+=s*.4
                if mode=="quiet":
                    noise*=.5
                data.append(round(val+noise,6))
            readings[m]=data
        yield axis,active,mode,readings

def summary(rows,seed):
    result=dict(n=len(rows),flagged=sum(z["flag"] for z in rows))
    for method in ("history","event"):
        correct=wrong=missed=false=skip_active=skip_calm=0
        for x in rows:
            a=x[method]
            active=x["truth"]=="support"
            if a==x["truth"]:
                correct+=1
            elif a in ("support","oppose"):
                wrong+=1
                missed+=active
                false+=not active
            else:
                skip_active+=active
                skip_calm+=not active
        answers=correct+wrong
        assert wrong==missed+false and answers+skip_active+skip_calm==len(rows)
        result[method]=dict(answers=answers,wrong=wrong,missed=missed,false_support=false,
            active_unanswered=skip_active,calm_unanswered=skip_calm,abstained=len(rows)-answers,
            coverage=answers/len(rows),risk=round(wrong/answers,8) if answers else None)
    # Only previously offered decisions can be removed. Resample the three matched
    # transitions at clip level. Marginals equal a uniform nonparametric bootstrap.
    lost=result["history"]["answers"]-result["event"]["answers"]
    avoided=result["history"]["wrong"]-result["event"]["wrong"]
    freq=np.array([avoided,lost-avoided,len(rows)-lost])
    w=np.random.default_rng(seed).multinomial(len(rows),freq/len(rows),size=2000)
    result.update(answers_withheld=lost,wrong_withheld=avoided,
        coverage_delta_ci=np.quantile(-(w[:,0]+w[:,1])/len(rows),[.025,.975]).tolist(),
        errors_per_clip_delta_ci=np.quantile(-w[:,0]/len(rows),[.025,.975]).tolist())
    return result

def evaluate_observers(folder):
    cut=event_threshold()
    pre=calibration()
    cells={tag:[] for tag,_,_ in MODES}
    for i in range(N):
        for axis,active,mode,measurements in clips(i):
            z=inspect_votes(measurements,axis,pre,cut)
            assert z["checked"] and z["event"] in (z["history"],"withheld")
            cells[mode].append(dict(clip=i,axis=axis,condition=mode,truth="support" if active else "oppose",
                               history=z["history"],event=z["event"],flag=int(z["flag"]),score=z["score"]))
    stats={mode:summary(rows,31921+j) for j,(mode,rows) in enumerate(cells.items())}
    main=stats["bias_100"]["wrong_withheld"]>0 and stats["clean_0"]["answers_withheld"]/N<=.02
    result=dict(n=N,history_cut=pre,event_cut=cut,order=list(cells),conditions=stats,criterion=main)
    buf=io.StringIO(newline="")
    writer=csv.DictWriter(buf,fieldnames=list(cells["clean_0"][0]),lineterminator="\n")
    writer.writeheader()
    for k,rows in cells.items():
        writer.writerows(rows)
        z=stats[k]
        print(k,z["history"]["answers"],z["history"]["wrong"],z["event"]["answers"],z["event"]["wrong"],flush=True)
    (folder/"observer.csv.gz").write_bytes(gzip.compress(buf.getvalue().encode(),compresslevel=6,mtime=0))
    (folder/"observers.json").write_text(json.dumps(result,sort_keys=True,allow_nan=False,indent=2)+"\n")
    return result

if __name__=="__main__":
    folder=HERE/"results"
    folder.mkdir(exist_ok=True)
    evaluate_observers(folder)
