"""Generate standalone benchmark tables from the project and the review results."""
from pathlib import Path
import json,sys
from html import escape
HERE=Path(__file__).resolve().parent
VT=Path(sys.argv[1]).resolve()
def get(path):return json.loads((VT/(path+'.json')).read_bytes())
def own(name):return json.loads((HERE/(name+'.json')).read_bytes())
def pc(x):return '–' if x is None else f'{100*x:.2f}%'
def dec(x):return '–' if x is None else f'{x:.4f}'
def ci(u,scale=1):return '–' if u is None else ' to '.join(f'{scale*x:.{2 if scale==100 else 4}f}' for x in u)
def fmt(x):
    if x is None:return '–'
    if type(x)==int:return f'{x:,}'
    return str(x)
def label(x):return x.capitalize().replace('_',' ')
intro=[]
contents=[]
data=own('additional')
rec=own('recount')
ties=own('ties')
base=get('simulation_reference/summary')
onset=own('onset')
vt=get('results/benchmark')
ob=get('observer_reference/summary')
pair=get('validation/paired_results')
header="""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>VerdictTrace | Benchmark tables</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f7f7;color:#122d3d;font:16px/1.52 system-ui,sans-serif;font-variant-numeric:tabular-nums}
header{background:#112e3f;color:white;border-top:5px solid #48d2af;padding:28px 0 32px}
.wrap,main{max-width:1190px;width:94%;margin:auto}h1,h2,h3,p{margin:0}h1{font-size:clamp(28px,4vw,44px);letter-spacing:-1.4px;line-height:1.15;margin:11px 0}h2{font-size:25px;line-height:1.24;letter-spacing:-.5px}h3{font-size:17px;margin:20px 0 6px}
p{color:#495e6b;margin:8px 0 13px;max-width:1020px}header p{color:#d7e6eb}
small{font:650 12px ui-monospace,monospace;letter-spacing:1px;text-transform:uppercase;color:#116955}header small{color:#9bead9}
section,#controls,article{background:white;border:1px solid #d7e1e4;padding:22px;border-radius:14px;margin-top:17px;min-width:0}main{padding-bottom:54px}
#controls{display:flex;flex-wrap:wrap;gap:11px;align-items:center;margin-top:15px;background:#fbfdfd}
#filters{position:sticky;top:0;background:#f3f7f7;padding:3px 0 12px;z-index:2}
select,button{max-width:100%;font:600 14px system-ui;cursor:pointer;padding:10px;border-radius:7px;border:1px solid #bdcfd5;background:white;color:#122d3d}button{background:#076b5c;color:white;border-color:#076b5c}button:hover{background:#0b4c44}label{font-size:14px;color:#364e59}select{margin-left:5px}
#count{color:#496470;font-size:14px;margin-left:auto}.tbl{overflow:auto;margin:10px 0 14px}table{border-collapse:collapse;min-width:100%;white-space:nowrap;font-size:14px}
th,td{padding:10px 12px;text-align:right;border-bottom:1px solid #dce6e7}th{font-size:13px;background:#173649;color:white}td:first-child,th:first-child{text-align:left}td:first-child{font-weight:600}tr:nth-child(even){background:#f4f8f8}tr.mark{background:#dbf3eb}tr:hover td{background:#fef0de}
.note,aside{padding:13px 16px;font-size:15px;line-height:1.45;border-radius:8px;background:#fff1df;color:#783c16;margin:13px 0}aside{background:#dff1ec;color:#07614f}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:13px}article b{display:block;font-size:30px;letter-spacing:-.8px}article p{font-size:14px;margin-bottom:0}
.source{color:#4c6574;font:12px/1.5 ui-monospace,monospace;overflow-wrap:anywhere;margin-top:14px}a{color:#006b59}
:focus-visible{outline:3px solid #318ec9;outline-offset:3px}
@media(max-width:720px){.cards{grid-template-columns:1fr;gap:0}section,article,#controls{padding:15px}select{display:block;width:100%;margin:3px 0 0}#controls label{width:100%}#filters{position:static}h2{font-size:22px}}
@media print{header,th{background:white;color:#112d40}header p,header small{color:#112d40}#filters,.cards{display:none}.tbl{overflow:visible}table{font-size:9px}th,td{padding:4px;font-size:9px}tr,h3{break-inside:avoid}section{break-before:page;border:0;padding:0}section:first-of-type{break-before:auto}h3{break-after:avoid}@page{size:landscape;margin:12mm}}
</style></head><body>
<header><div class="wrap"><small>VerdictTrace &nbsp;/&nbsp; benchmark review &nbsp;/&nbsp; 29 Dec 2026</small>
<h1>What does a correct answer cost?</h1><p>Compare coverage, errors and verified delivery across the simulation studies. Filter the tables by topic or test group. Data stay in this file.</p></div></header>
<main>
<div class="cards">
<article><small>New model comparison</small><b>160 drives</b><p>19,200 additional simulated checkpoints plus the original 9,600. No refitting on test drives.</p></article>
<article><small>Changed motion · same volume</small><b>157 vs 23 errors</b><p>VerdictTrace versus a random forest, each answering 2,400 of 9,600 new checkpoints. Their selected cases can differ.</p></article>
<article><small>Independent measurement trial</small><b>338 of 360 pairs</b><p>Three-source voting got both labels right. A single observer got 334 pairs right. Hidden copying defeated both rules.</p></article>
</div>
<div id="filters"><div id="controls">
<label>Topic<select id="topic"><option value="all">All topics</option>@@OPTIONS@@</select></label>
<label>Model results<select id="split"><option value="all">All four test groups</option>@@SPLITS@@</select></label>
<button id="reset">Restore all</button><span id="count" aria-live="polite"></span>
</div></div>"""
parts={'new_transfer':'New drives · changed conditions','new_holdout':'New drives · same process',
       'original_transfer':'Original drives · changed conditions','original_holdout':'Original drives · same process'}
