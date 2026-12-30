"""Merge the archived benchmark tables with the new model, bias and timing results."""
import json,re,sys
from html import escape as esc
from pathlib import Path
HERE=Path(__file__).resolve().parent
root=Path.cwd()
def load(k):return json.loads((root/(k+'.json')).read_bytes())
def ext(k):return load('extension/results/'+k)
def bias(k):return load('bias_study/results/'+k)
data=json.loads((HERE/'results/results.json').read_bytes())
study=data['groups']
names={'RF79':'Forest 79','RF19':'Forest 19','LR79':'Logistic 79','LR19':'Logistic 19','RF79_open':'Forest 79, no guard'}
groups={'changed_native':'Changed motion','route_native':'Car following','changed_tail':'Changed motion + delay','route_tail':'Car following + delay'}
gnames={'smooth':'Smooth motion','changed':'Changed motion','route':'Car following'}
def pc(z):return '—' if z is None else f'{100*z:.2f}%'
def ci(z):return '—' if z is None else ' to '.join(f'{100*k:.2f}' for k in z)
def fmt(z):return '—' if z is None else f'{z:,}' if type(z)==int else str(z)
def f(z):return f'{z:.4f}'
def friendly(z):return z.replace('_',' ').capitalize()
old=(root/'paper_review/VerdictTrace_Benchmark_Tables.html').read_text()
css=old.split('<style>')[1].split('</style>')[0]
sections=[]
def start(title,body,source,batch='New timing study'):
    sections.append([title,batch,'<p>'+esc(body)+'</p>',source])
def add(s):sections[-1][2]+=s
def note(s):add('<div class="note">'+esc(s)+'</div>')
def table(title,cols,rows):
    cols=cols.split('|')
    out='<div class="block"><h3>'+esc(title)+'</h3><div class="tbl" tabindex="0"><table><thead><tr>'+''.join('<th scope="col">'+esc(c)+'</th>' for c in cols)+'</tr></thead><tbody>'
    for row in rows:
        assert len(row)==len(cols),(row,cols)
        attr=' class="mark"' if row[0] in ('Forest 79','Guarded forest 79','Reference') else ''
        out+='<tr'+attr+'>'+''.join('<td>'+esc(fmt(a))+'</td>' for a in row)+'</tr>'
    add(out+'</tbody></table></div></div>')
sour='deadline_review/results/results.json · PLAN.md · deadline.py · audit.py'
start('Decision time and explanation time','Each group has 120 new simulated drives and 14,400 checkpoints. The same drives appear again with an artificial delay of 120 ms on a randomly selected 10% of available radio packets. All models see only samples taken by the checkpoint. A review preserves definite answers from 40 ms and rechecks unknowns at 100 ms. It cannot change a vehicle action.',sour)
def get(g):return study[g]['RF79']
table('Guarded forest with 79 inputs','Condition|40 ms answers|40 ms wrong|100 ms once|Review answers|Review wrong|Unanswered|Correct / scheduled|Different from once',[
    [title,z['ms40']['answered'],z['ms40']['wrong'],z['ms100']['answered'],z['review']['answered'],z['review']['wrong'],z['review']['unanswered'],pc(z['review']['yield_correct']),z['different']] for g,title in groups.items() for z in [get(g)]])
table('Additional answers over 40 ms with paired 95% intervals','Condition|Added|Wrong added|Added error|95% interval (%)|Coverage gain (pp)|95% interval (pp)|Met both point targets',[
    [title,z['extra'],z['extra_wrong'],pc(z['added_risk']['estimate']),ci(z['added_risk']['ci']),f"{100*z['gain']['estimate']:.2f}",ci(z['gain']['ci']),'Yes' if z['point_target'] else 'No'] for g,title in groups.items() for z in [get(g)]])
