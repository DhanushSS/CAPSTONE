"""Recount every final decision from saved calls. Standard library only."""
from collections import Counter
from pathlib import Path
import json,gzip,csv,sys,hashlib
HERE=Path(__file__).resolve().parent
def recount(base):
    if not __debug__:raise RuntimeError('Turn on assertions')
    data=json.loads((base/'results.json').read_bytes())
    assert data['plan']==hashlib.sha256((HERE/'PLAN.md').read_bytes()).hexdigest()
    labs=data['labels']
    assert len(labs)==7 and set(data['groups'])=={f'{g}_{s}' for g in ('changed','route') for s in ('native','tail')}
    ids=set()
    group_ids={}
    for g,metrics in data['groups'].items():
        with gzip.open(base/(g+'.csv.gz'),'rt') as fp:rows=list(csv.DictReader(fp))
        keys=[(r['drive'],int(r['second']),r['axis'],r['truth'],int(r['tie'])) for r in rows]
        assert len(keys)==len(set(x[:2] for x in keys))==14400
        assert {x[1] for x in keys}==set(range(1,121))
        assert sorted(x[4] for x in keys)==list(range(len(rows)))
        cnt=Counter(x[0] for x in keys)
        assert len(cnt)==120 and set(cnt.values())=={120}
        label=g.split('_')[0]
        if label in group_ids:assert group_ids[label]==keys
        else:
            group_ids[label]=keys
            assert not ids&set(cnt)
            ids.update(cnt)
        assert len(metrics)==5
        real=[r['truth'] for r in rows]
        all_locked={}
        for k,t in metrics.items():
            predictions=[]
            def check(a,b):
                n=sum(x is not None for x in a)
                e=sum(x is not None and x!=y for x,y in zip(a,real))
                assert (n,e,n-e,len(a)-n)==(b['answered'],b['wrong'],b['correct'],b['unanswered'])
                assert abs(n/len(a)-b['coverage'])<1e-8 and abs(e/n-b['risk'])<1e-8
            for tick in ('40','100'):
                pred=[]; cm=Counter();eligible=[]
                for i,r in enumerate(rows):
                    f=k+'_'+tick+'_'
                    lab=r[f+'forced']; conf=float(r[f+'reliability']); why=r[f+'reason']
                    assert why in ('missing','uncertain','answered','ambiguous','sparse')
                    assert lab in labs and 0<=conf<=1
                    cm[real[i],lab]+=1
                    may=why!='missing' and (lab not in ('normal','shared') or k.endswith('_open'))
                    if may:eligible.append((-conf,int(r['tie']),lab!=real[i]))
                    assert (why=='answered')==(may and conf>=.80)
                    pred.append(lab if why=='answered' else None)
                stat=t['ms'+tick]
                check(pred,stat)
                mat=[[cm[i,j] for j in labs] for i in labs]
                assert mat==stat['forced_matrix']
                macro=sum(2*cm[x,x]/sum(cm[x,y]+cm[y,x] for y in labs) for x in labs)/7
                assert abs(macro-stat['forced_macro_f1'])<1e-8
                predictions.append(pred)
            first,last=predictions
            locked=[a if a is not None else b for a,b in zip(first,last)]
            all_locked[k]=locked
            check(locked,t['review'])
            extra=[i for i,a in enumerate(locked) if a and not first[i]]
            assert len(extra)==t['extra'] and sum(locked[i]!=real[i] for i in extra)==t['extra_wrong']
            assert Counter(rows[i][k+'_40_reason'] for i in extra)==t['extra_sources']
            assert sum(a!=b for a,b in zip(locked,last))==t['different']
            assert sum(bool(a and not b) for a,b in zip(first,last))==t['dropped']
            if g.endswith('_native'):assert locked==last
            for c,counts in t['classes'].items():
                points=[i for i,y in enumerate(real) if y==c]
                called=[i for i in points if locked[i]]
                add=[i for i in called if not first[i]]
                assert counts==dict(total=len(points),answered=len(called),wrong=sum(locked[i]!=c for i in called),
                    added=len(add),added_wrong=sum(locked[i]!=c for i in add))
            ranked=sorted(eligible)
            n=len(rows)//4
            assert len(ranked)>=n
            expected=t['ranked_25']
            assert sum(a[2] for a in ranked[:n])==expected['wrong']
            assert sum(a[2] for a in sorted(eligible,key=lambda x:(x[0],x[2]))[:n])==expected['min_wrong']
            assert sum(a[2] for a in sorted(eligible,key=lambda x:(x[0],not x[2]))[:n])==expected['max_wrong']
        for k,locked in all_locked.items():
            ref=all_locked['RF79']
            shared=[i for i,a in enumerate(ref) if a and locked[i]]
            comp=metrics[k]['candidate_minus_method']
            assert len(shared)==comp['common']
            assert sum(locked[i]!=real[i] for i in shared)==comp['method_wrong']
            assert sum(ref[i]!=real[i] for i in shared)==comp['candidate_wrong']
    assert len(ids)==240
    print('Recount passed for 240 unique drives, 28,800 checkpoints, two delay settings and 5 model configurations.')
    print('Verified all predictions against saved counts, 40 confusion matrices, macro F1, 140 class summaries, rankings and overlap.')
if __name__=='__main__':
    recount(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'results')