mods={'V5':'VerdictTrace 5 s','V1':'VerdictTrace 1 s','RF':'Random forest','Logistic':'Logistic regression','CART':'Single tree','AvailabilityRF':'Availability forest','Majority':'Majority class'}
def start(k,desc):
    if contents:contents.append('</section>')
    idx=len(intro)+1
    intro.append(f'<option value="s{idx}">{idx:02d} · {escape(k)}</option>')
    contents.append(f'<section id="s{idx}"><small>Study {idx:02d}</small><h2>{escape(k)}</h2><p>{escape(desc)}</p>')
def note(t):contents.append('<div class="note">'+escape(t)+'</div>')
def para(t):contents.append('<p>'+escape(t)+'</p>')
def cite(t):contents.append('<div class="source">Source · '+escape(t)+'</div>')
def subtitle(t):contents.append('<h3>'+escape(t)+'</h3>')
def table(t,cols,rows,split='',marked=()):
    if isinstance(cols,str):cols=cols.split('|')
    rel=f' data-split="{split}"' if split else ''
    out=[f'<div class="block"{rel}><h3>{escape(t)}</h3><div class="tbl"><table><thead><tr>'+''.join('<th scope="col">'+escape(x)+'</th>' for x in cols)+'</tr></thead><tbody>']
    for rr in rows:
        assert len(rr)==len(cols),(rr,cols)
        attr=' class="mark"' if rr[0] in marked else ''
        out.append('<tr'+attr+'>'+''.join('<td>'+escape(fmt(x))+'</td>' for x in rr)+'</tr>')
    contents.append(''.join(out)+'</tbody></table></div></div>')
def fullsum(z):
    return (sum(s["n"] for s in z.values()),*(sum(r[k] for r in z.values()) for k in ['unknown','review']))
def cf(v):return f'{v["blocked"]:,} / {v["n"]:,}'
start("Seven-way classification","Forced macro F1 averages the F1 scores of all seven classes when the model must answer. In selective mode, both inputs must be current and estimated reliability must reach 80%. Error divides mistakes by answers. A dash means there were no answers.")
for k,l in parts.items():
    m=data["comparisons"][k]["metrics"]
    table(l+' · '+str(m['V5']['windows'])+' checkpoints','Model|Macro F1|Forced accuracy|Answers|Coverage|Errors|Error / answers|ECE',
          [[nm,dec(v["macro_f1"]),pc(v["accuracy"]),v["answered"],pc(v["coverage"]),v["errors"],pc(v["risk"]),dec(v["calibration_ece"])] for tag,nm in mods.items() for v in [m[tag]]],k,['VerdictTrace 5 s'])
