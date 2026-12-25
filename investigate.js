/* Browser + Node: bounded, read-only investigation. No untrusted text becomes a tool. */
'use strict'
function graphCase(input,mode='full'){
 const {order,line,qty,zone,day,links,events}=input
 if(!Number.isInteger(qty)||qty<1||qty>20||!Number.isInteger(day)||!Array.isArray(events)||events.length>200||!Array.isArray(links)||links.length>80)throw Error('Invalid quantities or record limit')
 const valid=x=>typeof x==='string'&&/^[A-Za-z0-9_-]{1,40}$/.test(x)
 if(![order,line,zone].every(valid)||links.some(l=>![l.line,l.box,l.order].every(valid)||typeof l.active!=='boolean')||
 events.some(e=>![e.id,e.box,e.code,e.zone,e.order].every(valid)||!Number.isInteger(e.day)||typeof e.verified!=='boolean'||(e.replaces&&!valid(e.replaces))))throw Error('Check identifiers, dates and verified flags')
 const scoped=x=>x.shop==='Atlas'&&x.order===order
 const manifest=links.filter(x=>scoped(x)&&x.active)
 const records=events.filter(e=>scoped(e)&&e.day<=day)
 const graph=new Map(),edges=[],trace=[],ignored=[]
 function connect(x,rel,y){
   if(!graph.has(x))graph.set(x,[])
   graph.get(x).push([rel,y]);edges.push([x,rel,y])
 }
 for(const l of manifest){
   connect('Order '+order,'contains','Line '+l.line)
   connect('Line '+l.line,'ships in','Parcel '+l.box)
 }
 const trusted=records.filter(r=>r.source==='carrier'&&r.verified)
 for(const e of trusted){
   connect('Parcel '+e.box,'record','Scan '+e.id)
   if(e.replaces)connect('Scan '+e.id,'corrects','Scan '+e.replaces)
 }
 function walk(start,rel){return [...new Set((graph.get(start)||[]).filter(e=>e[0]===rel).map(e=>e[1]))]}
 function log(agent,tool,detail){trace.push({agent,tool,detail})}
 const boxes=walk('Line '+line,'ships in')
 const ids=boxes.flatMap(b=>walk(b,'record'))
 const candidates=trusted.filter(e=>mode==='order'||ids.includes('Scan '+e.id))
 log('Planner','resolve_line',boxes.length+' active parcels')
 const missing=boxes.length===0
 const collision=manifest.some(x=>x.line!==line&&boxes.includes('Parcel '+x.box))
 const holds=[]
 if(collision||boxes.length>qty)holds.push('Ambiguous packing list')
 if(missing)log('Recovery','request_manifest','No active link. Request packing slip.')
 if(new Set(records.map(r=>r.id)).size!==records.length)holds.push('Duplicate event identifier')
 for(const r of records){
   if(!trusted.includes(r))ignored.push([r.id,'Untrusted origin'])
   else if(!candidates.includes(r))ignored.push([r.id,'Outside line'])
 }
 log('Provenance','scope_scans',candidates.length+' verified in scope, '+ignored.length+' excluded')
 let revoked=new Set()
 if(mode==='full'&&candidates.some(x=>x.replaces)){
   for(const r of candidates.filter(e=>e.replaces)){
     const prev=candidates.find(t=>t.id===r.replaces)
     if(!prev||prev.box!==r.box||prev.day>=r.day||revoked.has(prev.id))holds.push('Unresolved correction')
     else revoked.add(prev.id)
   }
   log('Reconciliation','follow_corrections',revoked.size+' earlier records withdrawn')
 }
 const seen=new Set(),delivery=new Set(),refs=[]
 let exception=false,mismatch=false
 for(const r of [...candidates].sort((a,b)=>a.day-b.day||a.id.localeCompare(b.id))){
   if(revoked.has(r.id)){ignored.push([r.id,'Superseded']);continue}
   if(r.code==='MOVE'){ignored.push([r.id,'In transit']);continue}
   const key=[r.box,r.code,r.zone].join(':')
   if(seen.has(key)){ignored.push([r.id,'Duplicate']);continue}
   seen.add(key)
   if(r.code==='POD'){
      if(r.zone===zone)delivery.add(r.box)
      else mismatch=true
   }else if(['LOST','RTS'].includes(r.code))exception=true
   else {holds.push('Unknown status');continue}
   refs.push(r.id)
 }
 const status=holds.length?'review':mismatch?'mismatch':exception?(delivery.size?'conflict':'exception'):
   delivery.size>=qty?'supported':delivery.size?'partial':'missing'
 log('Verifier','check_quantity',delivery.size+' / '+qty+' units with matching delivery scans')
 if(status==='conflict'||status==='mismatch')log('Escalation','request_carrier_audit','Conflicting or misdirected delivery evidence')
 if(status==='partial'||(status==='missing'&&!missing))log('Recovery','request_scan','Ask for missing item-level receipt')
 if(holds.length)log('Escalation','request_review',holds.join(', '))
 const citations=holds.length?[]:refs.sort()
 if(!citations.every(id=>candidates.some(e=>e.id===id)&&!revoked.has(id)))throw Error('Citation invariant')
 log('Reviewer','hold_for_human',status+' • '+citations.length+' validated citations')
 return {status,refs:citations,trace,ignored,edges,holds,units:delivery.size,boxes}
}
if(typeof module!=='undefined')module.exports=graphCase
