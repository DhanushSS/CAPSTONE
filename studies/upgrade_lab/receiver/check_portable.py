"""Cross-check portable scoring, alert ordering and case counts on unperturbed urban 07:00."""
import json,zlib,sys,io,csv
from pathlib import Path
from period import get,complete,PINS
from receiver_demo import replay,ROOT
import numpy as np

def check(folder,cache):
    model=json.loads((ROOT/'model.json').read_text())
    with (ROOT/'results/queue.csv').open() as f:
        queue={r['scene']:r for r in csv.DictReader(f) if r['jitter']=='0.0' and r['split']=='Transfer'}
    for s in ['urban_feignedBraking','urban_suddenStop']:
        b=get(folder,s)
        name=PINS[s][0]
        with np.load(cache/('Transfer_'+name+'_0_0_25711.npz')) as z:ref=z['p']
        pos=alarms=cases=0
        for off,n in complete(b):
            rows=json.loads(zlib.decompress(b[off:off+n],-15))
            out=io.StringIO()
            result=replay(rows,model,out)
            scores=[json.loads(line)['score'] for line in out.getvalue().splitlines()]
            assert np.max(abs(ref[pos:pos+len(rows)]-scores))<5.01e-9
            pos+=len(rows)
            alarms+=result['review']
            cases+=result['cases']
            assert result['delivered']==len(rows) and not result['unexpected_loss'] and not result['unexpected_delivery']
        assert pos==len(ref) and alarms==int(queue[name]['alerts']) and cases==int(queue[name]['cases'])
        print(name,pos,alarms,cases,flush=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep assertions enabled')
    check(Path(sys.argv[1]),Path(sys.argv[2]))