note('With standard simulated delays, 11,151 of 28,800 received an explanation. 11,120 were correct. All 3,042 additions were missing a timely input at 40 ms. One pass at 100 ms produced exactly the same final labels. With extra delay, two correct answers were retained in car following. Zero observed mistakes cannot establish zero future risk.')
add('<p>Point targets require a coverage gain of at least 5 percentage points and observed added error at or below 1%. Confidence intervals resample 120 entire drives within each condition 2,000 times. The model stays fixed. The 1% threshold is a research target.</p>')
start('Five models with the same deadlines','RF denotes a random forest. Logistic regression and the forest use either 19 baseline or 79 extended features. Training uses the same 120 mixed drives and calibration uses 80 other drives. All models require two current inputs and a calibration bin with at least 20 examples and 80% reliability. The guard also withholds a top guess of normal or shared error. Forced macro F1 requires a guess before these restrictions. Error uses answered checkpoints only.',sour)
for g,title in groups.items():
    table(title,'Configuration|F1 at 40|F1 at 100|40 ms answers|100 ms once|Review|Wrong|Coverage|Error|Correct / all|Added|Added wrong|Different from once',[
        [name,f(z['ms40']['forced_macro_f1']),f(z['ms100']['forced_macro_f1']),z['ms40']['answered'],z['ms100']['answered'],z['review']['answered'],z['review']['wrong'],pc(z['review']['coverage']),pc(z['review']['risk']),pc(z['review']['yield_correct']),z['extra'],z['extra_wrong'],z['different']] for k,name in names.items() for z in [study[g][k]]])
note('A higher forced F1 can coincide with more mistakes on the cases a system elects to answer. Compare model pairs at the same answer count in the next topic.')
start('Equal coverage, ties and common answers','Each model ranks eligible 100 ms cases by estimated reliability and uses the same random tie order to answer 3,600 per group. The diagnostic relaxes the confidence threshold but keeps guard and input rules. The range spans all choices in the boundary tie. Common answers use both models’ normal review rules. Paired differences are guarded forest 79 minus the named model, in percentage points.',sour)
for g,title in groups.items():
    table(title,'Other configuration|Errors / 3,600|Tie range|Selected / tied|Both answer|79 wrong|Other wrong|Δ coverage (pp)|95% interval|Δ error (pp)|95% interval',[
        [name,rank['wrong'],f"{rank['min_wrong']} to {rank['max_wrong']}",f"{rank['taken']:,} / {rank['tied']:,}",p['common'],p['candidate_wrong'],p['method_wrong'],f"{100*p['coverage']['estimate']:.2f}",ci(p['coverage']['ci']),f"{100*p['risk']['estimate']:.2f}",ci(p['risk']['ci'])] for k,name in names.items() for zz in [study[g][k]] for p,rank in [(zz['candidate_minus_method'],zz['ranked_25'])]])
note('On the 4,314 standard car-following cases answered by both forests, each made 13 mistakes. Among cases answered by only one forest, the 79-feature model made 18 errors in 253 answers and the 19-feature model made 111 in 915. Different case selection explains much of the overall difference.')
start('Seven causes and unanswered cases','These are injected labels. Read the table by the true simulated cause. The guard blocks two predicted labels. It can still misclassify a true normal or shared-error case as another label. Each outage removes the radio stream needed for a selective answer.',sour)
for g,title in groups.items():
    rows=[]
    for k,name in names.items():
        for lab in data['labels']:
            z=study[g][k]['classes'][lab]
            a=z['answered']
            rows.append([name,friendly(lab),z['total'],a,a-z['wrong'],z['wrong'],z['total']-a,pc(a/z['total']),pc(z['wrong']/a if a else None),z['added'],z['added_wrong']])
    table(title,'Model|True cause|All|Answered|Correct|Wrong|Unanswered|Coverage|Error|Added|Wrong added',rows)
