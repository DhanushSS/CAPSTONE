"""Generate the offline study viewer from all three archived summaries."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
def build():
    d={}
    for stage in ('results','parallel_results','fresh_results'):
        doc=json.loads((ROOT/stage/'summary.json').read_text())
        tables={k:v for k,v in doc['tables'].items() if (k.endswith('/both/both') if stage=='results' else True)}
        d[stage]={k.replace('/both/both','/all'):v for k,v in tables.items()}
    html=(ROOT/'dashboard.template').read_text().replace('%%COUNTS%%',json.dumps(d,separators=(',',':')))
    (ROOT/'VerdictTrace_Identity_Study.html').write_text(html,encoding='utf8')
if __name__=='__main__':build()
