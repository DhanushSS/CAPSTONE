"""Independent standard-library recount from raw packets and frozen model decisions."""
import csv,hashlib,json,gzip,sys
from collections import Counter,defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
def check(root):
    stats=json.loads((root/'results.json').read_bytes())
    assert stats['plan']==hashlib.sha256((HERE/'PLAN.md').read_bytes()).hexdigest()
    stop='follow_up' in stats
    if stop:assert stats['follow_up']==hashlib.sha256((HERE/'STOP_PLAN.md').read_bytes()).hexdigest()
    by_seed=defaultdict(dict)
    with gzip.open(root/'decisions.csv.gz','rt') as f:
        for x in csv.DictReader(f):
            key=x['road'],int(x['seed'])
            p=x['profile'],int(x['second'])
            if p in by_seed[key]:raise ValueError('duplicate')
            by_seed[key][p]=x
    assert len(by_seed)==(120 if stop else 240)
    summaries=defaultdict(Counter)
    modes=tuple(next(iter(stats['groups'].values()))['methods'])
    counts=defaultdict(Counter)
    delays=defaultdict(Counter)
    pairs=defaultdict(Counter)
    samples=Counter()
    examples={}
    with gzip.open(root/'motion.csv.gz','rt') as f,gzip.open(root/'telemetry.csv.gz','rt') as v:
        motion,link=csv.DictReader(f),csv.DictReader(v)
        for (road,s),records in by_seed.items():
            assert len(records)==240 and road in ('signals','express')
            first=602000 if road=='signals' else 604000
            assert first<=s<first+120
            trace=[]
            for tick in range(1201):
                m,x=next(motion),next(link)
                for item in (m,x):
                    assert (item['road'],int(item['seed']),int(item['tick']))==(road,s,tick)
                sample=100*tick
                assert int(x['sample_ms'])==sample
                cur=int(x['radio_sent'])
                local=int(x['local_recv'])
                ref=int(x['ref_recv'])
                assert cur in (-2,sample) and (local==-2 or 5<=local-sample<=22) and (ref==-2 or 8<=ref-sample<=80)
                a,b=(round(float(m[f'{who}_speed'])*1e6) for who in ('a','b'))
                samples[road]+=a<100000
                if ref>=0:
                    assert abs(int(x['ref_a'])-a)<=200000 and int(x['ref_a'])-a==int(x['ref_b'])-b
                trace.append(x)
                for mode in ('clear','busy'):
                    key=road+'_'+mode
                    event=int(x[mode+'_recv'])
                    start=int(x[mode+'_start']);end=int(x[mode+'_end'])
                    ct=delays[key];ct['scheduled']+=1
                    if cur==-2:
                        assert event==start==end==-2
                        ct['not_sent']+=1
                    else:
                        assert start>=sample and 4<=end-start<=12
                        ct['sent']+=1
                        if event==-1:
                            assert mode=='busy'
                            ct['lost']+=1
                        else:
                            assert event>=end+6
                            if mode=='clear':assert event<=sample+44
                            ct['by40' if event<=sample+40 else 'by100_only' if event<=sample+100 else 'beyond100']+=1
                    if tick==0 or tick%10:continue
                    y=records[mode,tick//10]
                    truth=y['truth']
                    assert records['busy',tick//10]['truth']==records['clear',tick//10]['truth']
                    assert local>=0 and int(y['local'])==int(x['local_v'])
                    sent=any(int(z['radio_sent'])>=0 for z in trace[-3:])
                    heard=any(0<=int(z[mode+'_recv'])<=sample+100 for z in trace[-3:])
                    assert int(y['sender_gap'])==int(not sent) and int(y['receive_gap'])==int(not heard)
                    assert (not sent)==(truth=='outage')
                    radio=0<=event<=sample+100
                    assert y['radio']==(x['radio_v'] if radio else '')
                    assert y['ref_a']==x['ref_a'] and y['ref_b']==x['ref_b']
                    for data,flag in [('ref_a','flag_a'),('ref_b','flag_b'),('ref_same','flag_same')]:
                        discord=False
                        if radio and ref>=0:
                            lo,hi=sorted([int(y['local']),int(y['radio'])])
                            discord=not lo-320000<=int(x[data])<=hi+320000
                        assert int(discord)==int(y[flag])
                    assert y['flag_same']=='0'
                    sep=abs(a-b)>640000
                    assert sep==bool(int(y['separated']))
                    if truth=='normal':
                        q=pairs[key]
                        q['scheduled']+=1
                        if radio and ref>=0:
                            q['available']+=1;q['separated']+=sep
                            q['flagged_at_separation']+=sep and y['flag_b']=='1'
                        q['discrepant']+=int(y['flag_b'])
                        q['newly_answered']+=y['wrong_actor']=='shared' and y['review']=='unknown'
                    first_guess=y['first'];single=y['single']
                    val=single if first_guess=='unknown' else first_guess
                    assert val==y['review'] and val==y['same_source']
                    assert (first_guess=='unknown')==(y['reason40']!='answered')
                    assert (single=='unknown')==(y['reason100']!='answered')
                    if mode=='clear':assert single==val
                    if event<0 or event>sample+40:assert first_guess=='unknown'
                    if not radio:assert single=='unknown'
                    alt={'receiver_gap':'outage' if not heard else 'unknown',
                         'source_log':'outage' if not sent else 'unknown',
                         'reference':'shared' if y['flag_a']=='1' else 'unknown',
                         'wrong_actor':'shared' if y['flag_b']=='1' else 'unknown'}
                    alt['combined']=alt['source_log'] if not sent else alt['reference']
                    for k,label in alt.items():assert y[k]==(label if val=='unknown' else val)
                    for k in modes:
                        ans=y[k]!='unknown'
                        wrong=ans and y[k]!=truth
                        for label in ('all',truth):
                            counts[key,k,label].update({'n':1,'answers':int(ans),'wrong':int(wrong)})
                        if k not in ('first','single'):
                            start0=first_guess if k=='review' else val
                            new=ans and start0=='unknown'
                            summaries[key,k]['added']+=new
                            summaries[key,k]['wrong']+=new and wrong
                    if mode=='busy':
                        if y['receiver_gap']=='outage' and truth!='outage':examples.setdefault('false outage',y)
                        if y['review']=='unknown' and y['combined']=='shared':examples.setdefault('independent speed',y)
                        if y['wrong_actor']=='shared' and truth=='normal':examples.setdefault('misbound reference',y)
                        if val!=single:examples.setdefault('early answer',y)
        assert next(motion,None)==next(link,None)==None
    for key,sub in stats['groups'].items():
        for field,vv in pairs[key].items():assert vv==sub['normal_pairs'][field]
        for field,vv in delays[key].items():assert vv==stats['network'][key][field]
        for k,z in sub['methods'].items():
            for lab,item in [('all',z),*z['classes'].items()]:
                c=counts[key,k,lab]
                assert all(c[t]==item[t] for t in ['n','wrong','answers'])
                assert item['withheld']==c['n']-c['answers'] and item['correct']==c['answers']-c['wrong']
                assert abs(item['coverage']-c['answers']/c['n'])<1e-8
                if c['answers']:assert abs(item['error']-c['wrong']/c['answers'])<1e-8
                else:assert item['error'] is None
            if 'change' in z:assert all(z['change'][t]==n for t,n in summaries[key,k].items())
    for k,x in stats['motion'].items():assert samples[k]==x['slow']
    print(root.name,len(by_seed),'runs,',len(by_seed)*1201,'motion samples,',len(by_seed)*240,'policy rows verified')
    return examples
def audit(path):
    if not __debug__:raise RuntimeError('run without optimization')
    if (HERE/'MANIFEST.sha256').exists():
        for row in (HERE/'MANIFEST.sha256').read_text().splitlines():
            h,s=row.split('  ',1)
            p=(HERE/s).resolve()
            if not p.is_relative_to(HERE) or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError(s)
        print('Supplement file hashes match.')
    examples=check(path);check(path/'stops')
    for description,row in examples.items():print(description,row['road'],row['seed'],row['second'])
if __name__=='__main__':
    audit(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'results')