note('In standard car following the guarded 79-feature model got none of the 12 normal and six hidden shared-error cases it answered right. Its low overall error does not extend to those causes.')
start('Confusion matrices before abstention','Read each row as the true label and each column as the forced prediction. Both deadlines use exactly the same checkpoints. The two forest 79 variants have the same forced predictions because the guard operates afterward.',sour)
for g,title in groups.items():
    for when in ('ms40','ms100'):
        table(title+' · '+when[2:]+' ms','Model|Actual|Normal|Cadence|Local|External|Dual|Shared|Outage',[
            [name,friendly(lab),*row] for k,name in names.items() for lab,row in zip(data['labels'],study[g][k][when]['forced_matrix'])])
start('Earlier timing study and signed replay','The earlier primary-only follow-up used a different set of 240 drives. Each cutoff starts from 40 ms. These rows reuse checkpoints. The earlier 3,075 extra answers and the new 3,042 come from different drives.','bias_study/results/review.json and archive.json · extension/results/replay.json','Earlier timing study')
for g,v in bias('review')['groups'].items():
    table(gnames[g]+' · 14,400 checkpoints','Deadline|Answered|Wrong|Coverage|Error|Unanswered|Added|Wrong added|Added error|95% added error (%)|Gain 95% (pp)',[
        [str(q)+' ms',x['answers'],x['wrong'],pc(x['coverage']),pc(x['overall_error']),x['unanswered'],x['extra'],x['new_wrong'],pc(x['new_error']),ci(x['error_ci']),ci(x['gain_ci'])] for q in (40,50,60,80,100) for x in [v[str(q)]]])
a=bias('archive')['summary']
r=ext('replay')['summary']
table('Previously seen signed windows · 288','Hypothesis method|Answered|Wrong|Unanswered|Delivery unknown',[
    ['Original classifier',r['original']['answers'],r['original']['errors'],288-r['original']['answers'],98],
    *[[q,x['answers'],x['wrong'],288-x['answers'],a['unknown_outcome']] for q,x in [('New model at 40 ms',a['ms40']),('Review at 100 ms',a['ms100'])]]])
note('Five holds were requested and four were confirmed. One warning arrived. The review changed explanations only. The observations and recorded actions stayed fixed.')
start('Observer bias across 231 comparisons','Each of three motion groups contributes 120 drives. Eleven conditions and seven rules reuse the same 14,400 checkpoints in each group. Added counts are relative to the core classifier. Review here combines late primary readings with a witness check. The narrower primary-only study is reported separately.','bias_study/results/summary.json · comparison.csv · PROTOCOL.md','Witness study')
codes={'independent':'Independent','one_biased':'One biased','coupled':'Full offset on reference','half':'Half offset on reference','quarter':'Quarter on reference','target_only':'Target only','sudden':'Sudden target bias','drifting':'Gradual target bias','copy':'Exact biased copies','missing_control':'Missing reference','bad_control':'Bad reference'}
pol={'core':'Core','previous':'Previous vote','three':'Three timely','reference':'Reference','history':'History','combined':'Both checks','review':'Review + witness'}
b=bias('summary')
for g,title in gnames.items():
    for mode in b['conditions']:
        table(title+' · '+codes[mode],'Rule|Answers|Wrong|Coverage|Coverage 95% (%)|Error|Error 95% (%)|Unanswered|Added|Added wrong|Shared found|False shared',[
            [name,v['answers'],v['wrong'],pc(v['coverage']),ci(v['coverage_ci']),pc(v['risk']),ci(v['risk_ci']),v['abstained'],v['added'],v['added_wrong'],v['shared_found'],v['shared_false']] for k,name in pol.items() for v in [b['groups'][g][mode]['scores'][k]]])
