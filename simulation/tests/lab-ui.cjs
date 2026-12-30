// Exercise the offline frontend, no server or remote dependencies.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(process.argv[2]||'simulation_reference/lab.html','utf8');
assert(!/@@LAB@@|<script[^>]* src=|https?:\/\/|fetch\(|XMLHttpRequest/.test(html));
class Element{
 constructor(){this.children=[];this.value='';this.textContent='';this.innerHTML='';this.hidden=false}
 setAttribute(k,v){this[k]=v}
 replaceChildren(...nodes){this.children=nodes;this.value=nodes[0]?.value||''}
 appendChild(n){this.children.push(n)}
}
const dom=Object.create(null);
for(const [,id] of html.split('<script>')[0].matchAll(/ id="([^"]+)"/g)){
 assert(!dom[id]);dom[id]=new Element();
}
for(const [,id,v] of html.matchAll(/<select id="([^"]+)"><option value="([^"]+)"/g))dom[id].value=v;
dom.data.textContent=html.match(/id="data" type="application\/json">([^<]+)<\/script>/)[1];
const document={getElementById(id){assert(dom[id],id);return dom[id]},createElement(){return new Element()}};
const ctx=vm.createContext({document,Option:class{constructor(t,v){this.value=String(v);this.text=t}}});
const js=x=>vm.runInContext(x,ctx);
js(html.split('<script>')[1].split('</script>')[0]);
const d=JSON.parse(dom.data.textContent),r=d.rows;
assert.equal(r.length,288);
assert.equal(dom.action.textContent,'Hold');assert.equal(dom.outcome.textContent,'On time');
assert(dom.timeline.innerHTML.includes('1,071'));
function ok(...ids){for(const id of ids)assert(!/NaN|undefined|\[object Object\]|Infinity/.test(dom[id].innerHTML+' '+dom[id].textContent),id)}
for(const f of ['all','bypass','blocked','unknown','lost','late','received','abstain','disagree','transfer']){
 dom.filter.value=f;dom.filter.onchange();
 assert(dom.which.children.length>0);
 if(d.summary.delivered[f])assert.equal(dom.which.children.length,d.summary.delivered[f]);
 const start=dom.which.value;dom.prev.onclick();dom.next.onclick();assert.equal(dom.which.value,start);
}
dom.filter.value='all';dom.filter.onchange();
let cited=0;
for(const row of r){
 assert(dom.evidence.textContent.includes(row.event));
 assert(dom.truth.hidden);
 for(const q of ['timeline','delivery','cause','witnesses','report']){
  dom.question.value=q;dom.question.onchange();
  const lines=row.note.claims.filter(c=>q==='report'||c.section===q);
  assert.equal((dom.claims.innerHTML.match(/<code>/g)||[]).length,lines.length);
  if(q==='report')cited+=lines.length;
  for(const c of lines)assert(dom.claims.innerHTML.includes('['+row.index+'].'+c.path+' = '));
 }
 dom.reveal.onclick();assert(!dom.truth.hidden);assert(dom.truth.textContent);
 ok('marker','headline','plot','reason','confidence','timeline','raw','votes','claims','truth','quorum');
 dom.next.onclick();
}
assert.equal(cited,2604);
dom.reset.onclick();dom.goStudy.onclick();assert(dom.case.hidden&&!dom.study.hidden);
for(const w of ['five_seconds','one_second']){
 dom.width.value=w;dom.width.onchange();
 for(const t of dom.threshold.children){
  dom.threshold.value=t.value;dom.threshold.onchange();
  ok('metrics','sources','urban','recovery','counts','audit','paired','pairDesc');
  assert(dom.pairDesc.textContent.includes('798 of 1,400'));
  for(const split of ['holdout','transfer']){
   const p=d.summary.attribution[split][w].coverage_curve.find(c=>c.threshold==Number(t.value));
   assert(dom.metrics.innerHTML.includes((p.coverage*100).toFixed(2)+'%'));
  }
 }
}
dom.goTask.onclick();assert(!dom.task.hidden&&dom.study.hidden);
for(let i=0;i<10;i++){
 const n=js('Object.keys(labels).indexOf(tasks[attempts.length].outcome)');
 const btn=dom.options.children[n];
 assert(dom.feedback.hidden&&dom.advance.disabled);
 btn.onclick();btn.onclick();
 assert.equal(js('attempts.length'),i+1);assert(!dom.feedback.hidden&&!dom.advance.disabled);dom.advance.onclick();
}
assert.equal(dom.points.textContent,'10 / 10 correct');
assert.equal(js('csv()').trim().split('\n').length,11);
dom.again.onclick();assert(dom.export.disabled);dom.options.children[0].onclick();
assert.equal(dom.points.textContent,'0 / 1 correct');dom.goCase.onclick();assert(!dom.case.hidden);
console.log('Offline lab OK • 288 windows, 2,604 references, 12 threshold views and 10 exercise prompts');
