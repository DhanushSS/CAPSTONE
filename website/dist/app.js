'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const shapes={
  pulse:'<path d="M1 12h5l3.4-9L14 21l3.1-9H23"/>',
  bars:'<path d="M4 4v16h16M9 15v-4m5 4V5m5 10V8"/>',
  layers:'<path d="m2 7 10-5 10 5-10 5L2 7Zm0 5 10 5 10-5M2 17l10 5 10-5"/>',
  shield:'<path d="M12 2 3.5 5v6c0 5.3 3.9 9.1 8.5 11 4.6-1.9 8.5-5.7 8.5-11V5zM8.5 11.5l2.4 2.4 4.7-4.8"/>',
  file:'<path d="M5 2h9l5 5v15H5zM14 2v6h5M8 12h8m-8 4h5"/>',
  fileCheck:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 14l2.5 2.5 5-5"/>',
  scan:'<path d="M3 8V4a1 1 0 0 1 1-1h4m8 0h4a1 1 0 0 1 1 1v4M3 16v4a1 1 0 0 0 1 1h4m8 0h4a1 1 0 0 0 1-1v-4M3 12h18M7 9V8m10 1V8M7 16v-1m10 1v-1"/>',
  menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
  close:'<path d="M5 5l14 14M5 19 19 5"/>',
  compare:'<rect x="2.5" y="4" width="7" height="16" rx="1.5"/><rect x="14.5" y="4" width="7" height="16" rx="1.5"/>',
  left:'<path d="m15 6-6 6 6 6"/>',right:'<path d="m9 6 6 6-6 6"/>',
  download:'<path d="M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5"/>',
  search:'<circle cx="10.5" cy="10.5" r="7.3"/><path d="m16 16 5.5 5.5"/>',
  book:'<path d="M12 6Q8 3 2 4.5v14Q8 17 12 20q4-3 10-1.5v-14Q16 3 12 6v14"/>',
  github:'<path stroke="none" fill="currentColor" d="M12 .7a11.6 11.6 0 0 0-3.67 22.6c.58.1.8-.25.8-.56v-2.16c-3.22.7-3.9-1.37-3.9-1.37-.53-1.35-1.3-1.7-1.3-1.7-1.06-.72.07-.7.07-.7 1.17.08 1.78 1.19 1.78 1.19 1.03 1.77 2.72 1.26 3.38.96.1-.74.4-1.26.74-1.55-2.57-.29-5.28-1.29-5.28-5.74 0-1.27.45-2.3 1.2-3.12-.12-.29-.52-1.48.11-3.08 0 0 .98-.31 3.2 1.19a11.1 11.1 0 0 1 5.8 0c2.22-1.5 3.2-1.19 3.2-1.19.63 1.6.23 2.79.11 3.08.75.82 1.2 1.85 1.2 3.12 0 4.46-2.72 5.44-5.3 5.73.41.36.78 1.07.78 2.16v3.18c0 .31.21.67.8.56A11.6 11.6 0 0 0 12 .7z"/>'
};
const icon=n=>`<svg aria-hidden="true" class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">${shapes[n]}</svg>`;
$$('i[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));
const esc=x=>String(x??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const num=x=>Number(x).toLocaleString('en-US',{maximumFractionDigits:2});
const pct=x=>(Number(x)*100).toFixed(2)+'%';
const fmt=(x,p=2)=>x==null?'—':Number(x).toFixed(p);
const label=x=>x?x[0].toUpperCase()+x.slice(1).replaceAll('_',' '):'Unavailable';
const opt=(v,l)=>`<option value="${esc(v)}">${esc(l)}</option>`;
const options=items=>Object.entries(items).map(([k,v])=>opt(k,v)).join('');
const table=(heads,rows,caption)=>`<div class="tablewrap" tabindex="0" role="region" aria-label="${esc(caption)}"><table aria-label="${esc(caption)}"><thead><tr>${heads.map(x=>`<th scope="col">${x}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const menu=$('#menu');
function mobile(open){
  menu.classList.toggle('shown',open);
  $('#toggleNav').setAttribute('aria-expanded',String(open));
  $('#toggleNav').innerHTML=icon(open?'close':'menu');
}
$('#toggleNav').onclick=()=>mobile(!menu.classList.contains('shown'));
document.addEventListener('click',e=>{if(!e.composedPath().includes($('#toggleNav')) && menu.classList.contains('shown'))mobile(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.classList.contains('shown')){mobile(false);$('#toggleNav').focus()}});
function sections(){
  const links=$$('#menu a');
  const active=links.filter(a=>$(a.hash).getBoundingClientRect().top<=window.innerHeight*.32).at(-1)||links[0];
  if (!active.hasAttribute('aria-current')){
    links.forEach(a=>a.removeAttribute('aria-current'));
    active.setAttribute('aria-current','location');
  }
}
window.addEventListener('scroll',sections,{passive:true});
window.addEventListener('resize',sections);
sections();
function jump(id){if(location.hash!==id) history.pushState(null,'',id); $(id).scrollIntoView({block:'start'})}
const cond={copy:'Copied reading',ordinary:'Separate reading',blend:'Half copy',shifted:'Changed driving',shifted_copy:'Copy + changed driving',dropout:'Extra radio loss',smooth:'Smooth onset',bias:'Shared bias'};
const metrics={f1:['F1 score','F1 balances precision and recall. Higher scores mean better detection of suspicious patterns.'],precision:['Precision','Of all flagged windows, the fraction the simulator labeled suspicious.'],recall:['Recall','The fraction of 1,200 suspicious windows flagged. Unresolved suspicious windows count as misses.'],false_flag_rate:['False flag rate','The fraction of 1,800 benign windows flagged as suspicious. Lower is better.'],coverage:['Coverage','The fraction of windows with a benign or suspicious verdict. The rest remain unresolved.'],review_rate:['Review rate','The fraction sent for review, including unresolved cases.'],positive_blocked:['Suspicious holds','Suspicious messages stopped in the separate simulated hold comparison. The main demo requests delivery.'],benign_blocked:['Benign holds','Benign messages stopped in the separate hold comparison. Lower is better.']};
const policies={fixed:'Receiver only',sender:'Sender check',guard:'With copy check'};
const colors={fixed:'var(--ink)',sender:'var(--orange)',guard:'var(--cobalt)'};
const insight={
 copy:['The copy check recovers 906 detections','The copy check caught 906 more suspicious windows than the sender check alone. False flags rose from 7 to 218.'],
 ordinary:['A separate reading cuts false alarms','Both sender rules flagged 13 benign windows, down from 253 for the receiver. They also missed 27 more suspicious windows.'],
 blend:['Half copies are harder to distinguish','The copy check caught 117 more suspicious windows and added 148 false flags. These changes nearly cancel out in the F1 score.'],
 shifted:['Driving changes add false flags','Both sender rules found 1,098 suspicious windows. The copy check raised the number of benign windows flagged from 66 to 81.'],
 shifted_copy:['The copy check recovers 940 detections','The sender check flagged 132 suspicious windows. Adding the copy check raised this to 1,072, with 313 false flags. The receiver alone flagged 395 benign windows.'],
 dropout:['Radio loss leaves gaps','The sender and copy checks each found 866 of 1,200 suspicious windows. The copy check added 15 false flags without recovering additional detections.'],
 smooth:['A gradual change tests the same rules','The sender and copy checks each detected 1,101 suspicious windows. The sender check had 16 fewer false flags.'],
 bias:['A shared error can look convincing','Separate noise can hide the same underlying bias. The copy check flagged just 175 of 1,200 suspicious windows. The receiver alone caught 1,128.']
};
const metric=$('#metric'),condition=$('#condition');
condition.innerHTML=options(cond);
metric.innerHTML=Object.entries(metrics).map(([id,[name]])=>opt(id,name)).join('');
let rate='0.01';
const rowsFor=c=>VT.overall.filter(x=>x.condition===c);
function projection(){
  $('#projTitle').textContent=cond[condition.value]+' · assumed prevalence';
  $('#projected').innerHTML=table(['Rule','True flags','False flags','Reviews','Precision'],VT.rates.filter(r=>r.condition===condition.value&&r.positive_fraction===rate).map(x=>[policies[x.policy],num(x.true_per_10000),num(x.false_per_10000),num(x.review_per_10000),pct(x.precision)]),'Projected flags per 10,000 windows');
  $$('[data-rate]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.rate===rate));
}
$$('[data-rate]').forEach(b=>b.onclick=()=>{rate=b.dataset.rate;projection()});
const sampled=['copy','ordinary','shifted','smooth','bias'];
function paint(){
  const k=metric.value,c=condition.value,rows=rowsFor(c),[name,help]=metrics[k], count=k.endsWith('_blocked');
  const max=count?(k==='positive_blocked'?1200:1800):1;
  const chart=$('#chart');
  const names={copy:'Copied',ordinary:'Separate',blend:'Half copy',shifted:'Driving shift',shifted_copy:'Copy + shift',dropout:'Radio loss',smooth:'Gradual',bias:'Shared bias'};
  const format=a=>count?num(a):pct(a);
  const columns=Object.entries(names).map(([key,v])=>{
    const results=rowsFor(key);
    const title=cond[key]+'. '+results.map(r=>policies[r.policy]+' '+format(r[k])).join(', ');
    return `<button type="button" class="col" data-col="${key}" aria-label="${title}" aria-pressed="${c===key}" title="${title}"><span class="bars">${results.map(r=>`<span style="--amt:${r[k]/max};--tone:${colors[r.policy]}"></span>`).join('')}</span><span class="shortName">${v}</span></button>`;
  }).join('');
  if(chart.dataset.metric!==k){
    chart.dataset.metric=k;
    chart.innerHTML=`<div class="chartkey">${rows.map(r=>`<span style="--tone:${colors[r.policy]}">${policies[r.policy]}</span>`).join('')}</div>
    <div class="plotbox"><div class="guides" aria-hidden="true">${[1,.75,.5,.25,0].map(n=>`<span><b>${count?num(max*n):100*n+'%'}</b></span>`).join('')}</div>
    <div class="columns" role="group" aria-label="${name} by condition">${columns}</div></div><p class="note">${help}</p>`;
    $$('[data-col]').forEach(b=>b.onclick=()=>{condition.value=b.dataset.col;paint()});
  } else $$('[data-col]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.col===c)));
  $('#countsTitle').textContent=cond[c]+' · 1,200 suspicious windows and 1,800 benign windows.';
  $('#countRows').innerHTML=table(['Rule','Detections','Misses','False flags','Unresolved','Suspicious holds','Benign holds'],rows.map(r=>[policies[r.policy],num(r.tp),num(+r.positives-r.tp),num(r.fp),num(r.unknown),num(r.positive_blocked),num(r.benign_blocked)]),'Detection and hypothetical hold counts');
  const story=insight[c][1];
  $('#finding').innerHTML=`<div class="line condition-name"><h3>${cond[c]}</h3><span class="note">${name}</span></div>
  <div class="scorelist">${rows.map(r=>`<div class="measure" style="--tone:${colors[r.policy]}"><span>${policies[r.policy]}</span><strong>${format(r[k])}</strong></div>`).join('')}</div>
  <p>${story}</p>`+(sampled.includes(c)?`<button class="link" id="seeCases">Inspect signed cases</button>`:`<a class="link" href="research/VerdictTrace_Single_Causes.csv" download>Download counts by cause</a>`);

  if($('#seeCases'))$('#seeCases').onclick=()=>chooseGroup(c,c==='copy'?5:c==='bias'?83:null);
  const delta=obj=>[obj.lo,obj.hi].map(x=>(x>0?'+':'')+(x*100).toFixed(2)).join(' to ');
  $('#matrix').innerHTML=`<p>Each row shows F1 for all three rules. The last two columns show the change from sender check to copy check in percentage points. We resampled paired drives within each seed to calculate the 95% intervals.</p>`+
    table(['Condition','Receiver only','Sender check','With copy check','Recall change','False flag rate change'],Object.entries(cond).map(([code,n])=>[`<button data-select="${code}">${n}</button>`,...rowsFor(code).map(r=>pct(r.f1)),delta(VT.intervals[code].recall),delta(VT.intervals[code].false_flag_rate)]),'All benchmark conditions and paired differences')+`<a href="research/VerdictTrace_Single_Benchmarks.csv" download>Download all 24 results</a>`;
  $$('[data-select]').forEach(b=>{
    if(b.dataset.select===c)b.closest('tr').classList.add('active-row');
    b.onclick=()=>{condition.value=b.dataset.select;paint();jump('#benchmarks')};
  });
  projection();
}
metric.onchange=condition.onchange=paint;
paint();
const st=VT.stats;
$('#routing').innerHTML=`<h3>Correct first lookups</h3><div class="legend"><span class="swatch initial">Original prompt</span><span class="swatch revised">Revised prompt</span></div>`+
  [['Receiver','A_'],['Layer signals','B_'],['Fleet reports','C_'],['Overall','']].map(([title,pre])=>{
    const total=st[pre+'required'];
    return `<div class="airow"><strong>${title}</strong><div>${['original','proposed'].map((ver,i)=>{
      const n=st[pre+ver],val=pre?n+' / '+total:pct(n/total);
      return `<div class="airate" aria-label="${i?'Revised':'Original'} · ${val}"><div class="track" style="--tone:${i?'var(--cobalt)':'var(--ink)'}"><span style="width:${100*n/total}%"></span></div><span>${val}</span></div>`;
    }).join('')}</div></div>`;
  }).join('');
$('#downloads').innerHTML=[['Benchmark results','VerdictTrace_Single_Benchmarks.csv'],['Results by cause','VerdictTrace_Single_Causes.csv'],['Results by seed','by_seed.csv'],['Bootstrap intervals','intervals.json'],['Verification checkpoint','VerdictTrace_Single_Checkpoint.json'],['Study protocol','protocol.md'],['File checksums','checksums.txt']].map(([title,f])=>`<a class="download" href="research/${f}" download><span>${title}</span><span class="note">${f.split('.').pop().toUpperCase()} <i>${icon('download')}</i></span></a>`).join('');


const getJSON=async name=>{
  const r=await fetch('research/'+name+'.json');
  if(!r.ok)throw Error('Unavailable '+name);
  return r.json();
};
const reason={
  possible_copy:['Possible copy','The readings fluctuate together and the receiver sees a discrepancy. A copy warning cannot establish intent.'],
  sensor_check:['Check the sensor','Upstream and delivered readings agree, but motion looks inconsistent. The cause remains open.'],
  measurement_gap:['Measurement gap','The readings or motion estimates disagree enough to trigger review. Inspect both layers before assigning a cause.'],
  incomplete_pair:['Incomplete pair','A missing or mismatched observation prevents a decision. An outage alone cannot establish tampering.'],
  below_cutoff:['Below threshold','The observed discrepancy stays below the alert threshold for this window.'],
  unresolved:['Unresolved evidence','The available observations leave more than one explanation open. Further review is necessary.']
};
const causes={unrelated_actor:'Unrelated vehicle',sensor_fault:'Sensor fault',sensor_drift:'Sensor drift',nominal:'Normal operation',v2x_shift:'V2X shift',lookalike_shift:'Lookalike shift',dual_shift:'Dual-layer shift',radio_outage:'Radio outage',can_shift:'CAN shift',benign_update:'Benign update'};
const routes={A:'Receiver',B:'Layer observations',C:'Fleet reports'};
const filter=$('#filter'),choice=$('#caseChoice'),caseBody=$('#caseBody');
let cases=[],subset=[],selected,layer='can', casesReady;
const groups={all:'All signed cases',...Object.fromEntries(sampled.map(k=>[k,cond[k]])),correct:'AI corrections',alert:'Suspicious verdicts',unknown:'Unresolved verdicts',copies:'Copy warnings',leads:'Sensor checks',false:'False flags'};
function chooseGroup(k='all',seq,focus=true){
  if(!cases.length)return casesReady.then(ok=>ok?chooseGroup(k,seq,focus):jump('#cases'));
  filter.value=k;
  subset=cases.filter(c=>k==='all'||k===c.condition||(k==='correct'&&c.review?.overridden)||(k==='alert'&&c.assessment.verdict==='suspicious')||(k==='unknown'&&c.assessment.verdict==='unknown')||(k==='copies'&&c.assessment.reason==='possible_copy')||(k==='leads'&&c.assessment.reason==='sensor_check')||(k==='false'&&!c.positive&&c.assessment.verdict==='suspicious'));
  choice.innerHTML=subset.map(c=>opt(c.seq,'Receipt #'+c.seq)).join('');
  choice.value=subset.find(c=>c.seq===seq)?.seq||subset[0].seq;
  renderCase();
  if(focus)jump('#cases');
}
function draw(){
  const wave=$('#wave');
  if(!wave || !selected)return;
  const points=selected.traces[layer],e=selected.evidence[layer];
  $('#layerStats').innerHTML=[['Receiver score',fmt(selected.signals[layer],3)],['Correlation',fmt(e.rho,3)],['Matched triples',e.triples]].map(([title,value])=>`<div><span class="note">${title}</span><strong>${value}</strong></div>`).join('');
  $('#traceInfo').textContent=e.warning===null?'Insufficient data for the copy check.':e.warning?'The fluctuations meet the copy warning threshold.':'The fluctuations fall below the copy warning threshold.';
  if(!points.length){wave.innerHTML='<p class="nodata">No paired readings on this layer. Switch layers to inspect the other signal.</p>';return}
  const w=Math.max(wave.clientWidth,210),h=wave.clientHeight,left=34,right=w-14,bottom=h-26,top=14;
  const bound=Math.max(2,Math.ceil(Math.max(...points.flatMap(t=>t.slice(1).map(Math.abs)))/2)*2);
  const X=x=>left+(x/6000)*(right-left),Y=y=>top+(1-y/bound)*(bottom-top)/2;
  const tx=(x,y,t,anchor='middle')=>`<text x="${x}" y="${y}" text-anchor="${anchor}">${t}</text>`;
  let svg=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${layer.toUpperCase()} acceleration for the delivered and upstream readings in metres per second squared over six seconds">`;
  for(let i=-2;i<=2;i++){
    const v=i*bound/2;
    svg+=`<path d="M${left} ${Y(v)} H${right}" stroke="${v?'#e1e4ea':'#949db0'}"/>`+tx(left-8,Y(v)+4,v,'end');
  }
  for(let i=0;i<=6;i+=w<400?2:1)svg+=tx(X(i*1000),h-3,i+'s');
  for(const idx of [1,2]){
    const pts=points.map(t=>X(t[0]).toFixed(2)+','+Y(t[idx]).toFixed(2)).join(' ');
    svg+=`<polyline stroke="${idx===1?'#2449e9':'#df4b20'}" stroke-width="2.1" stroke-linejoin="round" fill="none" points="${pts}" ${idx===2?'stroke-dasharray="6 5"':''}/>`;
    svg+=points.map(t=>`<circle cx="${X(t[0])}" cy="${Y(t[idx])}" r="1.65" fill="${idx===1?'#2449e9':'#df4b20'}"><title>${t[0]} ms · ${t[idx]} m/s²</title></circle>`).join('');
  }
  wave.innerHTML=svg+'</svg>';
}
const watch=new ResizeObserver(draw);
const pairs=items=>'<dl>'+items.map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')+'</dl>';
function routingDetail(c){
  const r=c.review;
  if(!r)return '<p>The recorded run required no AI review for this case.</p>';
  return pairs([['Original suggestion',routes[r.original]],['Revised suggestion',routes[r.proposed]],['Required source',routes[r.required]||'Optional'],['Final lookup',routes[r.route]],['Rule correction',r.overridden?'Yes':'No']])+`<h3>${esc(r.question)}</h3><p>These are the fields returned to the read-only reviewer.</p>${table(['Evidence pointer','Recorded value'],r.evidence.map(v=>[esc(v.pointer),esc(JSON.stringify(v.value))]),'Evidence returned for this lookup')}`;
}
function renderCase(){
  watch.disconnect();
  const c=selected=subset[choice.selectedIndex],a=c.assessment;
  $('#prev').disabled=choice.selectedIndex===0;
  $('#next').disabled=choice.selectedIndex===subset.length-1;
  $('#caseCount').textContent=(choice.selectedIndex+1)+' of '+subset.length;
  const [title,detail]=reason[a.reason];
  caseBody.innerHTML=`<div class="inspection">
    <div class="trace"><div class="line"><h3>${cond[c.condition]} · #${c.seq}</h3><div class="seg" role="group" aria-label="Signal layer">${['can','v2x'].map(l=>`<button data-layer="${l}" aria-pressed="${layer===l}">${l.toUpperCase()}</button>`).join('')}</div></div>
      <p class="note">Acceleration (m/s²) · Seed ${c.seed}</p>
      <div id="wave"></div>
      <div class="legend"><span class="swatch">Delivered reading</span><span class="swatch">Upstream reading</span></div>
      <div id="layerStats" class="stats"></div><p class="note" id="traceInfo"></p>
    </div>
    <div class="decision">
      <div class="kicker">Copy check verdict</div>
      <h3 class="${a.verdict}">${a.verdict==='unknown'?'Unresolved':label(a.verdict)}</h3>
      <p><strong>${title}.</strong> ${detail}</p>
      ${pairs([['Receiver only',label(c.verdicts.fixed)],['Sender check',label(c.verdicts.sender)],['Fleet check',c.fleet.status==='local_only'?'Local only':label(c.fleet.verdict)+' majority'],['Source groups',c.fleet.independent],['Simulated delivery',label(c.received)],['With a hypothetical hold',label(c.shadow)]])}
      <button class="button small" id="reveal" aria-controls="truth" aria-expanded="false">Reveal simulator label</button><div id="truth" hidden><strong>${causes[c.cause]}</strong><p>${c.positive?'Suspicious':'Benign'} window. ${a.verdict==='unknown'?'The detector left this case unresolved.':(a.verdict==='suspicious')===c.positive?'The verdict matches the simulator label.':c.positive?'The detector missed this change.':'The detector raised a false alarm.'}</p></div>
    </div>
  </div>
  <div class="ledger"><details class="fold" id="evidence">
    <summary>GhostTrace evidence and signatures</summary>
    <p>Receipt #${c.seq} has two local witnesses. Verify the event digest, both Ed25519 signatures and the linked receipt chains against the checkpoints bundled with this study.</p>
    <div class="note">Event ID</div><div class="digest">${esc(c.event_id)}</div>
    <div class="note">SHA-256 digest</div><div class="digest">${esc(c.digest)}</div>
    <div class="proofActions"><button class="button small" id="verify">${icon('shield')}Verify evidence</button><a href="research/receipts.json" download>Download ledger</a></div>
    <div id="verifyStatus" role="status"></div>
    <p class="note">The check covers the signed event, including its verdict and delivery. The displayed traces, simulator labels and AI suggestions are separate study data. Both witnesses ran on one laptop, so a match cannot establish independent custody.</p>
  </details></div>
  <div class="ledger"><details class="fold" id="lookup" ${filter.value==='correct'?'open':''}><summary>AI lookup and reviewed fields</summary>${routingDetail(c)}</details></div>`;
  caseBody.setAttribute('aria-busy','false');
  $('#reveal').onclick=()=>{
    const d=$('#truth');d.hidden=!d.hidden;
    $('#reveal').setAttribute('aria-expanded',!d.hidden);
    $('#reveal').textContent=d.hidden?'Reveal simulator label':'Hide simulator label';
  };
  $$('[data-layer]').forEach(btn=>btn.onclick=()=>{
    layer=btn.dataset.layer;
    $$('[data-layer]').forEach(b=>b.setAttribute('aria-pressed',layer===b.dataset.layer));
    draw();
  });
  $('#verify').onclick=()=>verifyEvidence(c,$('#verify'),$('#verifyStatus'));
  watch.observe($('#wave'));
  draw();
}
filter.onchange=()=>chooseGroup(filter.value,null,false);
choice.onchange=renderCase;
$('#prev').onclick=()=>{choice.selectedIndex--;renderCase()};
$('#next').onclick=()=>{choice.selectedIndex++;renderCase()};
$('#overrides').onclick=()=>chooseGroup('correct',18);
const popup=$('#pair');
function pairPlot(pair){
  const width=560,height=133;
  const X=x=>31+x/6000*517,Y=y=>53-y*13.4;
  const guides=[-3,0,3].map(v=>`<line x1="31" y1="${Y(v)}" x2="548" y2="${Y(v)}" stroke="${v===0?'#909aa6':'#e6e9ef'}"/><text x="22" y="${Y(v)+4}" text-anchor="end">${v}</text>`).join('');
  const lines=pair.map((c,i)=>`<polyline fill="none" stroke="${i?'#234bf2':'#e94b23'}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" points="${c.traces.can.map(p=>X(p[0])+','+Y(p[1])).join(' ')}"/>`).join('');
  return `<div class="pairplot"><div class="legend"><span class="swatch">Case ${pair[0].seq}</span><span class="swatch">Case ${pair[1].seq}</span><small>CAN · m/s²</small></div>
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Delivered CAN acceleration for cases ${pair[0].seq} and ${pair[1].seq} in metres per second squared">${guides}${lines}${[0,2,4,6].map(t=>`<text x="${X(t*1000)}" y="122" text-anchor="middle">${t}s</text>`).join('')}</svg></div>`;
}
function comparison(bias){
  const pair=(bias?[83,87]:[5,13]).map(seq=>cases.find(c=>c.seq===seq));
  if(!$('#cp')){
    $('#pairBody').innerHTML=`<div class="seg" role="group" aria-label="Example pair"><button id="cp">Copied reading</button><button id="bs">Shared bias</button></div><div id="pairDetail"></div>`;
    $('#bs').onclick=()=>comparison(true);$('#cp').onclick=()=>comparison(false);
  }
  $('#cp').setAttribute('aria-pressed',String(!bias));
  $('#bs').setAttribute('aria-pressed',String(bias));
  $('#pairDetail').innerHTML=`<p>${bias?'Both cases prompted a sensor check. One was a fault and the other was a suspicious change. Both stayed open for review.':'The detector flagged both windows. Case 5 was a sensor fault. Case 13 was a suspicious change designed to resemble one.'}</p>
    ${pairPlot(pair)}
    ${table(['Evidence',...pair.map(c=>'Case '+c.seq)],[['CAN score',...pair.map(c=>fmt(c.signals.can,3))],['CAN correlation',...pair.map(c=>fmt(c.evidence.can.rho,3))],['Verdict',...pair.map(c=>c.assessment.verdict==='unknown'?'Unresolved':label(c.assessment.verdict))],['Cause',...pair.map(c=>causes[c.cause])],['Ground truth',...pair.map(c=>c.positive?'Suspicious':'Benign')]],'Pair of similar cases')}
    <div class="actions">${pair.map(c=>`<button class="button small" data-inspect="${c.seq}">Inspect #${c.seq}</button>`).join('')}</div>`;
  $$('[data-inspect]').forEach(b=>b.onclick=()=>{popup.close();layer='can';chooseGroup(bias?'bias':'copy',Number(b.dataset.inspect))});
}
$('#guide').disabled=true;
$('#guide').onclick=()=>{comparison(selected?.condition==='bias');popup.showModal()};
$('#closePair').onclick=()=>popup.close();
casesReady=getJSON('cases').then(list=>{
  cases=list;filter.innerHTML=options(groups);
  $('#guide').disabled=filter.disabled=choice.disabled=false;
  chooseGroup('all',5,false);return true;
}).catch(e=>{
  caseBody.setAttribute('aria-busy','false');
  caseBody.innerHTML='<p class="padded">Could not open the cases. <a href="research/VerdictTrace_Single_Lab.html" download>Use the offline dashboard</a> or refresh to retry.</p>';
  console.error(e);return false;
});


const bytes=new TextEncoder();
const fromHex=hex=>{if(!/^(?:[0-9a-f]{2})+$/.test(hex))throw Error('Unexpected format');return new Uint8Array(hex.match(/../g).map(x=>parseInt(x,16)))};
const sha=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes.encode(s))),n=>n.toString(16).padStart(2,'0')).join('');
const assertMatch=value=>{if(!value)throw new Error('Verification failed')};
async function verifyLogs(){
  const logs=await getJSON('receipts'),names=['primary','replica'];
  assertMatch(logs.length===501);
  const keys=await Promise.all(names.map(name=>crypto.subtle.importKey('raw',fromHex(VT.anchors[name].key),{name:'Ed25519'},false,['verify'])));
  // Each receipt hashes the previous complete signed record in its own witness chain.
  for(let start=0;start<logs.length;start+=25){
    await Promise.all(logs.slice(start,start+25).map(async (row,i)=>{
      const n=start+i;
      const digest=await sha(row[0]);
      await Promise.all(names.map(async (name,j)=>{
        const record=row[1+j],item=record.item;
        assertMatch(item.retained===true&&item.seq===n+1&&item.digest===digest&&item.schema==='ghosttrace-store-1');
        const prev=n===0?'0'.repeat(64):await sha(JSON.stringify(logs[n-1][j+1]));
        assertMatch(item.previous===prev);
        assertMatch(await crypto.subtle.verify('Ed25519',keys[j],fromHex(record.signature),bytes.encode(JSON.stringify(item))));
        if(n+1===logs.length)assertMatch(VT.anchors[name].count===logs.length&&await sha(JSON.stringify(record))===VT.anchors[name].tip);
      }));
    }));
  }
  return logs;
}
let ledgerPromise;
async function verifyEvidence(c,btn,status){
  btn.disabled=true;status.className='';status.textContent='Checking both signed chains in this browser…';
  try{
    if(!globalThis.crypto?.subtle)throw new DOMException('Requires Web Crypto','NotSupportedError');
    if(!ledgerPromise)ledgerPromise=verifyLogs();
    const logs=await ledgerPromise;
    const row=logs[c.seq-1],event=JSON.parse(row[0]);
    assertMatch(c.digest===row[1].item.digest&&c.signatures.every((s,j)=>s===row[1+j].signature));
    assertMatch(['assessment','signals','fleet','tick_ms','evidence'].every(k=>JSON.stringify(c[k])===JSON.stringify(event[k])));
    assertMatch(c.event_id===event.delivery.event_id&&c.received===event.delivery.observed&&c.shadow===event.shadow.observed);
    status.className='ok';status.textContent=`Receipt #${c.seq} matches its signed event. All 1,002 signatures and both chain checkpoints verified.`;
  }catch(err){
    ledgerPromise=null;status.className='suspicious';
    status.textContent=err.name==='NotSupportedError'?'This browser lacks Ed25519 verification. Use the verifier in the replay kit.':err instanceof TypeError?'The verifier could not load or process the ledger. Retry or use the offline verifier.':'Verification failed. The selected evidence could not be confirmed.';
  }finally{btn.disabled=false}
}

let sources=[],page=1;
const search=$('#query'),topic=$('#topic'),core=$('#core'),limit=5;
function listSources(){
  const tokens=search.value.toLowerCase().trim().split(/\s+/);
  const result=sources.filter(r=>(!topic.value||r.a===topic.value)&&(!core.checked||r.core)&&tokens.every(t=>[r.t,r.y,r.a,r.b,r.r,r.l,r.e,r.i].join(' ').toLowerCase().includes(t)));
  const pages=Math.ceil(result.length/limit),start=(page-1)*limit;
  $('#papers').innerHTML=result.slice(start,start+limit).map(r=>`<article class="paper">
    <div><h3><a href="${esc(r.u)}" target="_blank" rel="noopener noreferrer">${esc(r.t)}</a></h3>
      <p class="note">${esc(r.y)}</p><p class="note"><span class="tag">${esc(r.a)}</span> · ${esc(r.e)} · Source ${r.i}</p>
      <details><summary>Relevance to VerdictTrace</summary><p>${esc(r.b)}</p><p class="note">Evidence location · ${esc(r.l)}</p>${/^https:\/\//.test(r.v)&&r.u!==r.v?`<p><a href="${esc(r.v)}" target="_blank" rel="noopener noreferrer">Additional source</a></p>`:''}</details>
    </div>
    <a class="button small" href="${esc(r.u)}" target="_blank" rel="noopener noreferrer" aria-label="Open source ${r.i}">Open source</a>
  </article>`).join('')||'<p class="nodata">No matching sources. Try fewer keywords or clear the filters.</p>';
  $('#matches').textContent=result.length?`Showing ${start+1}–${Math.min(start+limit,result.length)} of ${result.length} sources`:'0 sources';
  $('#clear').hidden=!search.value&&!topic.value&&!core.checked;
  $('.pagination').hidden=pages<=1;$('#page').textContent=`Page ${page} of ${pages}`;
  $('#backPage').disabled=page<=1;$('#morePage').disabled=page>=pages;
  $('#papers').setAttribute('aria-busy','false');
}
function filterSources(){page=1;listSources()}
search.oninput=topic.onchange=core.onchange=filterSources;
$('#clear').onclick=()=>{search.value=topic.value='';core.checked=false;filterSources();search.focus()};
$('#backPage').onclick=()=>{page--;listSources();$('#research').scrollIntoView()};
$('#morePage').onclick=()=>{page++;listSources();$('#research').scrollIntoView()};
getJSON('sources').then(items=>{
  sources=items;
  topic.innerHTML=opt('','All topics')+[...new Set(items.map(r=>r.a))].sort().map(t=>opt(t,t)).join('');
  listSources();
}).catch(()=>{
  $('#papers').setAttribute('aria-busy','false');
  $('#papers').innerHTML='<p>Unable to load the index. <a href="research/VerdictTrace_Research_Review.pdf">Open the research review</a> or refresh the page.</p>';
});
