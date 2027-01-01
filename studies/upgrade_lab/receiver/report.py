"""Rebuild the offline results reader using the verified aggregate tables."""
from pathlib import Path
import csv,json,sys,itertools
from collections import defaultdict
from verify import verify,csvrows,ROOT

def f1(tp,fp,p):
    return (2*tp/(tp+fp+p)) if tp+fp+p else 0

def sensitivity(path):
    # Recompute after dropping any pair of sampled receiver files. Descriptive only.
    rows=defaultdict(list)
    for r in csvrows(path):
        if r['split']=='Transfer':
            rows[(r['scene'],r['jitter'],r['error'])].append(r)
    out={}
    for (name,j,e),data in rows.items():
        records={}
        for method,old in [('episode','current'),('dual','carry'),('onset','carry')]:
            if len(data)<3:continue
            def metric(rows,m):
                return f1(sum(int(i[m+'_tp']) for i in rows),sum(int(i[m+'_fp']) for i in rows),
                       sum(int(i['positive']) for i in rows))
            shifts=[]
            for pair in itertools.combinations(range(len(data)),2):
                sel=[d for i,d in enumerate(data) if i not in pair]
                shifts.append(100*(metric(sel,method)-metric(sel,old)))
            records[method]=[min(shifts),max(shifts)]
        out['|'.join((name,j,e))]=records
    return out

def render(folder,dest):
    verify(folder)
    scores=list(csvrows(folder/'scores.csv'))
    delivery=list(csvrows(folder/'delivery.csv'))
    coverage=json.loads((folder/'coverage.json').read_text()) if (folder/'coverage.json').is_file() else {}
    fields=['scene','split','jitter','error','seed']
    def group(r):return '|'.join(r[k] for k in fields)
    db={}
    for row in scores:
        entry=db.setdefault(group(row),{k:row[k] for k in fields+['n','broadcasts']})
        entry.setdefault('metrics',{})[row['method']]={k:float(row[k]) for k in ['tp','fp','tn','fn','precision','recall','f1','weighted_f1','fpr']}
    for r in delivery:
        db[group(r)].setdefault('gate',{})[r['policy']]={k:int(r[k]) for k in ['delivered','review','quarantined','labelled_held','benign_held','labelled_passed','benign_passed','benign_review','labelled_review']}
    for r in csvrows(folder/'queue.csv'):
        db[group(r)]['queue']={k:int(r[k]) for k in ['cases','alerts','only_benign','only_labelled','mixed','priority_cases','peak_case_size']}
    payload=dict(cases=list(db.values()),coverage=coverage,ranges=sensitivity(folder/'per_receiver.csv'))
    text=(ROOT/'report.html.in').read_text()
    text=text.replace('@@DATA@@',json.dumps(payload,separators=(',',':')).replace('<','\\u003c'))
    for k,v in dict(scores=len(scores),replays=len(delivery),conditions=len(db)).items():text=text.replace('@@'+k+'@@',str(v))
    dest.write_text(text)
if __name__=='__main__':
    render(Path(sys.argv[2]) if len(sys.argv)>2 else ROOT/'results',Path(sys.argv[1]))
