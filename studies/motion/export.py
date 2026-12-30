"""Prepare a portable browser report with exact delay and minimum-gap counts."""
from collections import Counter,defaultdict
import csv
import json
import gzip
from pathlib import Path
ROOT=Path(__file__).resolve().parent
METHODS=('journal','original','guard','past','both10','both20','both30','both50')


def main():
    archive={}
    header=('batch','condition','link','method','checkpoints','correct_speed_additions',
            'wrong_speed_additions','answers','all_errors','coverage_percent')
    table=[header]
    for name in ('standard','braking','archive'):
        p=ROOT/'results'/name
        results=json.loads((p/'summary.json').read_text())
        audit=json.loads((p/'independent.json').read_text())
        results['examples']=audit['examples']
        results['controls']=json.loads((p/'controls.json').read_text())
        results['verification']=audit['counts']
        counts=defaultdict(Counter)
        with gzip.open(p/'decisions.csv.gz','rt') as f:
            r=csv.reader(f)
            next(r)
            for row in r:
                if row[16]=='0':
                    continue
                left,right,need=map(int,row[14:])
                key=row[3]+'/'+row[2]
                assert left and right and need==left+right-1
                counts[key][max(left,right),need,int(row[4]=='shared')]+=1
        for key,c in results['comparisons'].items():
            case,link=key.split('/')
            base=c['methods']['guard']
            for method in METHODS:
                a=c['methods'][method]
                table.append((name,case,link,method,c['n'],a['correct'],a['wrong'],
                              a['answers'],a['all_errors'],a['coverage_pct']))
            for method in ('motion','union'):
                comp=results['controls'][key]
                yes,no=comp[method+'_correct'],comp[method+'_wrong']
                prev=c['methods']['journal']
                ans=prev['answers']+yes+no
                table.append((name,case,link,method,c['n'],yes,no,ans,prev['all_errors']+no,
                              round(100*ans/c['n'],4)))
            c['hist']=[[*key2,n] for key2,n in sorted(counts[key].items())]
            for h in (10,20,30,50):
                ref=c['methods']['both'+str(h)]
                for correct,col in ((1,'correct'),(0,'wrong')):
                    assert ref[col]==base[col]+sum(n for radius,g,y,n in c['hist'] if y==correct and radius<=h)
            del c['times']['histogram']
        archive[name]=results
    with (ROOT/'all_results.csv').open('w',newline='') as f:
        csv.writer(f,lineterminator='\n').writerows(table)
    assert len(table)==461
    gaps={}
    with (ROOT/'gap_results'/'gap_summary.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            item=gaps.setdefault(row['gap'],{})
            item[row['state']]={k:int(v) for k,v in row.items() if k not in ('state','gap')}
    assert len(gaps)==7 and all(set(v)=={'healthy','continuous'} for v in gaps.values())
    archive['gaps']=gaps
    js=json.dumps(archive,ensure_ascii=False,separators=(',',':'))
    assert '</script' not in js
    (ROOT/'VerdictTrace_Motion_Study.html').write_text(
        (ROOT/'dashboard.template').read_text().replace('__DATA__',js),encoding='utf8')


if __name__=='__main__':
    main()
