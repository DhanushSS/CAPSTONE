"""Create the self-contained follow-up report from the checked CSVs."""
import sys
from pathlib import Path
from verify_fleet import read, verify, ROOT
from html import escape

def table(head,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+escape(t)+'</th>' for t in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in r)+'</tr>' for r in rows)+'</tbody></table></div>'

def build(out):
    verify()
    rows=[r for name in ['fleet','guarded'] for r in read(ROOT/(name+'.csv')) if r['split']=='Test']
    def find(scene,rule,policy='guard',position=.1,noise=.1,delay=200):
        results=[r for r in rows if r['rule']==rule and r['scene']==scene and r['policy']==policy and int(r['delay_ms'])==delay
                 and float(r['position_error_m'])==position and float(r['channel_error'])==noise]
        assert len(results)==1
        return results[0]
    def score(r):
        return f"{float(r['f1']):.2%} · {int(r['fp']):,}"
    def compare(position,err,delay):
        s=[]
        for scene,label in [('highway_stop','Highway stop'),('urban_stop','Urban stop'),('highway_braking','Highway braking'),('urban_braking','Urban braking')]:
            entries=[find(scene,rule,policy,position,err,delay) for rule,policy in [('immediate','matched'),('carry','guard'),('naive','guard'),('distinct','guard'),('combined','guard')]]
            s.append([label]+[score(r) for r in entries])
        return table(['Scenario','Current only','Local memory','Two receivers','Two send times¹','Local or peers'],s)
    def tradeoff(scene):
        options=[('Current message','immediate','matched'),('Previous local warning','carry','guard'),
                 ('Peers without a local check','distinct','matched'),('Peers with a local check','distinct','guard'),
                 ('Local history or peers','combined','guard'),('Recalibrate both cutoffs','distinct','balanced')]
        lines=[]
        for label,rule,policy in options:
            d=find(scene,rule,policy)
            lines.append([label]+[f"{int(d[k]):,}" for k in ('tp','fp','fn')]+[f"{float(d[k]):.2%}" for k in ('recall','f1','weighted_f1')])
        return table(['Rule','Hits','False','Misses','Recall','F1','Weighted F1'],lines)
    def valmax(rule,policy):
        saved=read(ROOT/('fleet.csv' if policy=='matched' else 'guarded.csv'))
        return max(float(r['fpr']) for r in saved if r['split']=='Validation' and r['policy']==policy and r['rule']==rule and r['delay_ms']=='200')
    ui=(ROOT/'template.html.in').read_text()
    for k,v in [('primary',compare(.1,.1,200)),('clean',compare(0.,0.,200)),('pos',compare(.1,0.,200)),('slow',compare(.1,.1,1000)),
                ('highway',tradeoff('highway_stop')),('urban',tradeoff('urban_stop')),('naive_limit',f"{valmax('naive','matched'):.2%}"),
                ('peer_limit',f"{valmax('distinct','matched'):.2%}"),('guard_limit',f"{valmax('distinct','guard'):.2%}")]:
        ui=ui.replace('@@'+k+'@@',v)
    assert '@@' not in ui
    out.write_text(ui)

if __name__=='__main__':
    build(Path(sys.argv[1]))
