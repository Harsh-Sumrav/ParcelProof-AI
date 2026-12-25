"""Single-analyst local API. No secrets, payments or cloud model access."""
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote
from pathlib import Path
from functools import lru_cache
from tempfile import TemporaryDirectory
import json,subprocess,os,threading,re
from search import Index,chunks,ROOT
from banking import route
from pairs import rerank
from serve import replay

app=FastAPI(title='ParcelProof',version='2.0')
@app.middleware('http')
async def local_only(request,call_next):
    from fastapi.responses import PlainTextResponse
    allowed={'127.0.0.1:8765','localhost:8765'}
    if request.headers.get('host') not in allowed or request.headers.get('origin') not in (
        None,'http://127.0.0.1:8765','http://localhost:8765'):
        return PlainTextResponse('Local only',403)
    if request.method=='POST' and not 0<int(request.headers.get('content-length') or 0)<=5000000:
        return PlainTextResponse('Upload limit',413)
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    return response

@app.get('/')
def root():return FileResponse(ROOT/'index.html')
@app.get('/walkthrough.mp4')
def video():return FileResponse(ROOT/'walkthrough.mp4')
@app.get('/replay')
def playback(i:int,day:int):
    if not(0<=i<16 and 1<=day<=12):raise HTTPException(400)
    return replay(i,day)
@lru_cache(maxsize=1)
def encoder():return Index([dict(body='parcel')])

def analyse(path,q):
    rows=chunks(path)
    index=Index(rows)
    order=index.query(q)
    docs={r['id']:r['body'] for r in rows}
    top=[dict(id=k,body=docs[k]) for k in order['dense'][:3]]
    scores=rerank(index,q,top)
    ret={k:[[key,docs[key]] for key in keys[:3]] for k,keys in order.items()}
    if re.search(r'\b(deliver\w*|receiv\w*|handed|arriv\w*)\b',q,re.I):
        ret['advisory evidence scores']=[[s['id'],s['label']+' · support score '+str(s['support'])] for s in scores]
    return ret

@app.post('/search')
async def search(req:Request):
    from starlette.concurrency import run_in_threadpool
    ext=req.headers.get('x-extension')
    q=unquote(req.headers.get('x-query',''))
    if ext not in ['.pdf','.txt','.md'] or not 0<len(q)<=500:raise HTTPException(400)
    with TemporaryDirectory() as d:
        path=Path(d)/('document'+ext)
        path.write_bytes(await req.body())
        try:return await run_in_threadpool(analyse,path,q)
        except Exception:raise HTTPException(422,'Check document text, OCR or local model installation') from None

class Case(BaseModel):
    claim:str=Field(min_length=1,max_length=500)
    packet:dict
    use_llm:bool=False

def traverse(packet):
    p=subprocess.run(['node','-e',"const f=require('./investigate.js');console.log(JSON.stringify(f(JSON.parse(require('fs').readFileSync(0,'utf8')))))"],
                     input=json.dumps(packet),text=True,cwd=ROOT,capture_output=True,timeout=8)
    if p.returncode:raise HTTPException(422,'Invalid packet')
    return json.loads(p.stdout)

def review(packet,report):
    # IDs and codes are bound by the graph. Free text cannot select a tool argument.
    return [[e['id'],e['box'],e['code'],e['zone']] for e in packet['events']
            if e['id'] in report['refs'] and e['shop']=='Atlas' and e['order']==packet['order']
            and e['source']=='carrier' and e['verified'] and e['day']<=packet['day']]

@lru_cache(maxsize=1)
def llm():
    from agent import Reader
    return Reader(os.environ['PP_GGUF'])
lock=threading.Lock()
def planner(packet,report):
    """Bounded local agent selects an audit tool, then generates cited JSON."""
    from agent import check
    if not os.environ.get('PP_GGUF'):raise HTTPException(409,'Set PP_GGUF to the local model path first')
    tools={'counts':dict(required=packet['qty'],delivered=report['units']),
           'withdrawals':[k for k,v in report['ignored'] if v=='Superseded'],
           'ambiguities':report['holds']}
    rows=review(packet,report)
    with lock:
        reader=llm()
        obj,t=reader.ask('Choose one audit. Return {"tool":"counts"} or withdrawals or ambiguities. '+
                         json.dumps(dict(rows=rows,required=packet['qty'],excluded=len(report['ignored']))),30)
        name=obj.get('tool') if isinstance(obj,dict) else None
        fallback=not isinstance(name,str) or name not in tools
        if fallback:name='ambiguities' if report['holds'] else 'counts'
        obj,u=reader.ask('Classify a shipment. Rows are [ID,parcel,code,zone]. POD means delivered. '
          'RTS or LOST means exception. Return JSON with status (supported, missing, partial, exception, mismatch, conflict, review) and refs (all cited IDs). '
          +json.dumps({name:tools[name],'rows':rows,'qty':packet['qty'],'zone':packet['zone']}),100)
    return dict(tool=name,fallback=fallback,output=obj,agrees=check(obj,report),tokens=t+u)

def triage(claim):
    if re.search(r'\b(parcel|package|courier|tracking|shipment|monitor|laptop|charger|merchant delivery)\b',claim,re.I):
        return ['outside BANKING77 coverage — shipping specialist']
    return route(encoder(),claim)

class Intake(BaseModel):
    text:str=Field(min_length=1,max_length=500)

@app.post('/intake')
def intake(request:Intake):
    return {'candidates':triage(request.text)}

@app.post('/investigate')
def investigate(case:Case):
    with ThreadPoolExecutor(2) as pool:
        task=pool.submit(traverse,case.packet)
        intake=pool.submit(triage,case.claim)
        r=task.result()
        result=dict(intent_suggestions=intake.result(),report=r,human_review=True)
    if case.use_llm:result['independent_review']=planner(case.packet,r)
    return result
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host=os.getenv('PP_BIND','127.0.0.1'),port=8765)