note("Original drives use 40 test sessions per group. New groups use 80 each. Every drive lasts two minutes. All methods share the 80 training drives and 40 calibration drives. ECE is ten-bin expected calibration error, including a zero sentinel for bins with too few examples. The availability forest sees only presence, recording density and window span.")
cite("additional.json · comparisons / metrics. All new comparisons are exploratory, using existing motion generators.")
start("Equal coverage and overlap","The common-volume diagnostic ranks eligible observations by estimated reliability. It takes 25% of all checkpoints for each model using a fixed random tie break. Each method can select different cases. This is an offline diagnostic, not a prospective confidence guarantee.")
for k,l in parts.items():
    out=data['comparisons'][k]
    rows=[]
    for key,name in mods.items():
        v=out["metrics"][key];match=out["common_accepted"][key]
        band=ties[k][key]
        rows.append([name,v['equal_n'],v['equal_errors'],pc(v['equal_risk']),f"{band['expected_errors']:.1f}",' to '.join(str(i) for i in band['tie_interval']),match['n'],match['vt_wrong'],match['other_wrong']])
    table(l,"Model|Top 25% count|Errors|Error / answers|Tie mean|Tie range (95%)|Both answer at 80%|VT5 wrong on both|Other wrong on both",rows,k,['VerdictTrace 5 s'])
para('The tie mean and 95% range show how many errors to expect if cases with identical reliability at the cutoff were reordered uniformly. These post hoc quantities use the hypergeometric distribution, conditional on this sample. Drive sampling uncertainty is shown separately.')
note("On the new changed drives, 2,818 cases were answered by both VerdictTrace 5 s and the random forest. Their error counts on this common set were 33 and 20. Of 339 additional cases answered only by VerdictTrace, 260 were wrong. The main gap concerns which cases are accepted.")
cite('additional.json · common_accepted. recount.json includes the four disjoint overlap cells. ties.json records the exact cutoff calculations.')
start("Paired uncertainty","Each entry is VerdictTrace 5 s minus the comparison model. Positive macro F1 favors VerdictTrace. Positive error means more mistakes per answer. Intervals use 2,000 resamples of whole drives and condition on the fitted models, selected sets and tie break. These exploratory intervals are not adjusted for multiple comparisons.")
for k,l in parts.items():
    rows=[]
    for tag,nm in mods.items():
        if tag=='V5':continue
        u=data['comparisons'][k]['vt5_minus_other'][tag];m=u['macro_f1'];r=u['risk'];q=u['equal_risk']
        def pp(t):return '–' if t is None else f'{100*t:+.2f}'
        rows.append([nm,dec(m['difference']),ci(m['ci']),pp(r['difference']),ci(r['ci'],100),pp(q['difference']),ci(q['ci'],100)])
    table(l+' · error gaps in percentage points','Other model|F1 gap|95% interval|Error gap|95% interval|25% error gap|95% interval',rows,k)
cite('additional.json · vt5_minus_other. A negative F1 gap favors the other model.')
start("Class-specific failures","Each cell reports correct, wrong and unanswered counts in that order. The outage rule requires an unknown response. The seven labels are injected simulation patterns. A percent correct on answered cases cannot be treated as all-case accuracy.")
for k,l in parts.items():
    z=rec[k]['selective']
    def cell(v):return f'{v["answers"]-v["errors"]:,} / {v["errors"]:,} / {v["n"]-v["answers"]:,}'
    table(l,['True pattern','N']+[mods[v] for v in ['V5','V1','Logistic','RF','CART']],
          [[label(t),z["V5"][t]['n']]+[cell(z[v][t]) for v in ['V5','V1','Logistic','RF','CART']] for t in data['label_order']],k,['Shared'])
cite("recount.json · selective. Full confusion matrices for all seven models are in additional.json.")
start("Threshold and calibration","The original experiment calibrated one- and five-second models separately. A higher threshold can leave more observations unanswered. The 80% row is the original primary operating point. The model-results filter above applies to the four comparison sections only.")
for k in ['holdout','transfer']:
    for model,v in base["attribution"][k].items():
        table(label(k)+' · '+label(model)+' · 4,800 cases','Threshold|Answers|Coverage|Errors|Error / answers',
             [[pc(u["threshold"]),u["n"],pc(u["coverage"]),u["errors"],pc(u["risk"])] for u in v['coverage_curve']],marked=['80.00%'])
        para('Raw ECE '+dec(v["raw_ece"])+'. After calibration '+dec(v['calibrated_ece'])+'. Original 95% interval for selective error at 80% reliability, in percent, '+ci(v['group_risk_interval'],100)+'.')
