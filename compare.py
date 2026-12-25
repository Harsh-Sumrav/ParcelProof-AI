"""Second-pass prompt study. Fixed tool plan, shared prefix and short reference aliases."""
import json,sys,time
from agent import Reader,check
from engine import fixture,investigate
from build import ROOT,save
PROMPT="""Translate parcel events to JSON. Keys: status, refs. Cite every letter ID once. Use the examples.
No events -> {"status":"missing","refs":[]}
1 required, A delivered -> {"status":"supported","refs":["A"]}
2 required, A delivered -> {"status":"partial","refs":["A"]}
1 required, A lost -> {"status":"exception","refs":["A"]}
1 required, A delivered, B lost -> {"status":"conflict","refs":["A","B"]}
1 required, A wrong address -> {"status":"mismatch","refs":["A"]}
2 required, A delivered, B delivered -> {"status":"supported","refs":["A","B"]}
Unknown code or excess parcels -> {"status":"review","refs":[]}
Now translate this input: """

def compare(reader):
    db,cases,_=fixture(16)
    runs={}
    for c in cases:
        t=time.perf_counter()
        r=investigate(db,c)
        alias={};notes=[]
        for e in r['events']:
            if e['reason'] not in ('','Unknown code'):continue
            key=chr(65+len(alias))
            alias[key]=e['id']
            word={'POD':'delivered','RTS':'returned','LOST':'lost'}.get(e['code'],'unknown code')
            if e['zone']!=c['zone']:word='wrong address'
            notes.append(key+' '+word)
        if sum(x['active'] for x in r['links'])>c['qty']:notes.append('excess parcels')
        query=str(c['qty'])+' required, '+(', '.join(notes) or 'no events')
        raw,tokens=reader.ask(PROMPT+query,60)
        decoded=None
        if isinstance(raw,dict) and isinstance(raw.get('refs'),list) and all(isinstance(x,str) for x in raw['refs']):
            decoded=dict(raw,refs=[alias.get(k,'INVALID') for k in raw['refs']])
        run=dict(input=query,raw=raw,decoded=decoded,verified=check(decoded,r),
                 tokens=tokens,seconds=round(time.perf_counter()-t,2))
        runs[c['order']]=run
        print(c['order'],run,flush=True)
        save('comparison.json',runs)
    db.close()

if __name__=='__main__':
    compare(Reader(sys.argv[1]))
