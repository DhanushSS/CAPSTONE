"""Build an offline, self-contained results reader from the checked CSVs."""
from pathlib import Path
from html import escape
import csv
import json
import sys

LAB=Path(__file__).resolve().parent
SRC=LAB/'results'
datasets={}
for name in ('repeat','speed','stress','transfer','pairs','can','cadence','can_check','v2x','v2x_history','v2x_blend','v2x_joint'):
    with (SRC/(name+'.csv')).open(newline='') as f:
        datasets[name]=list(csv.DictReader(f))

def row(file,**filters):
    hits=[d for d in datasets[file] if all(d[k]==str(v) for k,v in filters.items())]
    assert len(hits)==1,(file,filters)
    return hits[0]

def chart():
    methods=[('wide','Unrestricted bias'),('two_budget','Two-change limit'),('forward_motion','Motion, past only'),('motion_wide','Motion, full drive')]
    result=''
    for key,label in methods:
        d=row('repeat',case=2,method=key)
        x=float(d['recovery'])
        result+=f'<div class="bar"><b>{label}</b><div class="rail"><i style="width:{x:.5f}%"></i></div><strong>{x:.2f}%</strong><span>{int(d["correct"]):,}</span></div>'
    return result

def table(head,body):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+escape(str(x))+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in r)+'</tr>' for r in body)+'</tbody></table></div>'

def speed_table():
    entries=[]
    for group,scene in [('repeat','Repeat · 200 drives'),('main','Initial · 400 drives'),('close','Similar speeds · 100 drives')]:
        file='repeat' if group=='repeat' else 'speed'
        before,after=[row(file,case=2,group=group,method=x) for x in ('wide','motion_wide')]
        entries.append([scene,f"{int(before['faults']):,}",f"{float(before['recovery']):.2f}%",f"{float(after['recovery']):.2f}%",f"+{float(after['delta_pp_vs_wide']):.2f}",f"{float(after['low']):.2f} to {float(after['high']):.2f}",f"{after['false']} / {int(after['other']):,}"])
    return table(['Group','Open faults','Baseline','Motion','Gain (pp)','95% interval (pp)','False / other'],entries)

def v2x_table():
    body=[]
    for name,label in [('highway_stop','Highway stop'),('urban_stop','Urban stop'),('highway_braking','Highway braking'),('urban_braking','Urban braking')]:
        def entry(data,method,jit,**filters):
            x=row(data,split='Test',method=method,jitter_m=jit,scene=name,**filters)
            return f"{float(x['f1']):.2%} · {int(x['fp']):,}"
        body.append([label,entry('v2x','five_seconds',0.),entry('v2x_blend','spread',0.,channel_noise=0.),
                     entry('v2x_joint','joint_spread',0.,channel_noise=0.,seed=25711),
                     entry('v2x_blend','spread',.1,channel_noise=.1),
                     entry('v2x_joint','joint_spread',.1,channel_noise=.1,seed=25711)])
    return table(['Scenario','Original, clean','Spread, clean','Joint, clean','Spread, noisy','Joint, noisy'],body)

def sources():
    papers=[
    ('Fei et al. · IEEE TAC (2022)','Restricted switching and set-membership estimation','https://doi.org/10.1109/TAC.2021.3131545','Motivates testing a limited number of abrupt changes. Our implementation uses scalar intervals.'),
    ('Sensors (2024)','Vehicle velocity and slip estimation in extreme manoeuvres','https://doi.org/10.3390/s24020436','A comparison for a later hardware study of motion estimation under slip. None of its measurement bounds are assumed here.'),
    ('Rathore et al. (2023)','Distinguishing sensor faults and attacks using two-step verification','https://doi.org/10.1109/MobiSecServ58080.2023.10329092','Require additional evidence before escalating a sensor contradiction to suspected malicious behaviour.'),
    ('Moriano et al. (2022)','Detecting CAN masquerade attacks with signal clustering similarity','https://arxiv.org/abs/2201.02665','Relationships among signals motivate the paired-channel experiment. Our rule tests repeated payloads and does not reproduce clustering.'),
    ('Oualil et al. (2026)','CAN-TEMPO','https://doi.org/10.3390/technologies14060375','Multi-period timing provides a useful baseline direction. Our cadence checks are simpler.'),
    ('Hegde and Reddy · preprint (2026)','Behavioural residuals for automotive CAN','https://arxiv.org/abs/2608.05548','For isolated channels, score deviations against each identifier’s normal behaviour. Test the effect of removing constant-payload cues.'),
    ('PLOS ONE (2024)','A comprehensive guide to CAN IDS data and introduction of the ROAD dataset','https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0296879','Use separate benign driving sessions and attack categories for external testing. ROAD was not part of this run.'),
    ('Ghiro et al.','Physics Joins AI','https://ans.unibs.it/docs/assets/res/plexeMDS.pdf','Combining physical coherence with learned evidence motivated the receiver-history comparison. Physical consistency alone cannot establish intent.'),
    ('Bassi et al. · IEEE VTC (2026)','Infrastructure support for misbehaviour detection','https://doi.org/10.1109/VTC2026-Spring68026.2026.11756719','An infrastructure-assisted comparison for fleet corroboration. Test reports derived from the same source separately from independent observations.'),
    ('Peer-to-Peer Networking and Applications (2026)','VeShare-EV and multi-witness event evidence','https://link.springer.com/article/10.1007/s12083-026-02285-9','Compare independent witness receipts and verification after an outage. This is a future GhostTrace experiment.'),
    ('Pamfil et al. · AISTATS (2020)','DYNOTEARS','https://proceedings.mlr.press/v108/pamfil20a.html','Retain as a controlled comparison. The earlier team-specific score had little incremental value on top of a simple rule.'),
    ('Tavasoli et al. · data','GEM-CAN v2','https://zenodo.org/records/18283067','Recorded CAN traffic with controlled scenarios. Both recordings are from the same dataset.'),
    ('Hermann et al. · data','VeReMi NextGen','https://veremi-dataset.github.io/veremi-nextgen','Simulated cooperative messages. We used InTAS highway and urban, 2 AM, feigned braking and sudden stop.')]
    return ''.join(f'<article><div class="meta">{escape(a)}</div><a href="{url}">{escape(title)} ↗</a><p>{escape(s)}</p></article>' for a,title,url,s in papers)

def build(dest):
    template=(LAB/'reader.html.in').read_text()
    for marker,value in [('@@CHART@@',chart()),('@@SPEED@@',speed_table()),('@@RADIO@@',v2x_table()),('@@SOURCES@@',sources()),('@@JSON@@',json.dumps(datasets,separators=(',',':')).replace('<','\\u003c'))]:
        assert marker in template
        template=template.replace(marker,value)
    assert '@@' not in template
    dest.write_text(template)

if __name__=='__main__':
    build(Path(sys.argv[1]))