cite('simulation_reference/summary.json · attribution')
start('Paired observer votes','Each condition uses the same 360 paired scenarios across three original fresh seeds. The two worlds in each pair contain identical local and external reports with opposite labels. Both must be answered correctly to resolve the pair. One observer is the first eligible registered member. Identity and source rules need three agreements. Unanimity requires four.')
modes={'independent':'Independent readings','one_missing':'One missing','two_missing':'Two missing','two_late':'Two late','severe_noise':'Severe noise','shared':'Shared source known','three_copies':'Three copies known','hidden':'Shared source hidden'}
for key,mode in modes.items():
    rows=[]
    for tag,nm in [('first','One observer'),('identity','Three identities'),('source','Three sources'),('unanimous','Four unanimous')]:
        v=data['observer'][key][tag]
        rows.append([nm,v['resolved'],pc(v['pair_fraction']),ci(v['pair_ci'],100),v['answered'],v['wrong'],v['abstained'],pc(v['risk'])])
    table(mode+' · 720 warnings','Vote|Pairs / 360|Resolved|95% interval (%)|Answers|Wrong|Unanswered|Answer error',rows,marked=['Three sources'])
note('In the hidden-source construction all four witnesses share one reading. Balanced opposite labels and identical votes force one wrong decision per pair whenever both receive the same decisive answer. The resulting 50% is specific to this control.')
cite('observer_reference/records · signed claims recomputed across seeds 731041, 731042 and 731043. Historical 612031 excluded here.')
start("Observer replay by seed","These are the observed source votes and the simulated results if the advisory vote could request a hold. The working gate stays unchanged. Seed 612031 consists of retrospectively chosen hard pairs.")
for k in ['731041','731042','731043','612031']:
    rows=[]
    for tag,nm in modes.items():
        v=ob['results'][k][tag];m=v['sources'];u=v['outcomes']['sources']
        rows.append([nm,f'{m["resolved"]} / {m["pairs"]}',m['answered'],m['wrong'],m['n']-m['answered'],cf(u["genuine"]),cf(u["misleading"])])
    table('Run '+k,'Condition|Resolved|Answers|Wrong|Unknown|Genuine stops|Misleading stops',rows)
cite('observer_reference/summary.json · results / outcomes / sources')
start('Shared measurement diagnostic','The original diagnostic groups very similar earlier readings before deciding whether enough sources agree. These are seven versions of the same 400 clips. An abstention counts as no answer.')
table('Original grouping results','Condition|Clips|Flagged|Wrong by ID|Wrong by group|No group answer|Coverage',
      [[label(k),v["clips"],v["flagged"],v["identity_wrong"],v["effective_wrong"],v["effective_abstain"],pc(1-v["effective_abstain"]/v["clips"])] for k,v in base["similarity"].items()])
for k,caption in [('independent','Independent control'),('common_clean','Common measurement noise without the event bias'),('common_bias','Common measurement noise with a final bias')]:
    rows=[[f'{m} / 12',v['flagged'],v['wrong_identity'],v['answered'],v['wrong'],v['abstained'],pc(v['coverage']),pc(v['risk'])] for m,v in onset[k].items()]
    table(caption+' · 2,000 clips','Prior shared|Flagged|Wrong by ID|Group answers|Wrong|Abstained|Coverage|Answer error',rows)
note('The new timing comparison keeps the final two readings fixed within each event condition. More visible history can eliminate many wrong votes by declining more often. When 12 of 12 past readings share the error, no vote is offered. Error among answers is undefined.')
cite('simulation_reference/summary.json · similarity. Additional timing controls in onset.json and onset-plan.md.')
start('Gate and receiver','The numerator is a stop confirmed at the simulated gate. Stopping a genuine warning is harmful. Stopping a misleading warning is desirable. Unknown outcomes stay in the denominator. Scenarios within a study share inputs.')
pilot=get('reference/summary')
table('Pilot · 96 opportunities','Rule|Valid stops|Misleading stops|Fault stops|Unknown deliveries|Answers|Pattern errors',
      [[label(k),cf(v['valid']),cf(v['malicious']),cf(v['fault']),v["outcomes"]["unknown"],v['answers'],v['pattern_errors']] for k,v in pilot.items()])
