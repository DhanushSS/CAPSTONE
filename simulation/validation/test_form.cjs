// Logic only. These constructed clicks are never saved or included as human responses.
const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
const html=fs.readFileSync(__dirname+"/VerdictTrace_Reviewer.html","utf8");
class Element{
 constructor(){this.children=[];this.style={}}
 replaceChildren(){this.children=[]}
 setAttribute(k,v){this[k]=v}
 appendChild(el){this.children.push(el)}
}
for(const arm of [0,1]){
 const dom={};
 for(const [,k] of html.matchAll(/ id="(.*?)"/g))dom[k]=new Element();
 const document={getElementById:k=>dom[k],createElement:()=>new Element()};
 const ctx=vm.createContext({document,crypto:{getRandomValues:a=>a.fill(arm)},performance:{now:()=>5000}});
 const run=s=>vm.runInContext(s,ctx);
 run(html.split("<script>")[1].split("</script>")[0]);
 dom.begin.onclick();assert.equal(run("response.id"),"");
 dom.consent.checked=true;dom.consent.onchange();dom.begin.onclick();
 for(let i=0;i<10;i++){
  assert.equal(dom.answers.children.length,5);
  assert(dom.record.textContent.includes("1040 ms"));
  assert.equal(dom.record.textContent.includes("events ="),(i+arm)%2===0);
  dom.answers.children[1].onclick();dom.advance.onclick();dom.advance.onclick();
  assert.equal(run("response.answers.length"),i+1);
 }
 assert(dom.review.hidden&&!dom.done.hidden);
 assert.equal(run("response.answers.filter(x=>x.format==='guided').length"),5);
}
console.log("Reviewer controls passed in both assignment orders.");
