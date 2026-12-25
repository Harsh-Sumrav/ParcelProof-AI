const nav=document.querySelector('nav'),docs=document.createElement('button')
docs.id='docs';docs.textContent='Document lab';nav.append(docs)
const page=document.createElement('div')
page.style='max-width:1100px;padding:30px 4%;margin:auto'
page.hidden=true;document.body.append(page)
function hidePage(){page.hidden=true;docs.classList.remove('on')}
$('desk').addEventListener('click',hidePage);$('bench').addEventListener('click',hidePage)
docs.onclick=()=>{tab(true);$('lab').hidden=true;$('bench').classList.remove('on');page.hidden=false;docs.classList.add('on')}
const ret=data.retrieval,cloud=data.gemini
const names={dense:'MiniLM vectors',bm25:'BM25 keywords',hybrid:'Hybrid fusion'}
page.innerHTML=`<div class="cap">Evidence retrieval / BL-41</div><h1>Which document answers the question?</h1>
<section class="panel"><h2>Search comparison</h2>
<p>20 hand-written questions · 14 eligible excerpts · one designated answer per query. Buyer messages and other merchants are filtered before indexing.</p>
<div class="bar">${Object.entries(names).map(([k,n])=>`<div class="node"><b>${n}</b><br>${ret.metrics[k].top1}/20 first · ${ret.metrics[k].top3}/20 top three<br><small>Mean reciprocal rank ${ret.metrics[k].mrr}</small></div>`).join('')}</div>
<p class="note">Qwen selected the intended citation in ${(data.ground||[]).filter(r=>r.exact).length} of ${(data.ground||[]).length} trials after MiniLM retrieval. The dense ranking alone performed better on this sample.</p>
<label class="cap" for="question">Recorded query</label><select style="width:100%" id="question">${ret.results.map((r,i)=>'<option value="'+i+'">'+escapeText(r.q)+'</option>').join('')}</select>
<div id="rankings"></div></section>
<section class="panel"><h2>Search a private file</h2><p>Use the loopback server for a new PDF, Markdown or text file. Text is processed locally and is never sent to Gemini. Use synthetic documents only. Maximum 5 MB. Scans require the optional local OCR extension.</p>
${location.host==='127.0.0.1:8765'?'<input id="docFile" type="file" accept=".pdf,.txt,.md"><input id="queryDoc" placeholder="Ask about this file" maxlength="500"><button id="runDoc" class="primary">Search locally</button><div id="answers"></div>':'<div class="note">Open Start-Documents.cmd in the project folder, then visit http://127.0.0.1:8765/ and select Document lab.</div>'}</section>`
function rank(){
 let r=ret.results[Number($('question').value)]
 $('rankings').innerHTML=Object.entries(names).map(([k,n])=>{
 let hit=r[k].indexOf(r.gold)+1
 return '<div class="note"><div class="row"><b>'+n+'</b>'+pill('Expected record at rank '+hit,hit===1)+'</div>'+r[k].slice(0,3).map((id,i)=>'<p>'+(i+1)+'. '+(id===r.gold?'<b>✓ </b>':'')+escapeText(ret.rows.find(x=>x.id===id).body)+'</p>').join('')+'</div>'
 }).join('')
}
$('question').onchange=rank;rank()
if($('runDoc'))$('runDoc').onclick=async()=>{
 const f=$('docFile').files[0],q=$('queryDoc').value.trim()
 if(!f||!q||f.size>5000000){$('answers').textContent='Select a file under 5 MB and enter a question.';return}
 $('answers').textContent='Reading and ranking passages…'
 try{
 let res=await fetch('/search',{method:'POST',body:f,headers:{'X-Query':encodeURIComponent(q),'X-Extension':f.name.slice(f.name.lastIndexOf('.')).toLowerCase()}})
 if(!res.ok)throw Error()
 $('answers').innerHTML=Object.entries(await res.json()).map(([k,rows])=>'<h3>'+(names[k]||'Advisory scores · delivery support only')+'</h3>'+rows.map(([id,s])=>'<div class="note">'+escapeText(id)+' · '+escapeText(s)+'</div>').join('')).join('')
 }catch{$('answers').textContent='Unable to read this file. Check the text layer, page limit and dependencies.'}
}
$('lab').insertAdjacentHTML('beforeend','<section class="panel"><h2>Gemini 3.1 Flash-Lite</h2>'+(cloud?
 '<p>'+Object.values(cloud.results).filter(x=>x.exact).length+' / 16 first-pass matches · '+cloud.calls.length+' batches</p><details><summary>Inspect the recorded API metrics</summary><pre>'+escapeText(JSON.stringify(cloud,null,2))+'</pre></details>':
 '<p>No live score recorded. Run Run-Gemini.cmd locally with a free-tier API key to benchmark the same 16 cases. Disagreements trigger a second review and remain held.</p>')+'</section>')
if(cloud){
 const entries=Object.entries(cloud.results)
 const exact=entries.filter(([,r])=>r.exact).length
 const panel=document.createElement('section')
 panel.className='panel'
 panel.innerHTML=`<div class="cap">Gemini 3.1 Flash-Lite · recorded benchmark</div><h2>Which cases needed a second look?</h2>
 <div class="bar"><div class="node"><b>${exact} / ${entries.length}</b><br>Exact on first pass</div>
 <div class="node"><b>${cloud.calls.reduce((s,x)=>s+x.seconds,0).toFixed(2)} s</b><br>Combined API time</div>
 <div class="node"><b>${cloud.calls.reduce((s,x)=>s+x.tokens,0).toLocaleString('en-US')}</b><br>Tokens across calls</div></div>
 <p>Exact means the status and every evidence ID matched the rules. Only synthetic day-10 cases were sent. A second pass cannot clear a flagged case.</p>
 ${entries.filter(([,r])=>!r.exact).map(([id,r])=>`<div class="note"><button data-id="${id}">${id} · ${cases.find(c=>c.order===id).scenario}</button> &nbsp; Second pass ${r.critic_exact?'matched':'disagreed'} · held for review</div>`).join('')}`
 $('lab').querySelector('h1').after(panel)
}

