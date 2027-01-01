"""Offline integrity and consistency checks. For authenticity, retain an external checkpoint."""
from pathlib import Path
from collections import Counter,defaultdict
from math import isclose
import csv,hashlib,json,argparse
from delivery import Checkpoint,verify_evidence
ROOT=Path(__file__).resolve().parent
keys=('split','scene','jitter','error','seed','n','broadcasts')
policies={
 'review_only':('episode',None),'carry_hold':('carry','carry'),'current_hold':('current','current'),
 'episode_hold':('episode','episode'),'strict_hold':('episode','strict'),
 'dual_hold':('dual','dual'),'dual_review':('dual',None),'dual_strict':('dual','strict'),
 'onset_hold':('onset','onset'),'onset_review':('onset',None),'onset_strict':('onset','strict')}
methods={'episode','carry','current','dual','strict','onset','episode15','episode_tuned','stopped_now'}

def key(r):return tuple(r[c] for c in keys)
def csvrows(path):
    with path.open(newline='') as f:yield from csv.DictReader(f)

def verify(folder,checkpoint=None):
    if not __debug__:raise RuntimeError('Enable assertions for verification')
    doc=json.loads((checkpoint or folder/'checkpoint.json').read_text())
    cp=Checkpoint(doc['count'],doc['head'])
    expected={'queue.csv','delivery.csv','scores.csv','cuts.json','evidence.jsonl','per_receiver.csv'}
    if cp.count>242:expected.add('coverage.json')
    assert set(doc['files'])==expected
    for filename,digest in doc['files'].items():
        assert hashlib.sha256((folder/filename).read_bytes()).hexdigest()==digest,filename
    with (folder/'evidence.jsonl').open() as f:
        assert verify_evidence(f,cp)=='verified'
    evidence=[json.loads(line)[1] for line in (folder/'evidence.jsonl').read_text().splitlines()]
    totals=defaultdict(Counter)
    for r in csvrows(folder/'per_receiver.csv'):
        t=totals[key(r)]
        assert int(r['receiver_index'])==t['count']
        t['count']+=1
        assert 0<=int(r['positive'])<=int(r['received'])
        for c in ['received','positive']+[k for k in r if k.endswith(('_tp','_fp'))]:t[c]+=int(r[c])
    assert len(totals) in (22,28,34)
    coverage=json.loads((folder/'coverage.json').read_text()) if cp.count>242 else {}
    found=defaultdict(dict)
    for r in csvrows(folder/'scores.csv'):
        k=key(r)
        name=r['method']
        assert k in totals and name in methods and name not in found[k]
        tp,fp,tn,fn=[int(r[x]) for x in ('tp','fp','tn','fn')]
        t=totals[k]
        assert min(tp,fp,tn,fn)>=0 and tp+fp+tn+fn==int(r['n'])==t['received'] and tp+fn==t['positive']
        assert 0<float(r['weighted_f1'])<=1
        for col,v in [('fpr',fp/(fp+tn)),('recall',tp/(tp+fn)),('f1',2*tp/(2*tp+fp+fn)),('precision',tp/(tp+fp))]:
            assert isclose(float(r[col]),v,rel_tol=1e-12,abs_tol=1e-14)
        if k[0]=='Validation':assert float(r['fpr'])<=(.001 if name=='strict' else .01)
        if name not in ('episode_tuned','stopped_now'):
            assert (t[name+'_tp'],t[name+'_fp'])==(tp,fp)
        if k[0]=='Transfer':
            c=coverage[r['scene']]
            assert c['observations']==int(r['n']) and c['broadcasts']==int(r['broadcasts'])
            assert c['receiver_files']==t['count'] and c['shared_keys_with_0200']==0
        found[k][name]=(tp,fp)
    assert set(totals)==set(found) and all(set(g)==methods for g in found.values())
    seen=defaultdict(set)
    rows=list(csvrows(folder/'delivery.csv'))
    assert len(rows)==cp.count==len(totals)*len(policies)
    for i,(r,e) in enumerate(zip(rows,evidence,strict=True),1):
        k=key(r)
        policy=r['policy']
        assert policy not in seen[k] and policy in policies
        seen[k].add(policy)
        assert int(r['record'])==i and all(int(r[name])==v for name,v in e.items())
        alert,hold=policies[policy]
        a=found[k][alert]
        h=found[k][hold] if hold else (0,0)
        assert e['input']==int(r['n'])==e['delivered']+e['quarantined']
        assert e['allowed']==e['input']-sum(a) and e['review']==sum(a)-sum(h)
        assert e['quarantined']==sum(h) and e['unexpected_delivery']==e['unexpected_loss']==0
        pos=totals[k]['positive']
        for j,(label,n) in enumerate([('labelled',pos),('benign',e['input']-pos)]):
            assert 0<=h[j]<=a[j]<=n and int(r[label+'_review'])==a[j]-h[j]
            assert int(r[label+'_held'])==h[j] and int(r[label+'_passed'])==n-h[j]
            assert isclose(float(r[label+'_hold_rate']),h[j]/n)
    assert set(seen)==set(totals) and all(s==set(policies) for s in seen.values())
    checked=set()
    for row in csvrows(folder/'queue.csv'):
        k=key(row)
        assert k not in checked
        checked.add(k)
        a,b=found[k]['dual']
        assert int(row['alerts'])==a+b and int(row['benign_alerts'])==b
        n=int(row['cases'])
        assert n==sum(int(row[v]) for v in ['only_labelled','only_benign','mixed'])
        assert int(row['only_benign'])+int(row['mixed'])<=b
        assert int(row['only_labelled'])+int(row['mixed'])<=a
        assert 0<=int(row['priority_cases'])<=n<=a+b and len(row['membership_sha256'])==64
        assert isclose(float(row['reduction']),1-n/(a+b))
    assert checked==set(totals)
    print(f'PASS: {len(totals)} conditions, {len(methods)*len(totals)} scores, {len(rows)} delivery replays, {sum(t["count"] for t in totals.values())} receiver rows, aggregate evidence chain and files')
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('results',type=Path,nargs='?',default=ROOT/'results')
    a.add_argument('--checkpoint',type=Path)
    args=a.parse_args()
    verify(args.results,args.checkpoint)