start('Identical evidence and retrospective replay','In each constructed pair two explanations produce the same measurements. Every definite guess creates one correct and one wrong answer across the pair. The older 1,669 mistakes are from an earlier group than the 1,668 mistakes in the changed-motion bias study.','bias_study/results/summary.json · twins and retrospective.json','Witness study')
table('1,000 pairs · 2,000 scheduled cases','Rule|Pairs|Answers|Correct|Wrong|Withheld',[[pol[k],z['pairs'],z['answers'],z['correct'],z['wrong'],z['abstentions']] for k,z in b['twins'].items()])
table('Revisiting the same 2,453 earlier suggestions','Rule|Retained|Correct|Wrong|Withheld',[[friendly(k),z['added'],z['correct'],z['wrong'],z['withheld']] for k,z in bias('retrospective').items()])
note('An affected reference can suppress all mistakes simply by withholding all answers. The 50% error in the paired construction describes ambiguity, not how often these events happen in traffic.')
start('Earlier transfer experiment','Three groups of 120 drives each. Every row within a group uses the same checkpoints. The first forest used only the earlier training distribution. Mixed training included changed motion, with car following kept out of fitting. Guarded variants refuse unique predictions for normal and shared error.','extension/results/classification.json · PLAN.md','Transfer study')
models={'original':'Original 5 s','prior_rf':'Earlier forest','logistic':'Logistic 19','mixed_rf':'Mixed forest 19','mixed_guard':'Guarded forest 19','extended':'Forest 79, no guard','proposed':'Guarded forest 79'}
for g,title in gnames.items():
    v=ext('classification')['tests'][g]['scores']
    table(title,'Model|Forced F1|F1 95%|Answers|Wrong|Coverage|Error|Error 95% (%)|Wrong / 3,600|Missing|Ambiguous|Sparse|Uncertain',[
        [name,f(x['f1']),ci(x['f1_ci']),x['answers'],x['errors'],pc(x['coverage']),pc(x['risk']),ci(x['risk_ci']),x['at_25']['errors'] if x['at_25'] else None,*[x['reasons'].get(k,0) for k in ('missing','ambiguous','sparse','uncertain')]] for key,name in models.items() for x in [v[key]]])
    table(title+' · correct / wrong / withheld by true cause','Model|Normal|Cadence|Local|External|Dual|Shared|Outage',[[name,*[f"{m['answered']-m['errors']:,} / {m['errors']:,} / {m['total']-m['answered']:,}" for lab in data['labels'] for m in [v[key]['by_label'][lab]]]] for key,name in models.items()])
start('Earlier observer follow-up','These 360 drives are separate from the preceding 360. The vote uses a supplementary measurement source. Each condition changes the observer data on the same motion and original measurements.','extension/results/witness.json · WITNESS_PLAN.md','Transfer study')
w=ext('witness')
for g,title in gnames.items():
    z=w['tests'][g]
    rows=[]
    for k,v in z['baselines'].items():
        rows.append([{'original':'Original','prior_rf':'Earlier forest','core':'Core'}[k],'No votes',v])
    for m in w['conditions']:
        for k,v in z['conditions'][m].items():rows.append([friendly(k),friendly(m),v])
    table(title,'Method|Condition|Answers|Wrong|Unanswered|Coverage|Error|Added|Wrong added|Shared correct|Shared total',[
        [name,mode,v['answers'],v['errors'],v['unanswered'],pc(v['coverage']),pc(v['risk']),v.get('extra'),v.get('extra_wrong'),v['shared_correct'],v['shared_total']] for name,mode,v in rows])
o=ext('observers')
table('Separate observer check · 4,000 matched clips per condition','Condition|Method|Answers|Wrong|Error|False support|Missed|Withheld',[
    [friendly(k),friendly(m),v['answers'],v['wrong'],pc(v['risk']),v['false_support'],v['missed'],v['abstained']] for k in o['order'] for m in ('history','event') for v in [o['conditions'][k][m]]])
