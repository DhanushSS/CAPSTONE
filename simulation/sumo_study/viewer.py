"""Build the self-contained HTML review. Requires only the standard library."""
import json,csv,gzip
from pathlib import Path
HERE=Path(__file__).resolve().parent
def load(name):return json.loads((HERE/name).read_bytes())
def build():
    main,stop=[load('results/'+k+'results.json') for k in ('','stops/')]
    groups={**main['groups'],**{k.replace('signals','stops'):v for k,v in stop['groups'].items()}}
    network={**main['network'],**{k.replace('signals','stops'):v for k,v in stop['network'].items()}}
    keys={('602000','16'),('602000','36'),('602000','81'),('602009','86')}
    with gzip.open(HERE/'results/decisions.csv.gz','rt') as f:
        cases={r['second']:r for r in csv.DictReader(f) if (r['seed'],r['second']) in keys and r['profile']=='busy'}
    assert len(cases)==4
    data={'groups':groups,'network':network,'cases':cases,'mixture':load('mixture.json')}
    page=(HERE/'viewer.template').read_text().replace('@@DATA@@',json.dumps(data,separators=(',',':'),allow_nan=False).replace('<',r'\u003c'))
    (HERE/'VerdictTrace_SUMO_Lab.html').write_text(page,encoding='utf-8')
if __name__=='__main__':build()
