'use strict';
const $ = id => document.getElementById(id);
const {
  cases,
  study,
  agent,
  policy,
  states
} = bundle;
const outlines = {
  review:'M4 4h12v5M4 4v16h8M7 8h5M7 12h3M20 15a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm-1 3 3 3',
  ledger:'M4 4h16v16H4zM4 9h16M9 9v11m-5-6h16',
  models:'M9 3h6m-5 0v7l-6 9q-1 2 2 2h12q3 0 2-2l-6-9V3M7 15h10',
  audit:'M4 20V4m0 16h17M8 16v-4m5 4V6m5 10V9',
  export:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  scope:'M4 7h16v12H4zM8 7V4h8v3M4 12h16M10 12v2h4v-2',
  parcel:'M12 2 22 7v10l-10 5-10-5V7zM2 7l10 5 10-5M12 12v10M7 4.5l10 5V13',
  link:'M9 8 6 8a5 5 0 1 0 0 10h3m6 0h3a5 5 0 1 0 0-10h-3M7 13h10',
  files:'M6 3h8l5 5v13H6zM14 3v6h5M9 13h7m-7 4h4',
  path:'M5 9a3 3 0 1 0 0-6 3 3 0 1 0 0 6Zm14 12a3 3 0 1 0 0-6 3 3 0 1 0 0 6ZM8 6h7a3 3 0 0 1 0 6H9a3 3 0 0 0 0 6h7',
  memo:'M5 4h14v16H5zM9 2v4m6-4v4M9 11h6m-6 4h4',
  fork:'M12 21v-6q0-4-4-4H4m0 0 4-4m-4 4 4 4m4 0V3m0 0-4 4m4-4 4 4',
  clock:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 6v6l4 2',
  chip:'M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3'
};
const icon = name => `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="${outlines[name]}"/></svg>`;
document.querySelectorAll('nav button').forEach(b=>b.insertAdjacentHTML('afterbegin',icon(b.dataset.tab)));

