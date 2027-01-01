"""Exercise the online decision engine, delivery policy and receipt auditor end to end."""
import argparse,csv,hashlib,json,shutil
from pathlib import Path

import numpy as np

from delivery import run_receiver,export_evidence,verify_evidence
from evaluate import save,contexts,rules
from policy import Episode,DualWindow,OnsetWindow

LABELS=('allow','review','quarantine')

def online(meta,speed,p,cut,kind=Episode):
    codes=bytearray()
    rx=-1
    for (r,k,s,t),v,q in zip(meta.tolist(),speed.tolist(),p.tolist(),strict=True):
        if rx!=r:
            if r<=rx:raise ValueError('Receiver order changed')
            rx=r
            engine=kind(hold=cut)
        codes.append(engine.observe(k,s,t,v,q).action)
    return np.frombuffer(codes,dtype=np.uint8)

def run(cache,dest):
    manifest=json.loads((cache/'manifest.json').read_text())
    cuts=json.loads((dest/'cuts.json').read_text())
    if len(manifest) in (28,34):
        shutil.copyfile(cache/'coverage.json',dest/'coverage.json')
    elif len(manifest)!=22:raise ValueError('Incomplete cache')
    elif (dest/'coverage.json').exists():raise ValueError('Use a clean destination')
    rows=[]
    evidence=[]
    receiver_rows=[]
    for m in manifest:
        with np.load(cache/m['file']) as z:
            y,p,meta,speed=z['y'],z['p'],z['meta'],z['speed']
        actions=online(meta,speed,p,cuts['strict'])
        dual=online(meta,speed,p,cuts['strict'],DualWindow)
        onset=online(meta,speed,p,cuts['strict'],OnsetWindow)
        methods=rules(p,contexts(meta,speed,p),cuts)
        assert np.array_equal(onset>0,methods['onset'])
        assert np.array_equal(onset==2,methods['strict'])
        assert np.array_equal(dual>0,methods['dual'])
        assert np.array_equal(dual==2,methods['strict'])
        assert np.array_equal(actions>0,methods['episode'])
        assert np.array_equal(actions==2,methods['strict'])
        assert np.all(~methods['current']|methods['episode'])
        assert np.all(~methods['episode']|methods['carry'])
        common={k:v for k,v in m.items() if k not in ('file','cut')}
        # Count receiver files affected, preserving zero-alert receivers.
        idx=meta[:,0]
        slices=np.r_[0,np.flatnonzero(np.diff(idx))+1,len(y)]
        for i,(a,b) in enumerate(zip(slices[:-1],slices[1:])):
            sub=y[a:b]
            subrow=dict(**common,receiver_index=i,received=b-a,positive=int(sub.sum()))
            for key in ['current','carry','episode','episode15','dual','onset','strict']:
                mask=methods[key][a:b]
                subrow[key+'_tp']=int((mask&sub).sum())
                subrow[key+'_fp']=int((mask&~sub).sum())
            receiver_rows.append(subrow)
        policies={'review_only':(actions>0).astype(np.uint8),
                  'current_hold':2*methods['current'].astype(np.uint8),
                  'carry_hold':2*methods['carry'].astype(np.uint8),
                  'episode_hold':2*methods['episode'].astype(np.uint8),
                  'strict_hold':actions,
                  'dual_hold':2*methods['dual'].astype(np.uint8),
                  'dual_review':(dual>0).astype(np.uint8),
                  'dual_strict':dual,
                  'onset_hold':2*methods['onset'].astype(np.uint8),
                  'onset_review':(onset>0).astype(np.uint8),
                  'onset_strict':onset}
        for name,codes in policies.items():
            stats=run_receiver(map(LABELS.__getitem__,codes.tobytes()))
            assert stats['unexpected_delivery']==stats['unexpected_loss']==0
            assert stats['input']==len(y)==stats['delivered']+stats['quarantined']
            held=codes==2
            reviewed=codes==1
            assert stats['quarantined']==held.sum() and stats['review']==reviewed.sum()
            extra={}
            for label,mask in [('labelled',y),('benign',~y)]:
                extra[label+'_held']=int((mask&held).sum())
                extra[label+'_passed']=int((mask&~held).sum())
                extra[label+'_review']=int((mask&reviewed).sum())
            extra['benign_hold_rate']=extra['benign_held']/int((~y).sum())
            extra['labelled_hold_rate']=extra['labelled_held']/int(y.sum())
            evidence.append(stats)
            rows.append(dict(record=len(evidence),**common,policy=name,**stats,**extra))
        print(m['file'],len(rows),flush=True)
    save(dest/'delivery.csv',rows)
    save(dest/'per_receiver.csv',receiver_rows)
    with (dest/'evidence.jsonl').open('w') as f:cp=export_evidence(evidence,f)
    with (dest/'evidence.jsonl').open() as f:assert verify_evidence(f,cp)=='verified'
    files=['scores.csv','delivery.csv','per_receiver.csv','cuts.json','evidence.jsonl']
    if len(manifest) in (28,34):files.append('coverage.json')
    (dest/'checkpoint.json').write_text(json.dumps(dict(**cp._asdict(),
        files={n:hashlib.sha256((dest/n).read_bytes()).hexdigest() for n in files}),indent=2)+'\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep assertions enabled')
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('cache',type=Path)
    a.add_argument('dest',type=Path)
    args=a.parse_args()
    run(args.cache,args.dest)
