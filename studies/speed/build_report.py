"""Pack local counts and two verified examples into one portable, offline page."""
from pathlib import Path
import json
root = Path(__file__).resolve().parent
def load(name):
    return json.loads((root/'results'/name).read_text())
s = load('summary.json')
w = load('ambiguity.json')
examples = load('examples.json')
incl = {k:v for k,v in examples.items() if k.startswith('new/busy/') and v['alternative']}
assert sum(s[b]['stats']['peer_calls'] for b in ('new','old')) == 730020
assert not any(s[b]['stats']['peer_mismatches'] for b in ('new','old'))
a = s['new']['conditions']['block_glitch/busy']
assert (a['nominal_wrong'], a['guarded_wrong'], a['nominal_correct']-a['guarded_correct']) == (110,0,1645)
assert w['new']['busy']['discrete'] + w['new']['busy']['additional'] == 918
code = (root/'report.template').read_text()
data = json.dumps([s,w,incl],separators=(',',':'),sort_keys=True)
assert '</script' not in data
(root/'VerdictTrace_Speed_Study.html').write_text(code.replace('__DATA__', data), encoding='utf8')
