"""Export interpretable interval gaps for the repeat. No access to a vehicle or an audit store."""
import csv
import gzip
import json
import sys
from pathlib import Path
import numpy as np
from speed_study import (simulate_increments, perturb, INF, primary, schedule, observations,
    project, AMP, flags, references, inertial_bounds)


def review(ref,aux,seq,opened,distance,changes,have,*,error):
    """Retrospective research-only evidence. Inputs omit truth and simulator identifiers."""
    if error<0 or error>1000000 or not isinstance(error,int):
        raise ValueError('An explicit error bound in micrometres per second is required')
    pair=primary(seq,400)
    baseline=project(references(ref),aux,2*AMP)
    fit=inertial_bounds(baseline,distance,changes,have,error)
    found=flags(pair,fit,opened)
    prior=flags(pair,baseline,opened)
    for i,t in zip(*np.nonzero(opened)):
        good_pair=bool(pair.ok[i,t])
        good_model=bool(fit.ok[i,0])
        if not good_model:
            reason='inconsistent_or_missing_motion'
        elif not good_pair:
            reason='unusable_pair'
        elif found[i,t]:
            reason='disjoint'
        else:
            reason='overlap'
        gap=max(0,int(pair.low[i,t]-fit.high[i,t]),int(fit.low[i,t]-pair.high[i,t])) if good_pair and good_model else ''
        yield int(i),dict(second=int(t+1),status=reason,baseline_flag=int(prior[i,t]),
                 motion_flag=int(found[i,t]),pair_low=int(pair.low[i,t]) if good_pair else '',
                 pair_high=int(pair.high[i,t]) if good_pair else '',
                 motion_low=int(fit.low[i,t]) if good_model else '',motion_high=int(fit.high[i,t]) if good_model else '',
                 gap=gap,increment_error=error,increment_block=int(have[i,t]),distance_available=int(distance[i,t]!=INF))


def export(folder,out):
    with gzip.open(folder/'data/drives.jsonl.gz','rt') as f:
        rows=[json.loads(line) for line in f]
    delta,_,noise,present,_=simulate_increments(folder,rows)
    travel=np.asarray([[v if v is not None else INF for v in r[5]] for r in rows])
    seq,opened,_,_=schedule(rows,'long')
    seq=[[tuple(m[:3]) for m in line] for line in seq]
    ref,_,ideal=observations(rows,'joint')
    bias=np.array([perturb(r[0],'2') for r in rows])
    aux=np.where(ideal==INF,INF,ideal+bias)
    delta+=np.rint(noise*20000).astype(np.int64)
    evidence=review(ref,aux,seq,opened,travel,delta,present,error=20000)
    with out.open('w',newline='') as f:
        writer=None
        for i,record in evidence:
            row=dict(seed=rows[i][0],**record)
            if writer is None:
                writer=csv.DictWriter(f,fieldnames=row)
                writer.writeheader()
            writer.writerow(row)


if __name__=='__main__':
    export(Path(sys.argv[1]),Path(sys.argv[2]))