note('In this clip table, the suffix is the percent correlation of event noise. A common offset can survive independent noise. Exact copies are easier for a scatter check to detect.')
start('External urban broadcasts','VeReMi NextGen v1, urban density 2, publisher Train partitions. Each scene has 291,050 receptions. The two scenes share 102,782 message keys. Contradictory broadcast groups are excluded. A match requires the same actor’s earlier self-state from other logged records. This is an offline binary task.','bias_study/results/external.json · external.py · Zenodo 19665762','External comparison')
x=bias('external')
for scene,name in [('braking','Feigned braking'),('stop','Sudden stop')]:
    z=x[scene]
    table(name+' · '+fmt(z['conflicts'])+' conflicts excluded','Lookup|Eligible|Matched|Coverage|TP|FP|TN|FN|Precision|Matched recall|All-positive yield|Unmatched positive|Unmatched negative',[
        [l,a['eligible'],a['matched'],pc(a['coverage']),a['tp'],a['fp'],a['tn'],a['fn'],pc(a['precision']),pc(a['matched_recall']),pc(a['all_positive_yield']),a['unmatched_positive'],a['unmatched_negative']] for k,l in [('short','100 ms'),('long','500 ms'),('project','Projected 500 ms'),('rotated','Wrong actor control')] for a in [z['scores'][k]]])
note('For sudden stops, 96.71% recall on matched records falls to 64.08% yield across all eligible positives. Excluding 3,843 unmatched positives would obscure the availability problem. The earlier validation reception task uses a different partition and unit.')
start('Where the project overlaps prior work','These papers and preprints set limits on novelty claims. Their labels, sensors and evaluation costs differ. The original published comparisons appear in the final topic.','Publisher abstracts, paper sections and official call links below','Literature')
refs=[
('CARdea · VehicleSec 2026, abstract','A second stage handles difficult messages. Two-stage decisions already exist.','https://www.usenix.org/conference/vehiclesec26/presentation/pese'),
('CREST · 2026 preprint, abstract','Abstaining event validation in vehicular networks. Distinguish warning decisions from later analyst explanations.','https://arxiv.org/abs/2610.24810'),
('MIRAGE · VehicleSec 2026, abstract','Emergency braking alerts and downstream consequences. Its binary F1 uses a different target.','https://www.usenix.org/conference/vehiclesec26/presentation/ka'),
('VeShare-EV · framework and abstract','Threshold witness endorsement has prior art. Ask whether the measurements are independent.','https://doi.org/10.1007/s12083-026-02285-9'),
('Distributed Multisensor Data Fusion · section 4','Unknown correlation and information reuse are established problems.','https://www.mdpi.com/1424-8220/17/11/2472'),
('IntentProv-IoV · section 5.7, table 8','Attribution under harder conditions is already studied.','https://www.mdpi.com/2073-8994/18/9/1430'),
('Gaber et al. · 2026 preprint, abstract','Closed-loop vehicle reaction logs overlap the delivery-to-response argument.','https://arxiv.org/abs/2611.11627'),
('Selective classification · NeurIPS 2017, abstract','Reporting risk together with coverage is established.','https://papers.nips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html'),
('ETSI TS 103 759 V2.2.1 · page 11','Local misbehaviour detection and reporting architecture.','https://www.etsi.org/deliver/etsi_ts/103700_103799/103759/02.02.01_60/ts_103759v020201p.pdf'),
('VeReMi NextGen · documentation','Simulation messages and labels.','https://github.com/VeReMi-dataset/VeReMi-NextGen/blob/main/Documentation/README.md'),
('VehicleSec 2027 · call for papers','Six-page work-in-progress track and current deadlines.','https://www.usenix.org/conference/vehiclesec27/call-for-papers'),
('VehicleSec 2027 · AI policy','Authors must independently develop and verify AI contributions. Wholesale AI generation is prohibited.','https://www.usenix.org/conference/vehiclesec27/ai-policy')]
for name,desc,url in refs:add('<p><a rel="noreferrer" target="_blank" href="'+url+'">'+esc(name)+'</a> &nbsp; '+esc(desc)+'</p>')
for match in re.finditer(r'<section id="s\d+"><small>.*?</small><h2>(.*?)</h2>(.*?)</section>',old,re.S):
    sections.append([match[1],'Original benchmarks',match[2].replace('class="tbl"','class="tbl" tabindex="0"'),''])
