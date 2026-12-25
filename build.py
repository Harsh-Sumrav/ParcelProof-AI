from engine import fixture,investigate
from pathlib import Path
from collections import Counter
import time,json,math,argparse,hashlib

ROOT=Path(__file__).parent
def save(name,obj):
    (ROOT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf8')

def benchmark(db,cases,gold):
    metrics={}
    for mode in ('bm25','order','static','graph'):
        count=Counter();dur=[];errors=Counter()
        for c in cases:
            scenario,label,refs=gold[c['order']]
            t=time.perf_counter_ns()
            r=investigate(db,c,mode)
            dur.append((time.perf_counter_ns()-t)/1e6)
            match=(r['status']==label and r['refs']==refs)
            count['exact']+=match
            count['status']+=r['status']==label
            count['unsafe']+=r['status']=='supported' and label!='supported'
            count['wrong_citations']+=len(set(r['refs'])-set(refs))
            if not match:errors[scenario]+=1
        metrics[mode]=dict(count,n=len(cases),p95_ms=round(sorted(dur)[math.ceil(.95*len(dur))-1],4),failures=dict(errors))
    return metrics

def build(model=None):
    db,cases,gold=fixture()
    metrics=benchmark(db,cases,gold)
    save('metrics.json',metrics)
    print(metrics,flush=True)
    examples=[dict(c,**investigate(db,c),scenario=gold[c['order']][0]) for c in cases[:16]]
    if model:
        from agent import Reader
        reader=Reader(model)
        runs={}
        with open(model,'rb') as f:
            digest=hashlib.file_digest(f,'sha256').hexdigest()
        for c in cases[:16]:
            run=reader.run(db,c)
            print(c['order'],run,flush=True)
            runs[c['order']]=run
            save('model_runs.json',dict(sha256=digest,runs=runs))
    path=ROOT/'model_runs.json'
    live=json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    replay=[[investigate(db,dict(c,cutoff=day)) for day in range(1,13)] for c in cases[:16]]
    from stress import stress
    noise=stress()
    save('stress.json',noise)
    cp=ROOT/'comparison.json'
    comparison=json.loads(cp.read_text(encoding='utf8')) if cp.exists() else {}
    extra={}
    from connections import leads
    extra['paths']=leads(json.loads((ROOT/'relationships.json').read_text()),'C1',10)
    for name,file in [('bank','bank_results'),('pair','pair_results'),('challenge','challenge'),('rrf','fusion')]:
        extra[name]=json.loads((ROOT/(file+'.json')).read_text(encoding='utf8'))
    for key,file in [('retrieval','retrieval.json'),('gemini','gemini_results.json'),('ground','grounding.json')]:
        if (ROOT/file).exists():extra[key]=json.loads((ROOT/file).read_text(encoding='utf8'))
    data=json.dumps(dict(cases=examples,metrics=metrics,model=live,replay=replay,noise=noise,comparison=comparison,**extra),ensure_ascii=False).replace('<',r'\u003c')
    if (ROOT/'template.html').exists():
        html=(ROOT/'template.html').read_text(encoding='utf8').replace('/*DATA*/',data)
        scripts='\n;\n'.join((ROOT/f).read_text(encoding='utf8') for f in ('lab.js','investigate.js','studio.js'))
        html=html.replace('</script></html>',scripts+'\n</script></html>')
        (ROOT/'index.html').write_text(html,encoding='utf8')
    db.close()
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--model')
    build(parser.parse_args().model)