sim=get('sim_reference/summary')
for title,src in [('Primary · 1,680 scheduled cases',sim['methods']),('Follow-up · 1,920 scheduled cases',get('sim_reference/followup/summary')['overall'])]:
    table(title,'Rule|Genuine stops|Misleading stops|Fault stops|Unknown|Genuine hold requests|Genuine hold still arrived',
          [[label(k),cf(v["valid"]),cf(v["misleading"]),cf(v["fault"]),sum(a["unknown"] for a in v.values()),v['valid']['requested'],v['valid']['hold_but_arrived']] for k,v in src.items()])
table('Primary · proposed source of inconsistency','Method|Answered|Coverage|Wrong|Answer error',[[label(k),v['answers'],pc(v['coverage']),v['errors'],pc(v['risk'])] for k,v in sim['attribution'].items()])
h=get('history_reference/summary')
for seed,s in zip(h['config']['seeds'],h['runs']):
    table('Historical window test · seed '+str(seed)+' · 23,400 cases','Rule|Valid stops|Misleading stops|Fault stops|Unknown|Review flags',
        [[{'current':'Current only','last':'Last value'}.get(m,m+' ms'),cf(v['valid']),cf(v['misleading']),cf(v['fault']),*fullsum(v)[1:]] for m in ['current','100','200','300','last'] for v in [s['overall'][m]]])
cite('reference, sim_reference, sim_reference/followup and history_reference · summary.json')
start('External V2X benchmarks','Four saved binary detectors run on VeReMi NextGen. These results concern reception labels. They do not measure warning delivery or seven-way causal attribution. Each scenario repeats messages across receivers. The final column gives recall with equal total weight per broadcast.')
m=vt['radio']
external=[('Highway braking · Test',m['policies']),('Highway stop · Test',m['transfer']['stop']['policies']),
          ('Urban braking · Test',m['transfer']['urban']['policies']),('Urban stop · Test',m['transfer']['urban_stop']['policies']),
          ('Urban braking · Validation',base['urban']['results']['urban_braking']['scores']),
          ('Urban stop · Validation',base['urban']['results']['urban_stop']['scores'])]
for title,policies in external:
    rows=[]
    for key,labelname in [('current_only','Current only'),('with_history','History'),('both_scenarios','Mixed train'),('five_seconds','5 s mixed')]:
        v=policies[key];r=v["test"]
        rows.append([labelname,r["total"],r['tp'],r['fp'],r['fn'],r['tn'],pc(r['precision']),pc(r['recall']),dec(r['f1']),pc(v['broadcast_weighted']['recall'])])
    table(title,'Method|N|TP|FP|FN|TN|Precision|Recall|F1|Weighted recall',rows,marked=['5 s mixed'])
table('Exploratory manual review routing on Test partitions','Partition|Extra queued messages|Review bundles|Positive only|Negative only|Mixed bundles',
      [[name,v['five_seconds']['queued_only'],r['cases'],r['all_positive'],r['all_negative'],r['mixed']] for name,v in external[:4] for r in [v['five_seconds']['bundles']]])