assert len(sections)==26
head=old.split('<header>')[0].replace('VerdictTrace | Benchmark tables','VerdictTrace | Complete benchmark review').replace('</style>','''
#filters{padding:0 0 8px}#controls{margin-top:10px;box-shadow:0 4px 10px #081d2b09}#topic{width:min(410px,100%)}#controls input{padding:11px 12px;font:14px system-ui;border:1px solid #bdcfd5;border-radius:7px;max-width:100%}#controls label{display:flex;gap:6px;flex-direction:column;font:600 13px system-ui;color:#425d6c}
[hidden]{display:none!important}#count{max-width:220px}section{scroll-margin-top:120px}.tbl:focus-visible{outline:3px solid #318ec9}.tbl{max-height:65vh}thead th{position:sticky;top:0;z-index:1}tr:hover td{background:#edf6fb}a{font-weight:600}
@media print{.tbl{max-height:none}thead th{position:static}td,th{white-space:normal!important;font-size:8px;padding:3px}.block{break-inside:auto}a{color:#234}}
</style>''')
nt=sum(s[2].count('<table>') for s in sections)
options=''.join(f'<option value="t{i}">{i:02d} · {a}</option>' for i,(a,b,body,src) in enumerate(sections,1))
head+='''<header><div class="wrap"><small>VerdictTrace &nbsp; / &nbsp; Simulation benchmarks &nbsp; / &nbsp; 29 December 2026</small><h1>Which warnings can we explain?</h1><p>Compare models at the same deadline, inspect withheld cases and trace an alert to the receiver. The tables work offline. Source links open on the web.</p></div></header>
<main><div class="cards">
<article><small>New evaluation</small><b>240 drives</b><p>28,800 checkpoints. The delay experiment repeats those drives. Each model uses the same inputs at each deadline.</p></article>
<article><small>At 100 ms</small><b>38.72% covered</b><p>11,120 correct answers, 31 errors and 17,649 withheld. These counts use the guarded 79-feature forest with standard delays.</p></article>
<article><small>Equal-deadline test</small><b>0 differences</b><p>One pass and the two-pass review agreed on all 28,800 standard checkpoints. Under extra delay, two answers differed.</p></article></div>
<div id="filters"><div id="controls"><label>Study<select id="topic"><option value="all">All studies</option>'''+options+'''</select></label><label>Find a study or table<input id="search" type="search" placeholder="e.g. sudden stop" autocomplete="off"></label><button id="reset">Show all</button><span id="count" aria-live="polite"></span></div></div>'''
body=''.join(f'<section id="t{i}"><small>{i:02d} &nbsp; / &nbsp; {esc(b)}</small><h2>{a}</h2>{t}'+(f'<p class="source">Source · {esc(s)}</p>' if s else '')+'</section>' for i,(a,b,t,s) in enumerate(sections,1))
foot="""</main><script>
const byId=id=>document.getElementById(id);
const controls=byId('topic'), search=byId('search'), sections=[...document.querySelectorAll('section')];
const index=sections.map(el=>({el,words:el.textContent.toLowerCase(),tables:el.querySelectorAll('table').length}));
function apply(){
 const needle=search.value.trim().toLowerCase(), t=controls.value;
 let shown=0,nt=0;
 for (const a of index){
   a.el.hidden=(t!=='all'&&a.el.id!==t)||!a.words.includes(needle);
   if(!a.el.hidden){shown++;nt+=a.tables}
 }
 byId('count').textContent=shown ? shown+' of '+sections.length+' topics · '+nt+' tables' : 'No results. Choose Show all.';
}
controls.onchange=()=>{search.value='';apply();byId('filters').scrollIntoView()};
search.oninput=()=>{controls.value='all';apply()};
byId('reset').onclick=()=>{controls.value='all';search.value='';apply();window.scrollTo(0,0)};
apply();
</script></body></html>"""
html=head+body+foot
assert html.count('<table>')==html.count('</table>')==nt and '95% interval' in html
(HERE/'VerdictTrace_Benchmarks_Complete.html').write_text(html,encoding='utf-8')
print(len(sections),'topics',nt,'tables',html.count('<tr>')-nt,'data rows')
