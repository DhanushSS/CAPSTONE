// Optional Node test of the generated offline replay logic. No packages required.
// This checks interactions on a minimal DOM, not browser layout.
const vm = require("node:vm"), assert = require("node:assert/strict");
const html = require("node:fs").readFileSync(process.argv[2],"utf8");
class Element {
  constructor() {this.attrs={}; this.children=[]; this.innerHTML=""; this.textContent=""}
  add(child) {this.children.push(child)}
  appendChild(child) {this.add(child)}
  replaceChildren() {this.children=[]}
  setAttribute(k,v) {this.attrs[k]=v}
}
const elements={};
for(const a of html.matchAll(/\sid="([^"]+)"/g)){
  assert(!elements[a[1]],"duplicate ID");
  elements[a[1]]=new Element();
}
elements.data.textContent=html.match(/id="data">([^<]+)<\/script>/)[1];
const buttons=[...html.matchAll(/data-method="(.*?)"/g)].map(m=>Object.assign(new Element(),{dataset:{method:m[1]}}));
assert.equal(buttons.length,3);
const document={
  getElementById:k=>elements[k],
  createElement:()=>new Element(),
  querySelectorAll:()=>buttons
};
vm.runInNewContext(html.match(/<script>([\s\S]+)<\/script>/)[1],{document,Option:class {}});
assert(!html.includes("@@"));
assert(!elements.lab.hidden);
assert.equal(elements.picker.children.length,8);
assert.equal(elements.act.textContent,"Allow");
buttons[1].onclick();
assert.equal(elements.act.textContent,"Quarantine");
buttons[2].onclick();
elements.picker.children[2].onclick();
assert.equal(elements.answer.hidden,true);
elements.reveal.onclick();
assert(elements.answer.innerHTML.includes("Sensor fault"));
elements.picker.children[7].onclick();
assert(elements.answer.hidden);
assert.equal(elements.answer.innerHTML,"");
elements.reveal.onclick();
assert(elements.answer.innerHTML.includes("Misleading report"));
let seen=0;
for(let i=1;i<=elements.group.children.length;i++){
  elements.group.value=i;
  elements.group.onchange();
  for(let j=0;j<8;j++){
    elements.picker.children[j].onclick();
    for(const b of buttons) {
      b.onclick();
      assert(elements.act.textContent.length);
      assert(elements.outcome.textContent.length);
      assert.equal((elements.samples.innerHTML.match(/<tr>/g)||[]).length,6);
      seen++;
    }
  }
}
elements.reset.onclick();
assert.equal(elements.group.value,"1");
assert.equal(elements.act.textContent,"Allow");
console.log("Replay logic OK for "+seen+" policy selections plus reveal and reset");
