// Exercise the self-contained viewer's logic without a browser or a network.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const html = fs.readFileSync(process.argv[2] || "history_reference/history.html", "utf8");
assert(!/<script\s+src|https?:\/\//.test(html));
class Element {
  constructor() { this.children=[]; this.hidden=false; this.value=""; }
  appendChild(n) {this.children.push(n)}
  setAttribute(name, val) {this[name]=val}
}
const dom = Object.create(null);
for(const m of html.matchAll(/\bid="([^"]+)"/g)) {
  assert(!dom[m[1]],"duplicate element");
  dom[m[1]]=new Element();
}
dom.timing.value="all";
const document = {getElementById(id){assert(dom[id],id);return dom[id]},
                  createElement(){return new Element()}};
const env=vm.createContext({document});
vm.runInContext(html.split("<script>")[1].split("</script>")[0],env);
const data=vm.runInContext("data",env);
assert.equal(dom.timing.children.length,13);
assert.equal(data.items.length,data.counts.valid+data.counts.misleading+data.counts.fault);
assert.equal(data.items.length,["valid","misleading","fault"].reduce(
  (n,l)=>n+data.total[0]["200"][l].requested-data.total[0].current[l].requested,0));
for (const op of dom.timing.children) {
  dom.timing.value=op.value;
  dom.timing.onchange();
  assert(!/undefined|NaN/.test(dom.tab.innerHTML));
  assert.equal((dom.tab.innerHTML.match(/<tr /g)||[]).length,5);
  const d=data.timing[op.value]["200"];
  assert(dom.tab.innerHTML.includes(d.valid.blocked.toLocaleString("en-US")+" / "+d.valid.n.toLocaleString("en-US")));
}
dom.reset.onclick();
assert.equal(dom.timing.value,"all");
const byId = new Map(data.items.map(x=>[x.id,x]));
let twins=0;
const seen = new Set();
for(let i=0;i<data.items.length;i++) {
  const id=dom.caseId.value;
  assert(!seen.has(id));
  seen.add(id);
  const current=byId.get(id);
  assert(current);
  assert(dom.answer.hidden);
  assert(!/undefined|NaN/.test(dom.plot.innerHTML+dom.raw.innerHTML+dom.pair.innerHTML));
  assert.equal((dom.plot.innerHTML.match(/<circle/g)||[]).length,current.local.length+current.radio.length);
  dom.reveal.onclick();
  assert.equal(dom.answer.hidden,false);
  assert(!/undefined/.test(dom.answer.textContent));
  if(current.twin!==undefined){
    const old=dom.plot.innerHTML;
    const msg=dom.answer.textContent;
    dom.twin.onclick();
    assert.notEqual(dom.answer.textContent,msg);
    assert.equal(dom.plot.innerHTML,old);
    assert.notEqual(dom.caseId.value,id);
    dom.twin.onclick();
    assert.equal(dom.caseId.value,id);
    twins++;
  }
  dom.next.onclick();
}
if(data.items.length) {
  assert.equal(dom.caseId.value,data.items[data.first].id);
  dom.caseId.value="unknown"; dom.find.onclick();assert(dom.message.textContent);
  dom.caseId.value=data.items[0].id;dom.caseId.onkeydown({key:"Enter"});
  assert.equal(dom.message.textContent,"");dom.prev.onclick();
  assert.equal(dom.caseId.value,data.items.at(-1).id);
}
console.log("13 timing filters,",seen.size,"changed requests and",twins/2,"matched twin pairs passed.");
