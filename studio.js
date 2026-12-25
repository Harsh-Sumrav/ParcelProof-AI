const studio=document.createElement('div')
document.querySelector('header strong').textContent='ParcelProof AI 2.0'
studio.id='studio';document.body.append(studio)
const liveButton=document.createElement('button')
liveButton.textContent='Live case';liveButton.id='liveButton';nav.prepend(liveButton)
function showStudio(){
 tab(false);hidePage();$('main').hidden=true;$('desk').classList.remove('on')
 liveButton.classList.add('on');studio.hidden=false
}
liveButton.onclick=showStudio
for(const b of [$('desk'),$('bench'),docs])b.addEventListener('click',()=>{studio.hidden=true;liveButton.classList.remove('on')})
const packet={order:'IN-4739',line:'L1',qty:1,zone:'Z7',day:10,
links:[['L1','P12',false],['L1','P45',true],['L2','P66',true]].map(([line,box,active])=>({order:'IN-4739',shop:'Atlas',line,box,active})),
events:[['A1','P12','RTS',2],['A2','P66','POD',4],['A3','P45','POD',6],['A4','P45','RTS',9,'A3'],['A5','P45','POD',7]].map(([id,box,code,day,replaces])=>({id,box,code,day,replaces,zone:'Z7',shop:'Atlas',order:'IN-4739',verified:id!=='A5',source:id==='A5'?'buyer':'carrier'}))}
const desc={supported:'Matching delivery evidence',missing:'No usable delivery proof',conflict:'Conflicting carrier events',exception:'Carrier exception',review:'Manual investigation',partial:'Only part of the order is covered',mismatch:'Delivery zone mismatch'}
const nextStep={supported:'Confirm recipient identity before resolving the claim.',missing:'Request the missing manifest or a verified receipt.',conflict:'Ask the carrier to reconcile incompatible events.',exception:'Check the replacement and return records before proceeding.',review:'Resolve the ambiguity in the source records.',partial:'Request a receipt for every remaining unit.',mismatch:'Confirm the destination privately with the carrier.'}
const colors={POD:'Delivered',RTS:'Returned',MOVE:'In transit',LOST:'Lost'}
const pct=v=>(v*100).toFixed(1)+'%'
studio.innerHTML=`<div class="row"><div><span class="cap">01 / Investigation workspace &nbsp; · &nbsp; synthetic data</span>
<h1>Did the monitor reach the buyer?</h1><p class="muted">A charger was delivered separately. The original monitor shipment was replaced.</p></div>
<div class="row"><button id="tour">Guided demo</button><button class="primary" id="exportLive">Export report ↓</button></div></div>
<div id="walk" hidden class="panel"></div>
<div class="workgrid"><div>
<section class="panel"><div class="row"><h2>Investigation brief</h2><button id="restart">Reset</button></div>
<label>Case description<textarea id="claim" rows="3">The charger arrived. Tracking says delivered, but I never received the replacement monitor.</textarea></label>
<div class="row"><label>Evidence cutoff · day <b id="dayNum">10</b><br><input type="range" min="1" max="12" value="10" id="asOf"></label>
<label>Units<br><input id="pieces" type="number" min="1" max="20" value="1" style="width:70px"></label></div>
<label style="display:block;margin:12px 0"><input id="withdraw" type="checkbox" checked> Apply the day 9 correction</label>
<label><input id="overlap" type="checkbox"> Link charger to contested line too</label>
<div class="note">The complaint is untrusted context. Only scoped carrier records can support delivery.</div>
<details><summary>Advanced · edit records</summary><p>Replace the example with synthetic JSON. Keep merchant Atlas and use one unit per parcel. Top-level controls override day and quantity. The two switches edit the demo records only.</p>
<textarea id="raw" style="height:240px;font:12px monospace"></textarea></details>
<button class="primary" style="width:100%;margin-top:14px" id="solve">Run investigation →</button>
<p id="issue" role="alert"></p></section>
<section class="panel"><h2>Related cases · sample C1</h2><small>Separate day 10 snapshot for parcel P45. Shared identifiers are leads only.</small>
${data.paths.map(path=>'<div class="note">'+path.map(([t,k])=>escapeText(t+' '+k)).join(' → ')+'</div>').join('')}</section>
<section class="panel"><h2>Analyst handoff</h2><textarea id="memo" placeholder="What needs independent verification?"></textarea>
<small>Included only in the downloaded report. Use invented details.</small></section></div>
<div><div id="finding" aria-live="polite"></div><section class="panel"><div class="row"><h2>Shipment graph</h2><small>Click a node to inspect</small></div>
<div id="diagram" style="overflow:auto"></div><div id="nodeinfo" class="note"></div>
<small>Green highlights cited evidence. Grey records are contextual. Unverified and future scans stay outside the graph.</small></section>
<section class="panel"><h2>Decision trace</h2><div id="steps"></div></section></div></div>
<section class="panel"><div class="row"><h2>2.0 · Evaluation notebook</h2><a href="https://github.com/Harsh-Sumrav/ParcelProof-AI">Source &amp; methods ↗</a></div>
<div class="numbers"><div><span class="cap">Intake / BANKING77</span><h1>${pct(data.bank.mlp.macro_f1)}</h1>Macro F1 · ${data.bank.test} test queries</div>
<div><span class="cap">Evidence reader</span><h1>${pct(data.pair.macro_f1)}</h1>Macro F1 · 15 unseen phrases</div>
<div><span class="cap">Correction ablation</span><h1>${data.challenge.static.exact} → ${data.challenge.full.exact}</h1>Exact / 600 synthetic cases</div></div>
<p>The public workspace executes the graph rules in your browser. Model scores come from saved experiments. Live neural inference runs in the local API.</p>
<p><a href="walkthrough.mp4">Watch the walkthrough</a> · <a href="https://github.com/Harsh-Sumrav/ParcelProof-AI/blob/main/EXPERIMENTS.md">Experiment methods</a></p>
<details><summary>Show errors, baselines and training curves</summary><pre>${escapeText(JSON.stringify({intake:data.bank,pair:data.pair,graph:data.challenge,rankFusion:data.rrf},null,2))}</pre></section>`
const plots=document.createElement('div')
plots.className='cols'
plots.innerHTML='<div><h2>Training loss by epoch</h2>'+[['Intake',data.bank.loss],['Evidence',data.pair.loss]].map(([name,v])=>`<b>${name} · ${v[0].toFixed(3)} → ${v.at(-1).toFixed(3)}</b><svg viewBox="0 0 360 64" style="display:block;width:100%;background:#f4f8fa;margin:6px 0"><polyline points="${v.map((x,i)=>[5+i*350/(v.length-1),59-54*x/v[0]].join(',')).join(' ')}" stroke="#007e75" stroke-width="2.5" fill="none"/></svg>`).join('')+
'<small>Each curve starts at its own first-epoch loss. Even low training loss can hide poor performance on new phrasing.</small></div><div style="overflow:auto"><h2>Evidence classifier errors</h2><small>True labels by row, predictions by column.</small><table><tr><th></th><th>Support</th><th>Contradict</th><th>Unclear</th></tr>'+
data.pair.confusion.map((row,i)=>'<tr><th>'+['Support','Contradict','Unclear'][i]+'</th>'+row.map((n,j)=>'<td style="background:'+(i===j?'#d8f4e9':'#fff4e7')+'">'+n+'</td>').join('')+'</tr>').join('')+
'</table><p>173 contradictory notes were labeled as support. These scores cannot approve a case.</p></div>'
studio.querySelector('.numbers').after(plots)
let snapshot
function drawGraph(r,inp){
 const layers=['Order','Line','Parcel','Scan'].map(prefix=>Array.from(new Set(r.edges.flatMap(([a,,b])=>[a,b]))).filter(n=>n.startsWith(prefix+' ')))
 const xy={},height=Math.max(138,Math.max(...layers.map(l=>l.length))*48+30)
 layers.forEach((list,j)=>list.forEach((n,i)=>xy[n]=[64+j*160,15+(i+.5)*(height-30)/list.length]))
 let lines=r.edges.map(([a,rel,b])=>{
   let [x,y]=xy[a],[u,v]=xy[b]
   return '<path fill="none" stroke="'+(rel==='corrects'?'#ce6842':'#adc2cc')+'" stroke-width="1.8" d="M'+x+' '+y+' Q'+((x+u)/2+(x===u?122:0))+' '+(y+v)/2+' '+u+' '+v+'"><title>'+rel+'</title></path>'
 }).join('')
 let nodes=Object.entries(xy).map(([n,[x,y]])=>{
   let id=n.split(' ')[1],active=r.refs.includes(id)&&n.startsWith('Scan ')
   return '<g tabindex="0" role="button" data-node="'+n+'" style="cursor:pointer"><rect x="'+(x-57)+'" y="'+(y-16)+'" width="114" height="32" rx="7" fill="'+(active?'#05695e':'#edf3f6')+'" stroke="#acc9cc"/><text x="'+x+'" y="'+(y+4)+'" fill="'+(active?'#fff':'#12354a')+'" font-size="12" text-anchor="middle">'+n.slice(0,17)+'</text></g>'
 }).join('')
 $('diagram').innerHTML=nodes?'<svg viewBox="0 0 660 '+height+'" style="min-width:565px;width:100%">'+lines+nodes+'</svg>':'No relationships available'
 $('nodeinfo').textContent='Contested line '+inp.line+' → '+(r.boxes.join(', ')||'no active shipment')+' → '+(r.refs.join(', ')||'no citation')
 for(const g of $('diagram').querySelectorAll('g')){
   const inspect=()=>{
     const n=g.dataset.node,ev=inp.events.find(e=>'Scan '+e.id===n&&e.shop==='Atlas'&&e.order===inp.order&&e.day<=inp.day&&e.verified&&e.source==='carrier')
     $('nodeinfo').textContent=ev?n+' · '+(colors[ev.code]||ev.code)+' · day '+ev.day+' · '+ev.zone+(ev.replaces?' · replaces '+ev.replaces:''):n+' · '+r.edges.filter(e=>e[0]===n).map(e=>e[1]+' '+e[2]).join(' / ')
   }
   g.onclick=inspect;g.onkeydown=e=>{if(e.key==='Enter')inspect()}
 }
}
function compute(){
 try{
 const c=JSON.parse($('raw').value);c.day=+$('asOf').value;c.qty=+$('pieces').value
 if(c.order==='IN-4739'){
   if(!$('withdraw').checked)c.events=c.events.filter(e=>e.id!=='A4')
   if($('overlap').checked)c.links.push({...packet.links[2],line:'L1'})
 }
 const r=graphCase(c)
 snapshot={synthetic:true,claim:$('claim').value,input:c,report:r}
 $('issue').textContent='';$('dayNum').textContent=c.day
 $('finding').innerHTML='<section class="panel" style="border-left:5px solid #0e8375"><div class="row"><span class="cap">Day '+c.day+' · human review required</span>'+pill(r.status,r.status==='supported')+'</div><h1>'+desc[r.status]+'</h1><p>'+nextStep[r.status]+'</p><b>Evidence IDs · '+(r.refs.join(', ')||'None')+'</b></section>'
 drawGraph(r,c)
 $('steps').innerHTML=r.trace.map((t,i)=>'<div class="event"><small>0'+(i+1)+'</small><div><b>'+t.agent+'</b><br>'+escapeText(t.detail)+'</div><small>'+t.tool+'</small></div>').join('')+'<details><summary>Excluded evidence ('+r.ignored.length+')</summary><pre>'+escapeText(JSON.stringify(r.ignored,null,2))+'</pre></details>'
 return true
 }catch(e){snapshot=null;$('issue').textContent='Cannot run. '+e.message;for(const id of ['finding','diagram','nodeinfo','steps'])$(id).textContent='';return false}
}
function setup(){
 $('raw').value=JSON.stringify(packet,null,2);$('asOf').value=10;$('pieces').value=1;$('withdraw').checked=true;$('overlap').checked=false;$('claim').value=$('claim').defaultValue;$('memo').value='';compute()
}
$('restart').onclick=setup;$('solve').onclick=compute
for(const id of ['asOf','pieces','withdraw','overlap'])$(id).oninput=compute
$('exportLive').onclick=()=>{
 if(!compute())return
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({...snapshot,notes:$('memo').value},null,2)],{type:'application/json'}));a.download='investigation.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
}
let slide=0
$('tour').onclick=()=>{
 if(slide===0)setup()
 const messages=['Day 6 · A verified delivery scan exists for the replacement. The charger belongs to another line.','Day 9 · The carrier retracts the delivery and returns the parcel. Select Scan A4 to inspect the correction.','Day 10 · Assigning the charger to both lines creates an ambiguity. The engine withholds citations and requests a packing list.']
 if(slide===3){$('walk').hidden=true;slide=0;$('tour').textContent='Guided demo';setup();return}
 $('asOf').value=[6,9,10][slide];$('overlap').checked=slide===2;compute()
 $('walk').hidden=false;$('walk').textContent=messages[slide++];$('tour').textContent=slide===3?'Finish tour':'Next step →'
}
if(location.host==='127.0.0.1:8765'){
 $('issue').insertAdjacentHTML('afterend','<label><input type="checkbox" id="qwen"> Include local Qwen audit</label><p><button id="reader">Run local ML review</button></p><pre id="audit"></pre>')
 $('reader').onclick=async()=>{
   if(!compute())return
   const before=JSON.stringify(snapshot)
   $('audit').textContent='Running local review…'
   try{
     const res=await fetch('/investigate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({claim:snapshot.claim,packet:snapshot.input,use_llm:$('qwen').checked})})
     const result=await res.json()
     if(!res.ok)throw Error(result.detail)
     $('audit').textContent=before===JSON.stringify(snapshot)?JSON.stringify({intake:result.intent_suggestions,review:result.independent_review,decision:'Human review required'},null,2):'Case changed. Run again.'
   }catch(e){$('audit').textContent='Check the local API and model. '+e.message}
 }
}
setup();showStudio()
