// Exercise the local benchmark navigator using a document test double.
const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const h=fs.readFileSync(__dirname+'/VerdictTrace_Benchmark_Tables.html','utf8');
assert(!/@@[A-Z]+@@|fetch\(|<script src|XMLHttpRequest|(?:undefined|NaN)%/.test(h));
const sections=[...h.matchAll(/<section id="([^"]+)">/g)].map(m=>({id:m[1]}));
const blocks=[...h.matchAll(/data-split="([^"]+)"/g)].map(m=>({dataset:{split:m[1]}}));
assert.equal(sections.length,14);assert.equal(blocks.length,16);
assert.equal(h.match(/<table>/g).length,59);
const els={topic:{value:"all"},split:{value:"all"},count:{},filters:{scrollIntoView(){}},reset:{}};
const document={getElementById:id=>els[id],querySelectorAll:key=>key==="section"?sections:blocks};
vm.runInNewContext(h.split('<script>')[1].split('</script>')[0],{document,window:{scrollTo(){}}});
for(const s of sections){
 els.topic.value=s.id;els.topic.onchange();
 assert.equal(sections.filter(el=>!el.hidden).length,1);assert(!s.hidden)
}
for(const b of blocks.slice(0,4)){
 els.split.value=b.dataset.split;els.split.onchange();
 assert.equal(blocks.filter(el=>!el.hidden).length,4);
}
els.reset.onclick();
assert(!blocks.some(b=>b.hidden));assert(!sections.some(s=>s.hidden));
console.log('14 topics, 59 tables and four group filters verified.')
