// Exercises the generated page's actual selection, chart and explanation code.
// This uses Node's VM and a small DOM test double. It does not emulate layout.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const page = fs.readFileSync(process.argv[2] || 'sim_reference/simulation.html','utf8');
const all = new Map();
class Element {
  constructor(){this.hidden=false;this.attrs={};this.textContent='';this.html='';this.value='';this.children=[]}
  setAttribute(k,v){this.attrs[k]=v}
  replaceChildren(...nodes){this.children=nodes;this.value=nodes[0]?.value??''}
  set innerHTML(s){
    this.html=s;
    for(const x of s.matchAll(/\sid="([^"]+)"/g))all.set(x[1],new Element());
  }
  get innerHTML(){return this.html}
  get selectedIndex(){return this.children.findIndex(v=>v.value===this.value)}
  set selectedIndex(i){this.value=this.children[i].value}
}
for(const x of page.split('<script>')[0].matchAll(/\sid="([^"]+)"/g)){
  assert(!all.has(x[1]));
  all.set(x[1],new Element())
}
const el = k=>all.get(k);
for(const s of page.matchAll(/<select id="([^"]+)"><option value="([^"]+)"/g))el(s[1]).value=s[2];
const nav=[...page.matchAll(/data-tab="(.*?)"/g)].map(x=>Object.assign(new Element(),{dataset:{tab:x[1]}}));
const document={getElementById:el,querySelectorAll:s=>{assert.equal(s,'[data-tab]');return nav}};
el("data").textContent=page.match(/id="data" type="application\/json">([^<]+)<\/script>/)[1];
const context=vm.createContext({document,window:{scrollTo:()=>{}},Option:class{constructor(t,v){this.value=String(v);this.text=t}}});
vm.runInContext(page.match(/<script>([\s\S]+)<\/script>/)[1],context);
const data=JSON.parse(el('data').textContent);
assert.equal(nav.length,4);
for(const b of nav){
 b.onclick(); assert.equal(el(b.dataset.tab).hidden,false);
 assert.equal(nav.filter(b=>b.attrs['aria-pressed']==='true').length,1);
}
assert(!page.includes('@@PAYLOAD@@'));
assert(!page.match(/<script[^>]+src=|<iframe|<img[^>]+src=/));
for (const k of ['control','mistake','common','same']) if(el(k)){
 el(k).onclick(); assert(!el('trace').hidden);
}
const queue=data.sets[1].filter(r=>r.m.cautious[6]);
assert.equal(queue.length,Object.values(data.follow.overall.cautious).reduce((n,v)=>n+v.review,0));
el('worklist').onclick();
for (const row of queue) {
 assert(!el('queue').hidden && el('evidence').innerHTML.includes(row.id));
 el('next').onclick();
}
if(queue.length){
 assert(el('evidence').innerHTML.includes(queue[0].id));
 el('back').onclick();
 assert(el('evidence').innerHTML.includes(queue.at(-1).id));
}
console.log('Queue navigation checked for '+queue.length+' marked cases.');
let n=0,twins=0;
for(const [i,cases] of data.sets.entries()){
 el('studyPick').value=String(i);el('studyPick').onchange();
 for(const row of cases){
  el('group').value=String(row.g);el('axis').value=row.a;el('family').value=row.f;
  for(const k of Object.keys(row.m)){
   el('rule').value=k;el('rule').onchange();
   assert(el('rule').selectedIndex>=0 && el('group').selectedIndex>=0 && el('family').selectedIndex>=0);
   assert(el('truth').hidden);
   assert(el('plot').innerHTML.includes('<svg'));
   assert(!el('plot').innerHTML.match(/NaN|undefined/));
   assert(el('evidence').innerHTML.includes(row.id));
   for(const name of ['compare','checks','verdict','truth','evidence','observations'])
    assert(!el(name).innerHTML.match(/undefined|NaN|Infinity/),name);
   const x=row.m[k];
   assert(el('verdict').innerHTML.includes(({QUARANTINE:"Hold",ALLOW:"Allow",NO_INPUT:"No input"})[x[0]]+' → '));
   assert(el('verdict').innerHTML.includes('→ '+x[4][0].toUpperCase()+x[4].slice(1)));
   el('reveal').onclick();assert(!el('truth').hidden);
   el('reveal').onclick();assert(el('truth').hidden);
   n++
  }
  if(el('truth').innerHTML.includes('id="twin"')){
   el('reveal').onclick();el('twin').onclick();
   const other=cases.find(c=>c.g===row.g&&c.a===row.a&&c.f===el('family').value);
   assert(other.f!==row.f && other.l===row.l&&other.r===row.r);
   assert.deepEqual(other.m,row.m);
   twins++
  }
 }
}
assert.equal(n,data.stats.n*3+data.follow.n*4);
console.log('All '+n+' policy views and '+twins+' paired comparisons passed.');
if(process.argv[3])fs.writeFileSync(process.argv[3],el('study').innerHTML)
