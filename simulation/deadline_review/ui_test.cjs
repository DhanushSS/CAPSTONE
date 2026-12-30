const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const html=fs.readFileSync(__dirname+'/VerdictTrace_Benchmarks_Complete.html','utf8');
assert(!/@@[A-Z]+@@|fetch\(|<script src|XMLHttpRequest|(?:undefined|NaN)%/.test(html));
const deck=[...html.matchAll(/<section id="([^"]+)">([\s\S]*?)<\/section>/g)].map(m=>({id:m[1],textContent:m[2].replace(/<[^>]+>/g,' '),querySelectorAll:tag=>m[2].match(/<table>/g)||[]}));
assert.equal(deck.length,26);
assert.equal(html.match(/<table>/g).length,131);
assert.equal(html.match(/<tr>/g).length-131,1017);
const els={topic:{value:'all'},search:{value:''},count:{},filters:{scrollIntoView(){}},reset:{}};
const document={getElementById:key=>els[key],querySelectorAll:()=>deck};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document,window:{scrollTo(){}}});
assert(els.count.textContent.includes('131 tables'));
for(const el of deck){
  els.topic.value=el.id;els.topic.onchange();
  assert.equal(deck.filter(x=>!x.hidden).length,1);assert(!el.hidden);
}
for(const word of ['sudden stop','LOGISTIC','97unknown97','witness','macro f1','shared','recovery']){
  els.search.value=word;els.search.oninput();
  const actual=deck.filter(el=>!el.hidden);
  assert(actual.every(a=>a.textContent.toLowerCase().includes(word.toLowerCase())));
  if(word==='97unknown97')assert.equal(actual.length,0);else assert(actual.length);
}
els.reset.onclick();assert(!deck.some(x=>x.hidden));
console.log('Passed all 26 topic controls, search, reset and table inventory with a test document.');