note('The four Test variants contain 902,120 receptions. Related variants share broadcast keys. The two urban Validation variants each contain 114,944 receptions and share 29,521 keys. Some earlier Test comparisons informed the extension. These totals are unsuitable for a pooled claim of independent generalization.')
cite('results/benchmark.json · radio / test and transfer. results/urban_holdout.json · results')
start('Same-vehicle evidence','Each unique broadcast is matched against the same vehicle’s earlier state when receiving other messages. This exploratory offline check uses publisher-provided IDs. It does not establish live access to internal sensors. A discrepancy exceeds 2 m/s or 2 m/s². The negative control rotates the identities.')
for key,v in pair.items():
    title={'feignedBraking':'Urban braking','suddenStop':'Urban stop'}[key]
    subtitle(title)
    para(f'Across {v["receiver_logs"]} logs, {v["three_plus"]:,} broadcasts were seen by three or more receivers. {v["three_plus_same_state"]:,} had matching speed and acceleration. Excluded conflicting groups totaled {v["conflicting_broadcasts"]}, including {v["conflicting_labels"]} with inconsistent labels.')
    table('Retrospective comparison','Match|Age|Pairs|Coverage|TP|FP|FN|TN|Recall|False flag rate|Unmatched +|Unmatched -',
          [[nm,t+' ms',c['paired'],pc(c["coverage"]),*[c[u] for u in ["tp","fp","fn","tn"]],pc(c['recall_on_matched']),pc(c['false_positive_rate_on_matched']),c['unmatched_positive'],c['unmatched_negative']] for k,nm in [('same_actor','Same'),('different_actor_control','Rotated')] for t in ('40','100','200') for c in [v[k][t]]])
para('The conditional 100 ms sudden-stop recall of 95.80% covers only 13,301 of 29,286 eligible broadcasts. Its denominator and input differ from the standalone external detector. It cannot replace the detector’s 6.15% per-reception recall.')
u=get("results/urban_pairs")
table('Separate urban speed replay · 200 senders, seven local conditions','Pattern|Examples|Correct|Wrong|Abstained',
      [[label(k),sum(v.values()),v[k],sum(v.values())-v[k]-v['unknown'],v['unknown']] for k,v in u['metrics']['selective'].items()])
note('The model answered 798 of 1,400 matched urban-motion examples and declined 602. Zero errors among those answers cannot establish perfect performance. The simulator supplied the speeds. Both observation streams and their cause labels were built locally.')
cite('validation/paired_results.json and its PLAN.md · results/urban_pairs.json')
start('Recorded CAN comparator','This earlier secondary study uses archived GEM-CAN data. No vehicle or device was used for this audit. There is no time join between GEM-CAN and the simulated warning streams. The mixed capture contains 43,444 frames. The 41,080 flooding frames dominate the aggregate score.')
r=[]
for key,v in vt['can']['policies'].items():
    x=v['scenario'];z=v['by_category']
    r.append([label(key),dec(x['f1']),pc(x['fpr']),pc(v['clean_test']['fpr']),*[z[tag]['flagged'] for tag in ('Brake Tampering','Steering Tampering','DoS','Normal')]])
for key,v in get('results/can_review')['methods'].items():
    x=v['scenario'];z=v['slices']
    r.append([label(key)+'*',dec(x['f1']),pc(x['fpr']),pc(v['clean']['fpr']),*[z[tag]['alerts'] for tag in ('Brake Tampering','Steering Tampering','DoS','Normal')]])
table('Counts of flagged frames by class','Comparator|Mixed F1|Mixed FPR|Clean FPR|Brake / 663|Steer / 662|Flood / 41,080|Normal / 1,039',r)
para('An asterisk denotes a retrospective variant. Byte rarity repeats the byte-model baseline. The unseen-identifier rule achieves F1 above 0.98 while missing every labelled brake and steering case. FPR means false positives divided by all actual negatives.')
cite('results/benchmark.json · can and results/can_review.json')
start('Investigations and recovery','Twelve held-out drives contribute a scheduled window every five seconds. These 288 windows overlap the seven-way evaluation. They are not an independent test sample.')
table('Recorded requests and outcomes','Measure|Count',[[label(k),v] for k,v in {**base['decisions'],**base['delivered'],'held_but_received':base['held_but_received']}.items()])
i=base['investigator'];r=base['recovery']
table('Structured fact checks and pattern suggestions','Check|Count|Denominator|Share',
      [[nm,i[k],i[j],pc(i[k]/i[j])] for nm,k,j in [('Field references agree','matched','citations'),('Timeline agrees','timeline_match','events'),('Delivery agrees','delivery_match','events'),('Unresolved delivery preserved','unresolved_preserved','unresolved_delivery'),('Withheld hypotheses preserved','abstentions_preserved','model_abstained'),('Hypotheses offered','hypotheses','events'),('Correct hypotheses among answers','hypothesis_correct','hypotheses')]])
