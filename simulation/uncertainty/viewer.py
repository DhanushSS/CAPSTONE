"""Build the offline explorer from the archived counts using the standard library."""
from pathlib import Path
import json
from experiment import groups,transform,visible
from rules import direction
HERE=Path(__file__).resolve().parent
def example(seed,second,condition):
    _,_,_,r,block=next(z for z in groups(HERE/'wide',(616000,618000),60) if z[1:3]==(seed,second))
    x=visible(transform(block,r,condition),second*1000+100,'busy')
    def val(a):return round(a/1e6,3) if a is not None else None
    return [dict(tick=block[i][0],local=val(q.local),radio=val(q.radio),ref=val(q.ref),
                 signs=[direction(x[i-l].local,x[i-l].radio,q.ref) if i>=l else None for l in range(4)])
            for i,q in enumerate(x)]
def build(path):
    datasets={}
    for folder in ('results','wide'):
        d=json.loads((HERE/folder/'summary.json').read_text())
        datasets[folder]={k:{m:[v['n'],v['answers'],v['errors'],v['added']['answers'],v['added']['errors'],
                                    v['outage']['answers'],v['outage']['errors'],v['shared']['answers'],v['shared']['errors']]
                             for m,v in row.items()} for k,row in d['tables'].items()}
    datasets['examples']=[example(616002,1,'persistent'),example(616001,27,'age_300')]
    page=(HERE/'viewer.template').read_text().replace('%%DATA%%',json.dumps(datasets,separators=(',',':')))
    path.write_text(page,encoding='utf-8')
if __name__=='__main__':build(HERE/'VerdictTrace_Evidence_Explorer.html')
