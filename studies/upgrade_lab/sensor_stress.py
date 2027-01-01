"""Follow-up sensitivity grid. Identical drives for all assumptions. No tuning on test labels."""
import csv
import gzip
import json
import sys
from pathlib import Path
import numpy as np
from speed_study import (simulate_increments, perturb, INF, primary, schedule,
                         observations, project, AMP, flags, references, inertial_bounds)


def run(folder,dest):
    with gzip.open(folder/'data/drives.jsonl.gz','rt') as f:
        drives=[json.loads(line) for line in f]
    results=[]
    for group,rows in [('main',drives[:400]),('close',drives[400:])]:
        changes,alt,noise,present,truth=simulate_increments(folder,rows)
        dist=np.asarray([[v if v is not None else INF for v in r[5]] for r in rows])
        seq,opened,shared,_=schedule(rows,'long')
        pair=primary(seq,400)
        ref,_,ideal=observations(rows,'joint')
        bias=np.array([perturb(r[0],'double') for r in rows])
        aux=np.where(ideal==INF,INF,ideal+bias)
        assert np.array_equal(dist==INF,ideal==INF)
        base=project(references(ref),aux,2*AMP)
        for regime,real_error,sample,mask in [
                ('random_002',20000,noise,present),
                ('random_005',50000,noise,present),
                ('random_010',100000,noise,present),
                ('offset_010',100000,np.broadcast_to(np.sign(noise[:,:1,:1]),noise.shape),present),
                ('missing_half_002',20000,noise,np.random.default_rng(4257).random(dist.shape)>=.5),
                ('missing_all',0,noise,np.zeros_like(present)),
                ('wrong_source',20000,noise,present)]:
            delta=(changes if regime!='wrong_source' else alt)+np.rint(sample*real_error).astype(np.int64)
            for bound in (20000,50000,100000,150000):
                fit=inertial_bounds(base,dist,delta,mask,bound)
                hits=flags(pair,fit,opened)
                correct=int((hits&shared).sum())
                false=int((hits&~shared).sum())
                if bound>=real_error and regime!='wrong_source':
                    assert fit.ok.all() and ((fit.low<=truth)&(truth<=fit.high)).all()
                    assert false==0
                results.append(dict(group=group,regime=regime,bound_m_s=bound/1.e6,
                    correct=correct,faults=int((opened&shared).sum()),
                    recovery=round(100*correct/(opened&shared).sum(),4),
                    false=false,other=int((opened&~shared).sum()),
                    unsupported_drives=int((~fit.ok).sum()),drives_with_false=int((hits&~shared).any(1).sum())))
    with dest.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
