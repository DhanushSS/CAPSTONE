const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const html = fs.readFileSync(process.argv[2]||"docs/status.html","utf8");
assert(!/<script\s+src|https?:\/\//i.test(html));
class Element{
  constructor(){this.children=[];this.value=""}
  appendChild(el){this.children.push(el)}
  setAttribute(n,v){this[n]=v}
}
const dom=Object.create(null);
for(const m of html.matchAll(/\bid="([^"]+)"/g)){assert(!dom[m[1]]);dom[m[1]]=new Element()}
const document={createElement(){return new Element()},getElementById(id){assert(dom[id]);return dom[id]}};
const context=vm.createContext({document});
dom.run.value="731041";dom.mode.value="independent";
vm.runInContext(html.split("<script>")[1].split("</script>")[0],context);
const data=vm.runInContext("d",context);
assert.equal(dom.score.textContent,"96%");
assert.equal(dom.parts.children.length,data.progress.items.length);
for(const [i,b] of dom.parts.children.entries()){
 b.onclick();assert.equal(dom.area.textContent,data.progress.items[i].name);
 assert.equal(dom.done.textContent,data.progress.items[i].done);
 assert.equal(dom.parts.children.filter(t=>t["aria-pressed"]==="true").length,1);
}
let views=0;
for(const [seed,conditions] of Object.entries(data.study.results)){
 dom.run.value=seed;dom.run.onchange();
 for(const [mode,group] of Object.entries(conditions)){
  dom.mode.value=mode;dom.mode.onchange();
  const a=group.sources,d=group.outcomes.sources;
  assert(dom.rates.innerHTML.includes(a.resolved+" / "+a.pairs));
  assert(dom.stops.innerHTML.includes(d.genuine.blocked+" / "+d.genuine.n));
  assert(dom.stops.innerHTML.includes(d.misleading.blocked+" / "+d.misleading.n));
  assert(dom.interpret.textContent);
  assert(!/NaN|undefined/.test(dom.rates.innerHTML+dom.stops.innerHTML));
  views++;
 }
 dom.compare.onclick();assert.equal(dom.mode.value,"hidden");
 assert(dom.conclusion.textContent.includes("wrong"));
}
console.log(dom.parts.children.length,"progress areas and",views,"observer views verified.");
