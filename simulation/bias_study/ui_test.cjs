// Exercise the embedded program with a small local document double.
const vm=require('node:vm'),assert=require('node:assert/strict'),fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/VerdictTrace_Evidence_Lab.html','utf8');
assert(!/fetch\(|XMLHttpRequest|__DATA__|<script src=/.test(html));
const nodes=Object.fromEntries([...html.split('<script>')[0].matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],{}]));
for(const [id,v] of Object.entries({motion:'changed',mode:'target_only',group:'changed',delay:'100',scenario:'stop'}))nodes[id].value=v;
const document={getElementById:s=>{assert(nodes[s]);return nodes[s]}};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document});
const choose=(k,v)=>{nodes[k].value=String(v);nodes[k].onchange()};
assert(nodes.record.innerHTML.includes("Window 157"));
assert(nodes.tiles.innerHTML.includes('2,127'));
assert(nodes.headline.textContent.includes('2,371'));
for(const group of ["changed","route"]){
 choose("group",group);
 for(const t of [40,50,60,80,100]){
  choose("delay",t);
  assert.equal(nodes.timeRows.innerHTML.match(/<tr/g).length,6);
  assert.equal(nodes.byLabel.innerHTML.match(/<tr/g).length,8);
 }
}
assert(nodes.tiles.innerHTML.includes("941"));
for(const g of ["changed","route","smooth"]){
 choose("motion",g);
 for(const m of ["independent","one_biased","coupled","half","quarter","target_only","sudden","drifting","copy","missing_control","bad_control"]){
  choose("mode",m);
  assert.equal(nodes.methodTable.innerHTML.match(/<tr/g).length,8);
  assert(!/null|undefined|NaN/.test(nodes.methodTable.innerHTML));
 }
}
for(const s of ["stop","braking"]){
 choose("scenario",s);assert.equal(nodes.traffic.innerHTML.match(/<tr/g).length,5);
 assert(nodes.traffic.innerHTML.includes(s==="stop"?"7,299":"3,588"));
}
for(let i=1;i<=288;i++){choose("windowSelect",i);assert(nodes.record.innerHTML.includes('Window '+i+'</h3>'))}
nodes.hold.onclick();assert(nodes.record.innerHTML.includes('QUARANTINE'));
nodes.later.onclick();assert(nodes.record.innerHTML.includes('100 ms · external'));
console.log('Checked 33 witness views, 10 time comparisons, two external tables and 288 case selections with a document test double.');