const pct = x => (100 * x).toFixed(1) + '%';
const cls = ['Supports', 'Challenges', 'Unclear'];
const best = a => a.indexOf(Math.max(...a));
const chip = (s, text = states[s]) => `<span class="chip s${s}">${text}</span>`;
const bar = (f, alt = false) => `<div class="bar ${alt?'alt':''}"><i style="width:${100*f}%"></i></div>`;
const score = (n, f) => `<div class="score"><div class="row"><span>${n}</span><b>${pct(f)}</b></div>${bar(f)}</div>`;
const table = (heads, rows, focus = -1) => `<div class="scroll"><table><thead><tr>${heads.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${focus===i?'focus':''}">${r.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const tips = ['The verified records support this claim. Check the cited facts before making a decision.', 'The verified records challenge this claim. Check the cited facts before making a decision.', 'None of the current records settles this question. Ask the source for more information.', 'Two current records point in opposite directions. Ask the source to reconcile them.', 'The transaction has no unique item path. Confirm the disputed item before interpreting its records.'];
const foot = `<p class="foot">Fictional cases · Research prototype · Every finding requires human review. No payment actions.</p>`;
let page = 'review',
  pos = 0,
  frame = 5,
  opened = '',
  option = -1,
  live = false,
  available = false,
  trial = null,
  err = '',
  busy = false;
let modelIdx = 1,
  onlyErrors = true,
  rowIdx = 0,
  readerTask = 0;
const current = () => cases[pos];
const view = () => current().frames[frame];
const day = () => current().cutoff + frame - 5;

function notify(text) {
  $('status').textContent = text;
  setTimeout(() => $('status').textContent = '', 2800)
}
async function post(path, extra = {}) {
  const r = await fetch('/' + path, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      id: current().id,
      day: day(),
      ...extra
    })
  });
  if (!r.ok) throw Error('Local inference unavailable. Restart Start-Local.cmd and retry.');
  return r.json();
}

function nav(t) {
  page = t;
  document.body.dataset.page = t;
  document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===t)));
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active', b.dataset.tab === t));
  $('shell').innerHTML = t === 'review' ? review() : t === 'models' ? models() : t === 'ledger' ? ledger() : audit();
  if (t === 'ledger') drawLedger();
}

function review() {
  const c = current(),
    v = view();
  return `<aside class="rail"><div class="label row">Casebook <span>10 cases</span></div>${cases.map((x,i)=>`<button data-case="${i}" class="queue ${pos===i?'active':''}"><i class="dot s${x.frames[5].state}"></i><span><strong>${x.title}</strong><small class="mono">${x.id}</small></span></button>`).join('')}<a class="classic" href="classic/index.html">View classic demo ↗</a></aside>
  <main><div class="row top"><div><div class="label">Investigation &nbsp; / &nbsp; ${c.id}</div><h1>${c.title}</h1></div><button id="export" class="btn">${icon("export")} Export JSON</button></div>
  <div class="grid"><div class="stack"><section class="card hero"><div class="illustration" aria-hidden="true">${$("parcel-art").innerHTML}</div><div class="row"><span class="label">Buyer statement</span>${chip(v.state)}</div><div class="claim">“${c.claim}”</div><div class="tags"><span class="mono">${c.tx}</span><span class="sub">·</span> <span class="sub">Item ${c.item}</span><span class="sub">·</span><span class="sub">${c.docs.length} records</span></div></section>
  <section class="card evidence"><div class="row"><h2>${icon("path")}Evidence path</h2><button id="reset" class="link">Reset date ↺</button></div>
  <div class="flow">${[['Transaction',c.tx],['Item',c.item],['Reference',v.ref||'Missing'],['In scope',v.active.length+' of '+c.docs.length]].map(([k,val],i)=>`<div class="node">${icon(['scope','parcel','link','files'][i])}<small>${k}</small><b>${val}</b></div>`).join('<span class="line"></span>')}</div>
  <div class="row"><label for="date"><b>Review cutoff</b> &nbsp;<span id="day" class="mono">Day ${day()}</span></label><small>${frame===5?'Original date':'Simulated date'}</small></div>
  <input type="range" id="date" aria-valuetext="Day ${day()}" class="slide" min="0" max="8" step="1" value="${frame}"><div class="row"><small>Day ${c.cutoff-5}</small><small>Day ${c.cutoff+3}</small></div>
  <div class="recordsTitle"><b>Source records</b><span>${c.docs.length} total</span></div><div id="records">${records()}</div></section></div>
  <div class="stack"><section class="card dark" id="summary">${summary()}</section>
  <section class="card" id="what">${what()}</section>
  <section class="card" id="trace">${trace()}</section>
  <section class="card" id="agent">${agentCard()}</section></div></div>${foot}</main>`;
}

function records() {
  const c = current(),
    v = view();
  const rank = d => v.cites.includes(d.id) ? 0 : v.active.includes(d.id) ? 1 : 2;
  return `<div class="records">${[...c.docs].sort((a,b)=>rank(a)-rank(b)||b.day-a.day).map(d=>{
    const valid=rank(d)<2,s=d.direction,p=best(d.prob);
    return `<div class="record ${opened===d.id?'selected':''}"><button data-record="${d.id}" aria-expanded="${opened===d.id}"><span class="mono docID">${d.id}</span><span class="desc">${d.note}<small>Day ${d.day} · ${d.source} · ${v.reasons[d.id]}</small></span>${valid?chip(s,cls[s]):chip(2,'Excluded')}<span aria-hidden="true">${opened===d.id?'−':'+'}</span></button>${opened===d.id?`<div class="detail"><div class="mono">${d.tx} / ${d.ref} · ${d.verified?'Verified':'Unverified'}${d.replaces?' · Replaces '+d.replaces:''}</div><p>Structured fact &nbsp;<code>${d.fact}</code></p><p><b>MiniLM text prediction</b> &nbsp; ${cls[p]} · ${pct(d.prob[p])} score</p>${bar(d.prob[p],true)}<p>${s!==p?'The text model disagrees with the structured fact. ':''}Only structured facts from eligible records count.</p></div>`:''}</div>`;
  }).join('')}</div>`;
}

function summary() {
  const v = view();
  return `<div class="row"><span class="label">${icon("memo")}Reviewer brief</span>${chip(v.state)}</div><h2>${['Verify the finding','Verify the finding','Request evidence','Reconcile records','Check the link'][v.state]}</h2><p>${tips[v.state]}</p><div class="tags"><small>Decisive records</small>${v.cites.length?v.cites.map(id=>`<button class="chip" data-record="${id}">${id} ↗</button>`).join(''):'<small>None</small>'}</div>`;
}

function what() {
  const v = view(),
    opts = v.options;
  return `<h2>${icon("fork")}What would change this?</h2>${opts.length?`<p>Minimum evidence needed</p><div class="tags">${opts[0].requests.map((k,i)=>`<strong>${i+1}. ${k}</strong>`).join('<br>')}</div><p>Preview a possible response. The original case stays unchanged.</p>
    ${opts.map((a,i)=>`<button data-opt="${i}" aria-pressed="${option===i}" class="option ${option===i?'active':''}"><span class="choice">${a.assumption}</span>${chip(a.state)}</button>`).join('')}
    ${option>=0?`<div class="notice"><b>Simulation only</b><p>${states[v.state]} → ${states[opts[option].state]}</p>${opts[option].replaces?'SIM replaces '+opts[option].replaces+'. ':''}Citations &nbsp;${opts[option].cites.join(', ')}. Original records preserved.</div>`:''}`:`<p>${v.state<2?'The current records already point in one direction. Inspect the source or change the date to check for revisions.':'No conclusive result within the two-request limit at this cutoff.'}</p>`}`;
}

function trace() {
  return `<h2>${icon("clock")}Investigation trace</h2>${view().trace.map((t,i)=>`<div class="trace"><span>${i+1}</span><div><strong>${t.tool}</strong><p>${t.detail}</p></div></div>`).join('')}`;
}

function agentCard() {
  const r = trial || (frame === 5 ? agent.demo[pos] : null),
    q = r?.runs.Graph;
  return `<div class="row"><h2>${icon("chip")}Qwen audit</h2><span class="chip">${trial?'Live result':r?'Recorded':'No replay'}</span></div>
  ${r?`<p>${r.tools.map(t=>t.tool+(t.matched?' ✓':' ×')).join(' → ')}</p><p>Model draft &nbsp; <b>${states[q.proposal.state]}</b> · ${q.proposal.cites.join(', ')||'No citations'}</p>
  <div class="notice ${r.accepted?'':'warn'}">${r.accepted?'Draft passed the evidence checks.':'Draft withheld · '+q.verdict}</div><p>${Math.round(q.ms+r.tools.reduce((s,t)=>s+t.ms,0))} ms · ${r.tools.length} lookup(s)</p>`:'<p>Restore the original date for the recorded audit.</p>'}
  ${available?`<button id="runAgent" class="btn wide" ${busy?'disabled':''}>${busy?'Running locally…':'Run agent locally'}</button>`:'<p>Live tool calls require the local Qwen runtime.</p>'}${err?`<p>${err}</p>`:''}`;
}

function changeDate(f) {
  frame = f;
  opened = '';
  trial = null;
  option = -1;
  err = '';
  $('date').value = f;
  $('date').setAttribute('aria-valuetext','Day '+day());
  $('day').textContent = 'Day ' + day();
  $('day').parentNode.nextElementSibling.textContent = f === 5 ? 'Original date' : 'Simulated date';
  const c = current(),
    v = view();
  document.querySelector('.hero .chip').outerHTML = chip(v.state);
  document.querySelector('.node:last-child b').textContent = v.active.length + ' of ' + c.docs.length;
  for (const fn of [summary, records, what, trace, agentCard]) $(fn === agentCard ? 'agent' : fn.name).innerHTML = fn();
}

function save() {
  const c = current(),
    {
      frames,
      ...base
    } = c;
  const payload = {
    synthetic: true,
    original: base,
    reviewDay: day(),
    finding: view(),
    hypothetical: option < 0 ? null : view().options[option],
    audit: trial || (frame === 5 ? agent.demo[pos] : null)
  };
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], {
    type: 'application/json'
  }));
  a.download = c.id + '-review.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}

let ledgerIdx = 0,
  ledgerDay = 4,
  events = examples[0][1];

function ledger() {
  return `<main class="lab"><div class="label">Payment replay &nbsp; / &nbsp; ${invoice.id}</div><h1>Was the buyer charged twice?</h1><p>A fixed-price order for $120.00. Trace each notification back to its operation before counting a debit.</p>
  <div class="grid"><section class="card"><h2>Event stream</h2><div class="row"><select id="scenario" aria-label="Replay scenario">${examples.map(([name],i)=>`<option value="${i}" ${i===ledgerIdx?'selected':''}>${name}</option>`).join('')}</select><button class="link" id="restart">Reset</button></div>
  <div class="row"><label for="ledgerDay">As of day <b id="eventDay">${ledgerDay}</b></label><small>Days 1–30</small></div>
  <input id="ledgerDay" class="slide" type="range" min="1" max="30" value="${ledgerDay}">
  <div class="tags">${[2,4,6].map(n=>`<button class="secondary" data-day="${n}">Day ${n}</button>`).join('')}</div></section>
  <section class="card dark" id="totals"></section></div>
  <section class="card"><div class="row"><h2>Source records</h2><span class="chip">Synthetic snapshot</span></div><div id="ledgerTable"></div>
  <p>AUTH records are holds in this simulator. CAPTURE and REFUND represent posted operations. Equal message IDs or operation IDs with matching payloads count once. A conflict blocks the totals.</p></section>
  <section class="card"><details><summary><b>Edit fictional events</b></summary>
  <p>One row per event, in order of day, message ID, event type, operation ID, invoice ID, currency, integer cents and parent capture ID. Put a dash in the final field unless the event is a refund. Use fictional data only.</p>
  <textarea class="mono" spellcheck="false" id="events" aria-label="Event rows" rows="8">${events.map(x=>x.join(',')).join('\n')}</textarea>
  <button class="btn" id="applyLedger">Recompute ledger</button><p role="alert" id="ledgerError"></p></details></section>
  <div class="notice">The ledger is a separate event-level check. It assumes one invoice, one currency and trusted input. Two full captures flag a possible duplicate. A later credit changes the balance while the capture history remains visible.</div>${foot}</main>`;
}

function drawLedger() {
  const r = reconcile(events, ledgerDay);
  const money = n => '$' + (n / 100).toFixed(2);
  $('eventDay').textContent = ledgerDay;
  $('ledgerDay').value = ledgerDay;
  $('totals').innerHTML = `<div class="label">Reconciliation</div><h2>${r.state}</h2>${r.blocked?`<p>${r.issues.join(' · ')}</p><p>Resolve the inconsistent records before using totals.</p>`:`<div class="row">${[['Gross',r.gross],['Credits',r.refund],['Net',r.net]].map(([k,x])=>`<div><small>${k}</small><h3>${money(x)}</h3></div>`).join('')}</div><p>${r.full} full-price capture(s) · invoice $120.00</p>`}`;
  $('ledgerTable').innerHTML = table(['Day', 'Message', 'Operation', 'Type', 'Invoice', 'Amount', 'Treatment'], r.lines.map((x, i) => [x.day, x.msg, x.ref, x.kind, events[i][4], events[i][5] + ' ' + (x.amount / 100).toFixed(2), x.reason]));
}

function applyLedger() {
  try {
    const rows = $('events').value.trim().split(/\r?\n/).map(line => line.split(',').map((x, i) => [0, 6].includes(i) ? Number(x.trim()) : x.trim()));
    reconcile(rows, ledgerDay);
    events = rows;
    drawLedger();
    $('ledgerError').textContent = 'Ledger updated in memory.';
  } catch (e) {
    $('ledgerError').textContent = e.message
  }
}

function documentSearch() {
  return `<section class="card"><h2>Find a passage</h2><p>Benchmark on 20 fictional queries and 15 in-scope documents from the 2.0 search set. One unrelated account is filtered out before ranking.</p>
  ${table(['Method','Top 1','Top 3','MRR'],Object.entries(bundle.search.summary).map(([k,v],i)=>[['BM25','MiniLM','Reciprocal rank fusion'][i],v.top1+' / 20',v.top3+' / 20',v.mrr]),1)}
  ${live?`<p>Search one fictional document on this computer. Use a text PDF, Markdown or UTF-8 text file under 2 MB. Search results cannot modify the evidence graph.</p>
  <div class="row" style="flex-wrap:wrap;margin-top:12px"><input type="file" aria-label="Local document" accept=".txt,.md,.pdf" id="docFile"><select id="method" aria-label="Retrieval method"><option value="dense">MiniLM</option><option value="bm25">BM25</option><option value="fusion">Rank fusion</option></select></div>
  <textarea id="query" aria-label="Search question" maxlength="200">Who signed for the delivery?</textarea>
  <div class="tags"><button class="btn" id="searchDoc">Search document</button><button class="secondary" id="exampleDoc">Try sample text</button></div><div id="matches" role="status"></div>`:`<p>Open Start-Local.cmd to search a text PDF, Markdown or plain text file. The offline preview includes the recorded results.</p>`}</section>`;
}
async function searchDoc(sample) {
  const target = $('matches'),
    q = $('query').value;
  const file = sample ? new File(['The courier collected the goods on Monday. The parcel travelled by rail. A local agent checked the address and logged an attempt. The first doorbell went unanswered. The depot held the box. On Tuesday the apartment concierge signed for the delivery and recorded it in the front desk register. The buyer has not collected it.'], 'example.txt') : $('docFile').files[0];
  if (!file || !q.trim() || file.size > 2000000) {
    target.textContent = 'Choose a file up to 2 MB and enter a question.';
    return
  }
  target.textContent = 'Searching locally…';
  try {
    const data = await new Promise((resolve, reject) => {
      const f = new FileReader();
      f.onload = () => resolve(f.result.split(',')[1]);
      f.onerror = reject;
      f.readAsDataURL(file)
    });
    const out = await post('search', {
      ext: file.name.split('.').pop().toLowerCase(),
      data,
      query: q,
      method: $('method').value
    });
    target.textContent = '';
    for (const match of out.matches) {
      const el = document.createElement('div');
      el.className = 'notice';
      const meta = document.createElement('b');
      meta.textContent = match.location + ' · BM25 #' + match.lexical + ' · MiniLM #' + match.dense;
      const body = document.createElement('p');
      body.textContent = match.text;
      body.style.overflowWrap = 'anywhere';
      el.append(meta, body);
      target.append(el)
    }
  } catch (e) {
    target.textContent = 'Unable to read this document. Use a shorter text document or an unlocked text PDF of up to 20 pages.'
  }
}

function models() {
  const {
    table: models,
    delta
  } = study;
  return `<main class="lab"><div class="label">Experiment 01 &nbsp; / &nbsp; Claim interpretation</div><h1>Can the reader understand a new note?</h1><p>120 held-out phrases · 10 familiar claims · 3 balanced classes · English, manually authored examples</p>
  <section class="card"><h2>Same notes, five readers</h2>${table(['Reader','Correct','Macro F1','Accuracy · 95% interval','P50 / P95 / P99 ms','Prompt tokens'],models.map(r=>[r.name,r.correct+' / 120',bar(r.macroF1)+pct(r.macroF1),r.interval.map(pct).join(' – '),r.percentiles?.join(' / ')||'Batched training',r.inputTokens?.reduce((a,b)=>a+b,0)||'—']),1)}
  <div class="notice">The rank-4 adapter got two additional notes right. The paired bootstrap interval for the accuracy difference spans ${(delta[0]*100).toFixed(1)} to +${(delta[1]*100).toFixed(1)} percentage points. The gain is inconclusive.</div>
  <p>MiniLM used 180 training and 60 validation pairs. The three generative models used a zero-shot prompt and one constrained output token per note. CPU timings include prompt processing with prefix reuse.</p></section>
  <div class="grid"><section class="card"><h2>Error explorer</h2><div class="row"><select id="chooseModel" aria-label="Model">${models.map((r,i)=>`<option value="${i}" ${i===modelIdx?'selected':''}>${r.name}</option>`).join('')}</select><label><input type="checkbox" id="errors" ${onlyErrors?'checked':''}> Errors only</label></div><div id="sample">${sample()}</div></section>
  <section class="card"><h2>Try the reader</h2><p>${live?'Enter a fictional English note. Only the first 64 tokens of the pair are used.':'Open Start-Local.cmd for custom notes. Explore recorded test phrases here.'}</p><select id="readerTask" aria-label="Claim">${cases.map((c,i)=>`<option value="${i}" ${readerTask===i?'selected':''}>${c.title}</option>`).join('')}</select><div id="readerContent">${reader()}</div></section></div>${documentSearch()}${foot}</main>`;
}

function sample() {
  const m = study.table[modelIdx],
    ids = m.ok.map((ok, i) => [ok, i]).filter(x => !onlyErrors || !x[0]).map(x => x[1]);
  rowIdx = (rowIdx + ids.length) % ids.length;
  const id = ids[rowIdx],
    r = study.rows[id],
    [claim, note] = r.text.split(' [SEP] ');
  return `<div class="row"><button id="prev" class="secondary">←</button><small>${rowIdx+1} / ${ids.length}</small><button id="next" class="secondary">→</button></div>
  <p>${claim}</p><div class="quote">“${note}”</div><div class="tags">Label ${chip(r.label,cls[r.label])} Prediction ${chip(m.predictions[id],cls[m.predictions[id]])}</div>
  <p style="margin-top:18px">Confusion matrix · rows are labels, columns are predictions</p>${table(['Label',...cls],m.confusion.map((row,i)=>[cls[i],...row]))}`;
}

function reader() {
  const c = cases[readerTask],
    rows = study.rows.filter(r => r.task === c.task);
  return `<p><strong>${c.claim}</strong></p>${live?`<textarea id="note" aria-label="Fictional evidence" maxlength="240">${rows[0].text.split(' [SEP] ')[1]}</textarea><button class="btn" id="infer">Analyze note</button>`:`<select aria-label="Held-out evidence" id="savedNote">${rows.map((r,i)=>`<option value="${i}">${r.text.split(' [SEP] ')[1]}</option>`).join('')}</select>`}
  <div id="probs">${live?'':probs(rows[0].adapter)}</div><p>Scores are uncalibrated. They never change a case finding.</p>`;
}

function probs(p) {
  return p.map((x, i) => score(cls[i], x)).join('')
}

function audit() {
  const b = agent.bound;
  return `<main class="lab"><div class="label">Experiment 02 &nbsp; / &nbsp; Evidence quality</div><h1>How much does the graph change?</h1><p>600 fictional packets · 12 scenarios · 10 dispute categories · 5 variations per combination</p>
  <section class="card"><h2>Finding and full citation set</h2>${table(['Retrieval policy','Exact match','Extra citation¹','Recall²','MRR²'],policy.metrics.map(m=>[m.name,bar(m.exact/m.n)+m.exact+' / '+m.n,m.extra,pct(m.recall),m.mrr.toFixed(3)]),4)}
  <p>¹ Packets citing at least one ineligible record. &nbsp; ² Computed only where decisive evidence exists. MRR measures the position of the first correct record.</p>
  <div class="notice">The full policy passed the designed rule checks. The generator uses structured fact codes and intentionally inserts misleading records. These numbers measure software behavior on the fixture set. They cannot predict real dispute accuracy.</div>
  <details><summary>Inspect the 12 scenarios</summary>${table(['50 packets per row','Dense','Graph only','Full policy'],policy.breakdown)}</details></section>
  <section class="card"><h2>Can the agent cite the right records?</h2><p>The same ${agent.n} packets, one Qwen2.5 0.5B model and three contexts. A draft passes only when its finding and every citation match the verifier.</p>
  ${table(['Context','Passed','Unsupported ID¹','Input / output tokens','P50 / P95 / P99 ms'],Object.entries(agent.summary).map(([k,r])=>[k,r.accepted+' / '+agent.n,r.unsupported,r.tokens+' / '+r.output,r.ms.join(' / ')]))}
  <p>¹ Includes invalid index codes. Timings cover draft generation only. The planner chose the right source first ${agent.first} times and made ${agent.calls} lookups in total.</p>
  <div class="notice"><b>Second design · ${b.accepted} / ${b.n} passed</b><p>Qwen2.5 1.5B summarizes preclassified fact directions. The tool attaches every decisive ID. It picked the correct source on ${b.first} first attempts, with ${b.calls} lookups overall. Routing and generation took ${b.ms.join(' / ')} ms at P50 / P95 / P99.</p><p>This easier task also changes model size and prompting. It cannot isolate the effect of citation binding. Failed drafts are withheld.</p></div></section>
  <section class="card"><h2>Smallest evidence request</h2><p>Of ${policy.eligible} unresolved packets, ${policy.requests[0]} could become conclusive under one hypothetical request and ${policy.requests[1]} required two. These counts assume an authoritative response with a decisive fact or corrected mapping.</p>
  <button class="link" data-case="3">Explore the two-request refund case →</button></section>${foot}</main>`;
}
async function runAgent() {
  const id = pos,
    at = frame;
  busy = true;
  err = '';
  $('agent').innerHTML = agentCard();
  try {
    const result = await post('agent');
    if (pos === id && frame === at) trial = result
  } catch (e) {
    err = 'Inference failed. Check the local model files.'
  } finally {
    busy = false;
    if ($('agent')) $('agent').innerHTML = agentCard()
  }
}
document.addEventListener('click', async e => {
  const b = e.target.closest('button');
  if (!b) return;
  const {
    tab,
    case: idx,
    record,
    opt
  } = b.dataset;
  if (tab) {
    nav(tab);
    window.scrollTo(0, 0);
    return
  }
  if (idx !== undefined) {
    pos = +idx;
    frame = 5;
    opened = '';
    option = -1;
    trial = null;
    err = '';
    nav('review');
    window.scrollTo(0, 0);
    document.querySelector('.queue.active').scrollIntoView({
      inline: 'nearest',
      block: 'nearest'
    });
    return
  }
  if (record) {
    opened = opened === record ? '' : record;
    $('records').innerHTML = records();
    const selected = document.querySelector('.record.selected');
    if (b.closest('#summary') && selected) selected.scrollIntoView({
      block: 'center',
      behavior: 'smooth'
    });
    return
  }
  if (opt !== undefined) {
    option = option === +opt ? -1 : +opt;
    $('what').innerHTML = what();
    return
  }
  if (b.id === 'reset') changeDate(5);
  if (b.dataset.day) {
    ledgerDay = +b.dataset.day;
    drawLedger()
  }
  if (b.id === 'restart') {
    ledgerDay = 4;
    events = examples[ledgerIdx][1];
    nav('ledger')
  }
  if (b.id === 'applyLedger') applyLedger();
  if (b.id === 'export') save();
  if (b.id === 'searchDoc' || b.id === 'exampleDoc') await searchDoc(b.id === 'exampleDoc');
  if (b.id === 'runAgent') await runAgent();
  if (['next', 'prev'].includes(b.id)) {
    rowIdx += b.id === 'next' ? 1 : -1;
    $('sample').innerHTML = sample()
  }
  if (b.id === 'infer') {
    const note = $('note').value.trim();
    if (!note) {
      notify('Enter a fictional note first.');
      return
    }
    const target = $('probs');
    b.disabled = true;
    target.textContent = 'Reading locally…';
    try {
      const r = await post('read', {
        id: cases[readerTask].id,
        note
      });
      target.innerHTML = probs(r.scores)
    } catch (e) {
      target.textContent = 'Could not run the local reader.'
    } finally {
      b.disabled = false
    }
  }
});
document.addEventListener('input', e => {
  if (e.target.id === 'date') changeDate(+e.target.value)
});
document.addEventListener('input', e => {
  if (e.target.id === 'ledgerDay') {
    ledgerDay = +e.target.value;
    drawLedger()
  }
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.id === 'scenario') {
    ledgerIdx = +t.value;
    events = examples[ledgerIdx][1];
    ledgerDay = 4;
    nav('ledger')
  }
  if (t.id === 'chooseModel' || t.id === 'errors') {
    modelIdx = +$('chooseModel').value;
    onlyErrors = $('errors').checked;
    rowIdx = 0;
    $('sample').innerHTML = sample()
  }
  if (t.id === 'readerTask') {
    readerTask = +t.value;
    $('readerContent').innerHTML = reader()
  }
  if (t.id === 'savedNote') $('probs').innerHTML = probs(study.rows.filter(r => r.task === cases[readerTask].task)[+t.value].adapter)
});
nav('review');
if (location.hostname === '127.0.0.1') {
  fetch('/status').then(r => r.json()).then(r => {
    live = true;
    available = r.agent;
    $('mode').textContent = available ? 'Local models ready' : 'Local reader ready';
    nav(page)
  }).catch(() => {});
}
