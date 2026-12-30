// Use a minimal document to run the actual embedded handlers without a network or browser.
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync(__dirname+"/VerdictTrace_Transfer_Lab.html","utf8");
assert(!/fetch\(|XMLHttpRequest|__DATA__|<script src=/.test(html));
class Element{
  constructor(id){
    this.id=id;this.options=[];this.selectedIndex=0;this.textContent="";
  }
  set innerHTML(text){
    this.html=text;
    if(text.includes("<option")){
      this.options=Array.from(text.matchAll(/<option value="([^"]+)"([^>]*)>/g),m=>m[1]);
      this.selectedIndex=0;
    }
  }
  get innerHTML(){return this.html||""}
  set value(v){this.selectedIndex=this.options.indexOf(v);assert(this.selectedIndex>=0,this.id+" "+v)}
  get value(){return this.options[this.selectedIndex]}
}
let el={};
for(const v of html.split("<script>")[0].matchAll(/ id="([^"]+)"/g))el[v[1]]=new Element(v[1]);
for(const x of html.matchAll(/<select [^>]*id="([^"]+)"[^>]*>(.*?)<\/select>/g)){
 el[x[1]].innerHTML=x[2];if(x[1]==="corr")el.corr.value="100";
}
const env={document:{getElementById:id=>{assert(el[id],id);return el[id]}}};
vm.runInNewContext(html.split("<script>")[1].split("</script>")[0],env);
function choose(id,val){el[id].value=val;el[id].onchange()}
assert(el.headlines.innerHTML.includes('4,971'));
for(let motion of ["changed","smooth","route"]){
 choose("motion",motion);
 for(let condition of ["independent","one_biased","blind","copy_bias","common_bias"]){
  choose("condition",condition);
  assert.equal((el.stats.innerHTML.match(/<tr/g)||[]).length,7);
  assert.equal((el.models.innerHTML.match(/<tr/g)||[]).length,8);
  for(const key of ["stats","models","classes","chart","headlines","takeaway"])
   assert(!/NaN|undefined|null/.test(el[key].innerHTML),key);
 }
}
choose("motion","changed");assert(el.takeaway.innerHTML.includes("1,669"));
for(let bias of ["bias","clean"]){
 choose("bias",bias);
 for(let rho of ["0","50","90","99","100"]){
  choose("corr",rho);assert.equal(el.noisebox.innerHTML.match(/<tr/g).length,3);
 }
}
assert(el.noiseword.textContent.includes("undefined"));
for(const [key,n] of [["holds",5],["unresolved",98],["changed",null],["flags",175],["all",288]]){
 choose("pick",key);
 if(n!==null)assert.equal(el.case.options.length,n);
 assert(el.case.options.length>1);assert(el.prev.disabled);
 el.next.onclick();assert(!el.prev.disabled);
 el.prev.onclick();assert(el.prev.disabled);
 for(let v of el.case.options){
  choose("case",v);assert(el.record.innerHTML.includes("Window "+v+" ·"));
  assert(!el.record.innerHTML.includes("undefined"));
 }
 assert(el.next.disabled);
}
el.example.onclick();assert(el.record.innerHTML.includes("Window 32"));assert(el.record.innerHTML.includes("received"));
console.log("15 driving and witness combinations, 10 noise settings, all five filters and 288 case views passed with a document test double.");