table('Same 24 records under separate conditions','Check|Observed|Eligible',
      [['Detected changes',r['changes_detected'],24],['False alarms while intact',r['intact_false_alarms'],24],['Recovered from retained copy',r['recovered'],12],['Unavailable with receipt alone',r['missing']['committed_only'],12],['Queued with no acknowledgement',r['queued_without_ack'],24]])
para("The service retained its identity after restart, reconciled a duplicate acknowledgement and detected both replica damage and rollback when the checkpoint was kept independently. The single-host experiment supplies no estimate for independent host failure or a hostile signer.")
pr=base['profile']
table('Original Linux host · Python '+pr['python'],'Scope|Value|Unit',
      [['Computation excluding final signing and export',pr["computation_wall_s"],'s'],['Parent CPU',pr["parent_cpu_s"],'s'],['Parent peak memory',pr["parent_peak_mib"],'MiB'],['Core export',base['core_bytes'],'bytes'],['Clean 24-record audit',pr['clean_audit_ms'],'ms']]+[['Model p95 · '+label(k),v,'µs'] for k,v in pr['model_p95_us'].items()])
note('Inference timings use precomputed features. The 40 ms decision allowance is a simulator setting. Actual end-to-end vehicle latency, human performance and independent-machine reproduction remain unmeasured.')
cite('simulation_reference/summary.json · investigator, recovery, profile and core_bytes')
start('Published comparison points','The tasks, observation units and test conditions differ. These numbers provide context and should never appear in a shared ranked leaderboard. Source links require internet access.')
table('What an external reviewer can compare','Paper|Reported result|Reason for caution',
      [['MIRAGE','F1 0.922, TPR 88.3%, FPR 0.9%','Emergency brake lights, separate evaluation'],
       ['ETRHM','AUC 0.953, 8.1 ms response','Controller measurements with three inputs'],
       ['IntentProv-IoV','Attribution precision 0.89 to 0.72','Adaptive case plus 20% packet loss'],
       ['CARdea','Up to 98% first-stage sensitivity','Two phases, 108 hours of simulated messages'],
       ['Dual-domain IDS','V2X F1 94.94%','Different classes, data and split']])
for a,b in [('Ka et al. · MIRAGE, abstract','https://www.usenix.org/conference/vehiclesec26/presentation/ka'),('Lu et al. · ETRHM, highlights and abstract','https://doi.org/10.1016/j.adhoc.2026.104362'),('Abouelkheir · IntentProv-IoV, section 5.7, table 8','https://doi.org/10.3390/sym18091430'),('Pesé et al. · CARdea, abstract','https://www.usenix.org/conference/vehiclesec26/presentation/pese'),('Dual-domain IDS · abstract','https://doi.org/10.1007/s12083-026-02214-w'),('Hermann et al. · VeReMi NextGen v1','https://zenodo.org/records/19665762'),('GEM-CAN v2 · original archive','https://zenodo.org/records/18283067')]:
    contents.append('<p><a href="'+b+'" target="_blank" rel="noopener noreferrer">'+escape(a)+'</a></p>')
contents.append('</section>')
foot="""</main><script>
const $=id=>document.getElementById(id);
function apply(){
 const t=$('topic').value,s=$('split').value;
 const sections=Array.from(document.querySelectorAll('section'));
 for(const a of sections)a.hidden=t!=='all'&&t!==a.id;
 for(const b of document.querySelectorAll('[data-split]'))b.hidden=s!=='all'&&b.dataset.split!==s;
 $('count').textContent=sections.filter(v=>!v.hidden).length+' of '+sections.length+' topics';
}
$('topic').onchange=()=>{apply();$('filters').scrollIntoView()};
$('split').onchange=()=>{if(!['all','s1','s2','s3','s4'].includes($('topic').value))$('topic').value='s1';apply();$('filters').scrollIntoView()};
$('reset').onclick=()=>{$('topic').value='all';$('split').value='all';apply();window.scrollTo(0,0)};
apply()
</script></body></html>"""
page=header.replace('@@OPTIONS@@',''.join(intro)).replace('@@SPLITS@@',''.join(f'<option value="{k}">{l}</option>' for k,l in parts.items()))+''.join(contents)+foot
(HERE/'VerdictTrace_Benchmark_Tables.html').write_text(page,encoding='utf-8')
print(len(intro),'topics',page.count('<table>'),'tables')
