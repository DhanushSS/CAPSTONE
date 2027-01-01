'use strict';
// Samples on the two channels are asynchronous. Keep the original clock on every path.
const motion=matchMedia('(prefers-reduced-motion: reduce)');
const animate=(el,keys,opts)=>!motion.matches&&el?.animate?el.animate(keys,opts):null;

function squash(el) {
  if (!el || motion.matches)return;
  const old=el.getAnimations().find(x=>x.id==='press');
  if(old)old.cancel();
  const a=animate(el,[{transform:'scale(1)'},{transform:'scale(1.045,.90)',offset:.19},{transform:'scale(.979,1.045)',offset:.43},{transform:'scale(1.009,.985)',offset:.68},{transform:'scale(1)'}],{duration:455,easing:'ease-in-out'});
  if(a)a.id='press';
}
document.addEventListener('click',e=>{
  const el=e.target.closest('.button,.play,.steps button,#toggleNav,.readout,.brand');
  if(el&&!el.disabled)squash(el);
});
function placeLens(group,initial=false){
  const target=group.querySelector('[aria-pressed=true]');
  if(!target||!group.offsetWidth)return;
  let lens=group.querySelector('.lens');
  if(!lens){
    lens=document.createElement('span');lens.className='lens';lens.setAttribute('aria-hidden','true');group.prepend(lens);initial=true;
  }
  const x=target.offsetLeft,y=target.offsetTop,w=target.offsetWidth,h=target.offsetHeight;
  const prev=Number(lens.dataset.left);
  const prevW=parseFloat(lens.style.width);
  Object.assign(lens.style,{width:w+'px',height:h+'px',top:y+'px',left:x+'px'});
  lens.dataset.left=x;
  if(!initial&&prev!==x){
    lens.getAnimations().forEach(a=>a.cancel());
    const d=prev-x;
    animate(lens,[
      {transform:`translateX(${d}px) scale(${prevW/w},1)`},
      {transform:`translateX(${d*.54}px) scale(1.36,.84)`,offset:.3},
      {transform:`translateX(${-d*.065}px) scale(.91,1.08)`,offset:.59},
      {transform:`translateX(${d*.02}px) scale(1.035,.97)`,offset:.79},
      {transform:'none'}
    ],{duration:470,easing:'cubic-bezier(.2,.62,.31,1)'});
  }
}
const groupResize=new ResizeObserver(entries=>entries.forEach(({target})=>placeLens(target,true)));
const mountedGroups=new WeakSet();
function mountGroups(){
  $$('.seg').forEach(el=>{if(!mountedGroups.has(el)){mountedGroups.add(el);placeLens(el,true);groupResize.observe(el)}});
}
const groupWatch=new MutationObserver(mountGroups);
for(const node of [$('#caseBody'),$('#pairBody')])groupWatch.observe(node,{childList:true});
mountGroups();
document.addEventListener('click',e=>{const s=e.target.closest('.seg');if(s&&s.isConnected)placeLens(s)});
function markNavigation(){
  const nav=$('#menu'),current=nav.querySelector('[aria-current]'),bar=$('#navTrack');
  if(!current||!nav.offsetWidth)return;
  const left=current.offsetLeft,w=current.offsetWidth,from=bar.getBoundingClientRect();
  const to=current.getBoundingClientRect(),offset=from.left-to.left;
  Object.assign(bar.style,{left:left+'px',width:w+'px'});
  if(from.width>0&&Math.abs(offset)>1){
    bar.getAnimations().forEach(a=>a.cancel());
    animate(bar,[{transform:`translateX(${offset}px) scaleX(${from.width/w})`},{transform:`translateX(${offset*.48}px) scaleX(1.45)`,offset:.3},{transform:'scaleX(.9)',offset:.68},{transform:'none'}],{duration:460,easing:'ease-out'});
  }
}
new MutationObserver(markNavigation).observe($('#menu'),{subtree:true,attributes:true,attributeFilter:['aria-current']});
new ResizeObserver(markNavigation).observe($('#menu'));
document.fonts.ready.then(markNavigation);

