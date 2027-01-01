'use strict';
const $=id=>document.getElementById(id), data=JSON.parse($('payload').textContent);
const fmt=v=>Number(v).toLocaleString('en-US',{maximumFractionDigits:2}), pct=v=>(100*v).toFixed(2)+'%';
const esc=v=>String(v??'Unavailable').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const title=v=>v? v.charAt(0).toUpperCase()+v.slice(1).replaceAll('_',' '):'Unavailable';
const opt=(v,t)=>`<option value="${esc(v)}">${esc(t)}</option>`;
const dot=color=>`<i class="key" style="--tone:${color}"></i>`;
const line=(label,text)=>`<div class="line"><span>${esc(label)}</span><b>${esc(text)}</b></div>`;
function table(head, rows, highlight=false) {
 return `<table><thead><tr>${head.map(h=>`<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${highlight && i===2?'guard':''}">${r.map((cell,j)=>`<td data-field="${esc(head[j])}">${cell}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}
const names={fixed:'Receiver only',sender:'Sender check',guard:'Copy guard'}, colors={fixed:'#63778d',sender:'#00887d',guard:'#2652df'};
const label=p=>dot(colors[p])+names[p], topic={A:'Receiver',B:'Layer observations',C:'Fleet reports'};
const conditions={
 copy:['Copied reading','What happens when the sender repeats the delivered reading with a little added noise?','Copies hide discrepancies','The guard recovers many missed alerts, but the receiver alone has a higher F1 score.'],
 ordinary:['Separate reading','The sender provides a separate measurement before a simulated communication change. Both readings can still reflect a sensor fault.','A second reading helps','The new check matches the earlier sender rule. An extra observation is essential to achieving this result.'],
 bias:['Shared bias','Both measurements share a bias but have independent noise. Their rapid fluctuations can look unrelated.','Separate noise can hide a shared error','The receiver alone is more reliable here. A sensor check can point to the wrong cause, so it always stays open for review.'],
 blend:['Half copy','The new reading combines equal parts of the sender and delivered measurements. This is a sensitivity test.','A small gain has a cost','More suspicious windows are flagged, but so are many ordinary windows.'],
 shifted:['Changed driving','Different acceleration patterns, more noise, longer delays and more missing readings test how the rule transfers.','Motion can resemble a copy','The guard adds false flags without improving recall under these driving conditions.'],
 shifted_copy:['Copy + changed driving','The sender repeats the delivered measurement under noisier driving conditions.','More detections, more false flags','The guard and the receiver alone have similar F1. Their false flags and missed cases differ.'],
 smooth:['Smooth onset','The change grows along a smooth curve on shifted drives. This onset profile was absent from training.','A new onset tests transfer','The earlier sender rule has a slightly higher F1 score. The guard can mistake aligned motion for duplication.'],
 dropout:['Extra radio loss','The simulator removes V2X for a random 20% of shifted windows. Incomplete pairs stay unresolved.','Missing data limits coverage','An incomplete window goes to a human. Unresolved suspicious windows still count as misses.']
};
const sampleGroups=new Set(data.cases.map(r=>r.condition));
const notes={f1:'F1 balances precision and recall. Unresolved suspicious windows count as misses.',recall:'Share of suspicious windows flagged. Unknown positives count as misses.',precision:'Share of flagged windows labelled suspicious in this 40% positive experiment.',coverage:'Share of windows with a definite decision. Higher coverage alone does not mean fewer errors.',false_flag_rate:'Share of benign windows wrongly flagged. Lower is better.',review_rate:'Share flagged or left unresolved for a person to review.'};
function page(id){
 for(const b of document.querySelectorAll('[data-page]')){
   $(b.dataset.page).hidden=b.dataset.page!==id;
   if(b.dataset.page===id)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
 }
 window.scrollTo(0,0);
}
for(const b of document.querySelectorAll('[data-page]'))b.onclick=()=>page(b.dataset.page);
$('group').innerHTML=Object.keys(conditions).map(k=>opt(k,conditions[k][0])).join('');
$('scene').innerHTML=opt('all','All conditions')+Object.keys(conditions).filter(k=>sampleGroups.has(k)).map(k=>opt(k,conditions[k][0])).join('');
function drawStudy(){
 const g=$('group').value, metric=$('metric').value, [,description,heading,detail]=conditions[g];
 const rows=data.overall.filter(r=>r.condition===g), [,baseline,guard]=rows;
 $('conditionText').textContent=description;
 $('bars').innerHTML=rows.map(r=>`<div class="bar"><span>${names[r.policy]}</span><div class="rail"><div class="fill" style="--tone:${colors[r.policy]};width:${pct(r[metric])}"></div></div><b>${pct(r[metric])}</b></div>`).join('');
 $('metricNote').textContent=notes[metric];
 const extra=guard.tp-baseline.tp, falseExtra=guard.fp-baseline.fp, hasCases=sampleGroups.has(g);
 $('finding').innerHTML=`<div class="eyebrow">Guard vs. sender check</div><h2>${heading}</h2><p>${detail}</p><p><b>${fmt(extra)} additional detections · ${fmt(falseExtra)} extra false flags</b></p><button id="inspect">${hasCases?'Inspect a signed case':'Explore the signed sample'} →</button>`;
 $('inspect').onclick=()=>openCases(hasCases?g:'all',g==='copy'?'changed':g==='bias'?'lead':'any');
 $('table').innerHTML=table(['Policy','Detected','Missed','False flags','Unresolved','Suspicious held','False holds','For review'],rows.map(r=>[label(r.policy),...['tp','missed','fp','unknown','positive_blocked','benign_blocked'].map(k=>fmt(r[k])),pct(r.review_rate)]),true);
 $('rare').innerHTML=table(['Policy','True flags','False flags','For review','Precision'],data.rates.filter(r=>r.condition===g&&+r.positive_fraction===+$('rate').value).map(r=>[label(r.policy),fmt(r.true_per_10000),fmt(r.false_per_10000),fmt(r.review_per_10000),pct(r.precision)]),true);
 $('leads').innerHTML=`<div class="display">${guard.fault_leads} / ${guard.sensor_leads}</div><p>Sensor checks that matched a labelled fault. The rule also suggested a sensor check for ${guard.suspicious_leads} suspicious ${+guard.suspicious_leads===1?"window":"windows"}.</p><p class="sub">Every sensor check stays open for review. A shared bias can look like a fault.</p>`;
 const interval=data.intervals[g].recall;
 $('leads').innerHTML+=`<p class="sub reason"><strong>Change in recall</strong> &nbsp;${(100*interval.difference).toFixed(2)} points vs. sender. The 95% drive bootstrap interval is ${(100*interval.lo).toFixed(2)} to ${(100*interval.hi).toFixed(2)} points.</p>`;
}
for(const id of ['group','metric','rate'])$(id).onchange=drawStudy;
$('export').onclick=()=>{
 const fields=Object.keys(data.overall[0]);
 const csv=[fields.join(','),...data.overall.map(r=>fields.map(k=>r[k]).join(','))].join('\n')+'\n';
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download='VerdictTrace-all-conditions.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
};
const filters={
 any:()=>true,changed:r=>r.assessment.reason==='possible_copy',lead:r=>r.assessment.reason==='sensor_check',unknown:r=>r.assessment.verdict==='unknown',
 dispute:r=>r.fleet.status==='corroborated'&&r.fleet.verdict!==r.assessment.verdict,corrected:r=>r.review?.overridden
};
const reasons={
 possible_copy:'The sender and receiver fluctuate together. The guard uses the local score to flag this window for review.',
 sensor_check:'The CAN motion estimate disagrees with speed change even though the two readings agree. Check the sensor and a possible shared bias. The cause remains unresolved.',
 measurement_gap:'The sender difference or the fallback motion residual exceeded its calibrated limit.',
 incomplete_pair:'The signals did not form a complete, matched CAN and V2X pair before the deadline.',
 below_cutoff:'The pair passed the conservative clearance check.',
 unresolved:'The available observations support neither a clear alert nor a benign decision.'
};
let list=[],position=0,layer='can';
function openCases(scene,filter){
 $('scene').value=scene;$('filter').value=filter;refresh();page('case');
}
function refresh(){
 const group=$('scene').value,pool=data.cases.filter(r=>group==='all'||r.condition===group);
 for(const option of $('filter').options)option.disabled=!pool.some(filters[option.value]);
 if($('filter').selectedOptions[0]?.disabled||!$('filter').value)$('filter').value='any';
 list=pool.filter(filters[$('filter').value]);
 $('event').innerHTML=list.map((c,i)=>opt(i,`#${c.seq}  ·  ${title(c.assessment.verdict)}  ·  Seed ${c.seed}`)).join('');
 showEvent(0);
}
$('scene').onchange=refresh;$('filter').onchange=refresh;
$('event').onchange=()=>showEvent(+$('event').value);
$('back').onclick=()=>showEvent((position+list.length-1)%list.length);
$('next').onclick=()=>showEvent((position+1)%list.length);
function plot(points) {
 if(!points.length)return '<p class="note">No matched samples for this layer by the decision deadline.</p>';
 const max=Math.max(1,Math.ceil(Math.max(...points.flatMap(t=>[Math.abs(t[1]),Math.abs(t[2])]))));
 const y=v=>107-v*82/max, x=t=>46+t/6000*545;
 let svg='<svg role="img" aria-label="Matched acceleration measurements over six seconds" class="trace" viewBox="0 0 610 223">';
 for(let j=-2;j<=2;j++){
  const v=max*j/2;
  svg+=`<line x1="44" x2="593" y1="${y(v)}" y2="${y(v)}" stroke="${j===0?'#a7b5c7':'#e1e8f1'}"/><text x="35" text-anchor="end" y="${y(v)+4}">${v}</text>`;
 }
 for(let j=0;j<=6;j++)svg+=`<text x="${x(j*1000)}" text-anchor="middle" y="214">${j}s</text>`;
 for(const i of [1,2]){
  const stroke=i===1?'#2652df':'#00887d';
  const d=points.map(([t,...vals],j)=>(j&&t-points[j-1][0]<=450?'L':'M')+x(t)+' '+y(vals[i-1])).join(' ');
  svg+=`<path fill="none" stroke="${stroke}" stroke-width="2.25" stroke-linejoin="round" d="${d}"/>`;
  for(const a of points)svg+=`<circle cx="${x(a[0])}" cy="${y(a[i])}" r="1.95" fill="${stroke}"><title>${a[0]} ms · ${a[i]} m/s²</title></circle>`;
 }
 return svg+'</svg>';
}
function showEvent(i){
 position=i;$('event').value=i;$('position').textContent=(i+1)+' of '+list.length;
 const c=list[i],a=c.assessment,f=c.fleet,review=c.review;
 layer=(c.evidence.v2x.warning&&c.signals.v2x>.5&&!(c.evidence.can.warning&&c.signals.can>.5))||!c.traces.can.length?'v2x':'can';
 const obs=`<article class="panel">
 <div class="spread"><h2>Acceleration · m/s²</h2><select id="layer" aria-label="Measurement layer">${opt('can','CAN')+opt('v2x','V2X')}</select></div>
 <div class="legend"><span>${dot('#2652df')}Delivered reading</span><span>${dot('#00887d')}Sender reading</span></div>
 <div id="chart"></div><div id="screen" class="sub"></div>
 </article>`;
 const outcome=`<article class="panel"><div class="spread"><h2>Local decision</h2><span class="tag">${title(a.verdict)}</span></div>
 <p>${reasons[a.reason]}</p>
 ${Object.keys(names).map(p=>line(names[p],title(c.verdicts[p]))).join('')}
 <div class="reveal"><button id="answer" class="lite" aria-expanded="false">Reveal simulator label</button><p id="truth" hidden></p></div>
 </article>`;
 const fleet=`<article class="panel"><h2>Fleet corroboration</h2>
 ${line('Quorum',f.independent+' source groups · 3 needed')+line('Result',title(f.verdict||f.status))+line('Reason',title(f.reason))}
 <p class="sub">Scripted vote controls use simulated identities. Their vote cannot change the local decision. A majority can share an error.</p></article>`;
 const receiver=`<article class="panel"><h2>Simulated receiver</h2>${line('Delivery requested','Allow')+line('Observer record',title(c.received))+line('With hypothetical holds',title(c.shadow))}
 <p class="sub">The second outcome is a separate comparison. A missing observation cannot establish that a notification was withheld.</p></article>`;
 const proof=`<article class="panel"><div class="spread"><h2>GhostTrace receipt</h2><span class="tag">#${c.seq}</span></div>
 <p>Two local signing processes recorded the same event. Their records matched at export, including after a simulated lost acknowledgement.</p>
 <p class="sub">These are snapshots. Verify the files against the detached checkpoint in the kit. Both signing processes ran on one laptop.</p>
 <details class="reason"><summary>Inspect receipt details</summary><p>Case ID<br><code>${esc(c.event_id)}</code></p><p>Record digest<br><code>${esc(c.digest)}</code></p>
 ${['primary','replica'].map((n,k)=>`<p>${title(n)} public key<br><code>${esc(data.anchors[n].key)}</code></p><p>Signature<br><code>${esc(c.signatures[k])}</code></p>`).join('')}</details></article>`;
 let readout='<p>No investigation was requested for this window. Cases requiring review retain their source citations.</p>';
 if(review){
  readout=`<p class="question">${esc(review.question)}</p>
  ${data.model?line('Suggested lookup',topic[review.proposed]):''}
  ${line('Guarded lookup',topic[review.route])}
  ${review.overridden?'<p class="note">The guard corrected this suggestion. A human must confirm the evidence.</p>':''}
  <details class="reason"><summary>Show cited fields</summary>
  ${review.evidence.map(ref=>line(ref.pointer.split('/').slice(2).join(' › '),ref.value)).join('')}
  <p class="sub">Pointers use the zero-based event list after the manifest.</p>
  ${review.evidence.map(ref=>`<code>${esc(ref.pointer)}</code>`).join(' · ')}</details>`;
 }
 $('caseBody').innerHTML=`<div class="grid">${obs}${outcome}</div><div class="pair section">${fleet}${receiver}</div>
 <div class="pair section">${proof}<article class="panel"><h2>${data.model?'AI investigation':'Rule-based review'}</h2>${readout}</article></div>`;
 function draw(){
  const m=c.evidence[layer],v=c.signals[layer];
  $('chart').innerHTML=plot(c.traces[layer]);
  $('screen').textContent=`${conditions[c.condition][0]} · ${c.traces[layer].length} paired samples · Receiver score ${v===null?'unavailable':v.toFixed(3)} · Correlation ${m.rho===null?'unavailable':m.rho.toFixed(3)} · ${m.warning===null?'Insufficient data':m.warning?'Copy warning':'No copy warning'}`;
 }
 $('layer').value=layer;$('layer').onchange=()=>{layer=$('layer').value;draw()};draw();
 $('answer').onclick=()=>{
  const t=$('truth');t.hidden=!t.hidden;
  $('answer').textContent=t.hidden?'Reveal simulator label':'Hide simulator label';
  $('answer').setAttribute('aria-expanded',String(!t.hidden));
  t.textContent=title(c.cause)+' · '+(c.positive?'Suspicious pattern':'Benign pattern')+'. Intent remains unresolved.';
 };
}
function aiPage(){
 const s=data.stats;
 $('aiBody').innerHTML=`<p class="intro">${fmt(s.cases)} review cases from a fixed sample of 500 simulated events. ${fmt(s.required)} had a required evidence lookup. The remaining ${s.cases-s.required} are excluded from routing agreement.</p>`;
 if(data.model){
  $('aiBody').innerHTML+=`<div class="grid"><article class="panel">
  <h2>Agreement before the guard</h2>
  <p class="sub">Both prompts received observations from the same signed cases.</p>
  <div class="scroll">${table(['Evidence','Required','Original','Revised'],['A','B','C'].map(k=>[topic[k],s[k+'_required'],s[k+'_original'],s[k+'_proposed']]).concat([['Overall',s.required,s.original,s.proposed]]))}</div>
  <div class="sub"><strong>Counting each input pattern once</strong> changes the picture. The original prompt matched the rule for ${s.patterns_original} of ${s.patterns} distinct inputs. The revised prompt matched ${s.patterns_proposed} of ${s.patterns}. Case frequencies affect the overall score.</div></article>
  <article class="feature panel"><div class="eyebrow">Revised prompt</div>
  <h2>${pct(s.proposed/s.required)} agreement</h2>
  <p>The original prompt reached ${pct(s.original/s.required)}. The guard corrected ${s.overrides} suggestions before selecting the evidence for review.</p>
  <button id="errors">Inspect corrections →</button></article></div>`;
 }else $('aiBody').innerHTML+='<article class="panel"><h2>Rule-based run</h2><p>The model was disabled. There are no model suggestions to score. The guard chose the evidence source and used a fixed question.</p></article>';
 $('aiBody').innerHTML+=`<div class="pair section"><article class="panel"><h2>How a review works</h2>
 <p>The verifier checks both local copies before any lookup. Missing delivery evidence takes priority, then unresolved layer readings, then absent or conflicting peer votes.</p>
 <p>${data.model?'The revised prompt names the issues in each record. It skips missing votes after a local abstention. The model then selects a question from a fixed list.':'Questions are taken from a fixed list.'}</p>
 <p class="sub">The analyst retains the decision. No model can edit a signed record or control a vehicle through this workflow.</p></article>
 <article class="panel"><h2>Verification at export</h2>
 ${line('Signed records per copy',data.anchors.primary.count)+line('Checked lookup fields',fmt(s.verified_fields))+line('Model',data.model||'Disabled')}
 <p class="sub">Each local copy contains a manifest and 500 events. The replay verifies the recorded suggestions, wording and field references. It does not repeat inference.</p>
 </article></div>`;
 if($('errors')){
  $('errors').disabled=!s.overrides;
  $('errors').onclick=()=>openCases('all','corrected');
 }
}
drawStudy();refresh();aiPage();page('study');
