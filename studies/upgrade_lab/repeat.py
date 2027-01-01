"""Frozen repeat with a held-out 200 drives. See REPEAT_PLAN.md."""
import csv
import gzip
import json
import sys
from pathlib import Path
import numpy as np
from speed_study import (simulate_increments, perturb, INF, primary, schedule, observations,
    project, AMP, flags, references, inertial_bounds, forward_motion, budget_flags, summarize)


def run(folder,out):
    with gzip.open(folder/'data/drives.jsonl.gz','rt') as f:
        rows=[json.loads(line) for line in f]
    assert [r[0] for r in rows]==[start+i for start in (930000,932000) for i in range(100)]
    assert len({r[1] for r in rows})==200
    delta,_,noise,present,truth=simulate_increments(folder,rows)
    travel=np.asarray([[v if v is not None else INF for v in r[5]] for r in rows])
    seq,opened,shared,_=schedule(rows,'long')
    pair=primary(seq,400)
    ref,_,ideal=observations(rows,'joint')
    base=references(ref)
    scores,drives=[],[]
    for case in ('2','double','3'):
        bias=np.array([perturb(r[0],case) for r in rows])
        aux=np.where(ideal==INF,INF,ideal+bias)
        fit=project(base,aux,2*AMP)
        wide=flags(pair,fit,opened)
        measured=delta+np.rint(noise*20000).astype(np.int64)
        past=forward_motion(aux,travel,measured,present,20000)
        tests={'wide':(wide,fit.ok[:,0]), 'two_budget':budget_flags(base,aux,pair,opened),
               'forward_motion':(flags(pair,past,opened),past.ok[:,-1])}
        for name,err,assumed in [('motion_wide',20000,20000),('larger_bound',100000,100000),
                                  ('underestimated_noise',100000,20000)]:
            obs=delta+np.rint(noise*err).astype(np.int64)
            motion=inertial_bounds(fit,travel,obs,present,assumed)
            if err==assumed:
                assert motion.ok.all() and ((motion.low<=truth)&(truth<=motion.high)).all()
            tests[name]=(flags(pair,motion,opened),motion.ok[:,0])
        summarize('repeat',case,rows,wide,tests,opened,shared,scores,drives)
    for name,records in [('repeat',scores),('repeat_drives',drives)]:
        with (out/(name+'.csv')).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=records[0])
            writer.writeheader()
            writer.writerows(records)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