const mountain=$('#ridgelines'),traceButton=$('#traceReadout'),play=$('#play'),traceLabel=$('#traceName'),traceValue=$('#traceValue');
let resumeFrom=0;
let channel='can',traces=[],activeId=5,atlasTime=4500,playing=false,frame,geometry;
const drawLine=pts=>pts.map(([x,y],i)=>`${i?'L':'M'}${x.toFixed(2)},${y.toFixed(2)}`).join(' ');
const closest=(arr,fn)=>arr.reduce((a,b)=>fn(a)<=fn(b)?a:b);
// Rank the windows by the phase of the first CAN harmonic. Use the same order for V2X.
function phase(c){
  const pairs=c.traces.can;
  const mean=pairs.reduce((a,q)=>a+q[1],0)/pairs.length;
  let u=0,v=0;
  for(const [t,a] of pairs){const th=Math.PI*2*t/6000;u+=(a-mean)*Math.cos(th);v+=(a-mean)*Math.sin(th)}
  return (Math.atan2(v,u)+Math.PI*2+3.82)%(Math.PI*2);
}
// Blue context lines are Gaussian-weighted trends in observed time. Only original
// samples determine the orange trace, readout, individual cases or any metrics.
function contextLine(series){
  const begin=Math.max(300,series[0][0]),end=Math.min(5700,series.at(-1)[0]);
  if(end<=begin)return series;
  return Array.from({length:101},(_,i)=>{
    const t=begin+(end-begin)*i/100;
    let sum=0,weighted=0;
    for(const [stamp,value] of series){
      const w=Math.exp(-0.5*((stamp-t)/310)**2);
      sum+=w;weighted+=w*value;
    }
    return [t,weighted/sum];
  });
}
function buildAtlas(){
  const orig=cases.filter(c=>c.condition==='copy'&&c.traces.can.length>=35&&c.traces.v2x.length>=18).sort((a,b)=>phase(a)-phase(b));
  traces=orig.map((c,i)=>{
    const series=c.traces[channel],project=([t,a])=>[156-2.67*i+540*t/6000,5.1*i-10*t/6000-24*a,t,a];
    return {seq:c.seq,pts:series.map(project),curve:contextLine(series).map(project)};
  });
  const pts=traces.flatMap(c=>c.pts),floor=Math.min(...pts.map(p=>p[1])),roof=Math.max(...pts.map(p=>p[1]));
  for(const c of traces){
    for(const p of [...c.pts,...c.curve])p[1]=47+(p[1]-floor)*330/(roof-floor);
    c.path=drawLine(c.pts);
    c.context=drawLine(c.curve);
  }
  $('#traceN').textContent=traces.length+' trends';
  mountain.setAttribute('aria-busy','false');
  mountain.setAttribute('role','group');
  mountain.innerHTML=`<svg viewBox="0 0 720 408" aria-hidden="true" preserveAspectRatio="none">
    <g class="stacks">${traces.map(c=>{
      const a=c.curve[0],b=c.curve.at(-1);
      return `<g><path d="${c.context}L${b[0]},406L${a[0]},406Z" fill="white" opacity=".13"/><path d="${c.context}" fill="none" stroke="var(--cobalt)" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.67"/></g>`;
    }).join('')}</g>
    <g id="selectedTrace" fill="none" stroke-linejoin="round" stroke-linecap="round"><path stroke="white" stroke-width="6.2"/><path stroke="var(--orange)" stroke-width="3.4"/></g>
    <line id="leader" stroke="#454549" stroke-width="1.25" stroke-dasharray="3,3"/>
    <circle id="hotspot" r="6.1" fill="var(--orange)" stroke="white" stroke-width="2.5"/></svg>`;
  geometry=mountain.getBoundingClientRect();
  traceButton.hidden=false;markAtlas();
  const newSig=mountain.dataset.active!==undefined;
  mountain.dataset.active=channel;
  if(!motion.matches){
    mountain.querySelectorAll('.stacks>g').forEach((g,i)=>{
      const duration=newSig?410:760;
      animate(g,[{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'translateY(0)'}],{duration,delay:i*(newSig?3:6),fill:'backwards',easing:'cubic-bezier(.13,.84,.21,1)'});
    });
    animate(mountain.querySelector('#selectedTrace'),[{clipPath:'inset(0 100% 0 0)'},{clipPath:'inset(0 0 0 0)'}],{duration:newSig?480:970,easing:'cubic-bezier(.17,.56,.21,1)'});
  }
}
function markAtlas(){
  const c=traces.find(t=>t.seq===activeId);
  if(!c)return;
  const [x,y,t,a]=closest(c.pts,p=>Math.abs(p[2]-atlasTime));
  const selected=$('#selectedTrace');
  if(selected.dataset.seq!==String(c.seq)){
    selected.dataset.seq=c.seq;
    for(const line of selected.children)line.setAttribute('d',c.path);
  }
  const dot=$('#hotspot'),leader=$('#leader');
  dot.setAttribute('cx',x);dot.setAttribute('cy',y);
  const w=geometry.width,h=geometry.height;
  const margin=Math.min(110,w/2),anchorX=Math.max(margin,Math.min(w-margin,w*x/720)),anchorY=Math.max(-12,Math.min(h*y/408-57,h-30));
  const tipX=x*(w/720)-anchorX;
  const tx=(anchorX+Math.max(-57,Math.min(57,tipX)))*720/w;
  traceButton.style.left=anchorX+'px';traceButton.style.top=(anchorY+mountain.offsetTop)+'px';
  for(const [k,val] of Object.entries({x1:x,y1:y,x2:tx,y2:(anchorY+26)*408/h}))leader.setAttribute(k,val);
  traceLabel.textContent='Case '+c.seq;
  traceValue.textContent=fmt(t/1000,1)+'s  ·  '+fmt(a)+' m/s²';
  traceButton.setAttribute('aria-label','Open case '+c.seq+' in the explorer. '+traceValue.textContent);
  mountain.setAttribute('aria-label',channel.toUpperCase()+' · Case '+c.seq+' · '+traceValue.textContent);
}
function chooseTrace(evt){
  geometry=mountain.getBoundingClientRect();
  const x=(evt.clientX-geometry.left)/geometry.width*720,y=(evt.clientY-geometry.top)/geometry.height*408;
  let closestP,nearest,best=Infinity;
  for(const t of traces)for(const p of t.seq===activeId?t.pts:t.curve){
    const d=(x-p[0])**2+(y-p[1])**2;
    if(d<best){best=d;nearest=t;closestP=p}
  }
  if(!nearest)return;
  pauseAtlas();activeId=nearest.seq;atlasTime=closestP[2];markAtlas();squash(traceButton);
}
function pauseAtlas(remember=false){
  resumeFrom=remember?atlasTime:0;
  cancelAnimationFrame(frame);
  playing=false;play.disabled=false;play.title=remember?'Resume replay':'Replay selected signal';play.setAttribute('aria-label',play.title);
  play.innerHTML='<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M4 1.5v13L15 8Z"/></svg>';
}
function runAtlas(){
  if(playing){pauseAtlas(true);return}
  playing=true;play.title='Pause replay';play.setAttribute('aria-label',play.title);
  play.innerHTML='<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M3 2h3.8v12H3zm6.2 0H13v12H9.2z"/></svg>';
  const selected=traces.find(x=>x.seq===activeId),start=performance.now()-resumeFrom;
  let last=0;
  function move(ts){
    if(!playing)return;
    const at=ts-start;
    if(at-last>=40||last===0){atlasTime=at;markAtlas();last=at}
    if(at<selected.pts.at(-1)[2])frame=requestAnimationFrame(move);else{atlasTime=selected.pts.at(-1)[2];markAtlas();pauseAtlas()}
  }
  frame=requestAnimationFrame(move);
}
casesReady.then(ok=>{
  if(!ok){mountain.innerHTML='<p>Trace data unavailable. The benchmark tables remain available below.</p>';return}
  $('#openStory').disabled=play.disabled=false;
  $('#openStory').onclick=()=>{pauseAtlas();comparison(false);popup.showModal()};
  mountain.setAttribute('tabindex','0');mountain.setAttribute('aria-describedby','traceHelp');
  buildAtlas();
  const sizing=new ResizeObserver(()=>{geometry=mountain.getBoundingClientRect();markAtlas()});sizing.observe(mountain);
  let dragging=false;
  mountain.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0)return;
    mountain.setPointerCapture(e.pointerId);
    const dot=$('#hotspot').getBoundingClientRect();
    if(Math.hypot(e.clientX-dot.x-dot.width/2,e.clientY-dot.y-dot.height/2)>14)chooseTrace(e);else pauseAtlas();
    dragging=true;
  };
  mountain.onpointermove=e=>{
    if(!dragging||!mountain.hasPointerCapture(e.pointerId))return;
    const series=traces.find(x=>x.seq===activeId).pts;
    const box=mountain.getBoundingClientRect();
    const x=720*(e.clientX-box.left)/box.width;
    atlasTime=closest(series,p=>Math.abs(p[0]-x))[2];markAtlas();
  };
  mountain.onlostpointercapture=()=>dragging=false;
  traceButton.onclick=()=>{pauseAtlas();layer=channel;chooseGroup('copy',activeId)};
  mountain.onkeydown=e=>{
    if(e.key==='Enter'){traceButton.click();return}
    if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;
    e.preventDefault();pauseAtlas();
    const pos=traces.findIndex(t=>t.seq===activeId),pts=traces[pos].pts;
    if(e.key==='ArrowUp'||e.key==='ArrowDown')activeId=traces[(pos+(e.key==='ArrowUp'?-1:1)+traces.length)%traces.length].seq;
    else{
      const i=pts.indexOf(closest(pts,p=>Math.abs(p[2]-atlasTime)));
      atlasTime=pts[Math.max(0,Math.min(pts.length-1,i+(e.key==='ArrowLeft'?-1:1)))][2];
    }
    markAtlas();
  };
  play.onclick=runAtlas;
  $('#traceDetails').onclick=()=>$('#traceNotes').showModal();
  $('#closeNotes').onclick=()=>$('#traceNotes').close();
  for(const b of $$('[data-signal]'))b.onclick=()=>{
    if(b.dataset.signal===channel)return;
    pauseAtlas();channel=b.dataset.signal;
    for(const x of $$('[data-signal]'))x.setAttribute('aria-pressed',String(x===b));
    buildAtlas();
  };
  new IntersectionObserver(entries=>{if(!entries[0].isIntersecting&&playing)pauseAtlas()}).observe(mountain);
});
