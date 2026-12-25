"""Local, query-only retrieval over scoped text. No document upload to a model provider."""
import json,hashlib,re,os
from pathlib import Path
from urllib.request import urlopen
from engine import bm25
from corpus import RECORDS,QUERIES

ROOT=Path(__file__).parent
CACHE=Path(os.environ.get('PP_CACHE',ROOT/'.models'))
FILES={'mini.onnx':('onnx/model_quantized.onnx','afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1'),
       'tokenizer.json':('tokenizer.json','da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0')}
def weights():
    CACHE.mkdir(exist_ok=True)
    for name,(remote,digest) in FILES.items():
        path=CACHE/name
        if not path.exists():
            with urlopen('https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/'+remote,timeout=120) as src:
                data=src.read()
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Unexpected model version')
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Bad model hash')

def chunks(path):
    path=Path(path)
    if path.stat().st_size>5_000_000:raise ValueError('Maximum file size is 5 MB')
    if path.suffix.lower()=='.pdf':
        from pypdf import PdfReader
        reader=PdfReader(path)
        if reader.is_encrypted or len(reader.pages)>40:raise ValueError('Use an unlocked PDF up to 40 pages')
        pages=[p.extract_text() or '' for p in reader.pages]
        blank=[i for i,p in enumerate(pages) if not p.strip()]
        if blank and len(blank)<=5:
            try:
                import pypdfium2 as pdfium
                import numpy as np
                from rapidocr_onnxruntime import RapidOCR
            except ImportError:
                raise ValueError('Install optional OCR requirements for scanned pages') from None
            ocr=RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
            pdf=pdfium.PdfDocument(str(path))
            try:
                for i in blank:
                    page=pdf[i]
                    image=page.render(scale=min(2,1800/max(page.get_size()))).to_numpy().copy()
                    lines,_=ocr(image)
                    pages[i]=' '.join(line[1] for line in lines or [])
                    page.close()
            finally:pdf.close()
        elif blank:raise ValueError('Limit scans to five image-only pages')
    elif path.suffix.lower() in ('.txt','.md'):pages=[path.read_text(encoding='utf8')]
    else:raise ValueError('Expected text, Markdown or PDF')
    rows=[]
    for i,page in enumerate(pages,1):
        for para in re.split(r'\n\s*\n',page):
            words=para.split()
            for j in range(0,len(words),55):
                rows.append(dict(id=f'p{i}-{len(rows)+1}',body=' '.join(words[j:j+70])))
                if len(rows)>300:raise ValueError('Too many chunks')
                if j+70>=len(words):break
    if not rows:raise ValueError('No extractable text. Scanned images need OCR.')
    return rows

class Index:
    def __init__(self,rows):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        weights()
        self.rows=rows
        t=Tokenizer.from_file(str(CACHE/'tokenizer.json'))
        self.tok=t.compile() if hasattr(t,'compile') else t
        opts=ort.SessionOptions();opts.intra_op_num_threads=4
        self.s=ort.InferenceSession(str(CACHE/'mini.onnx'),opts,providers=['CPUExecutionProvider'])
        self.matrix=self.embed([r['body'] for r in rows])
    def embed(self,texts):
        import numpy as np
        out=[]
        for i in range(0,len(texts),16):
            ids=[self.tok.encode(t).ids[:128] for t in texts[i:i+16]]
            x=np.array([list(v)+[0]*(128-len(v)) for v in ids],dtype=np.int64)
            mask=(x!=0).astype(np.int64)
            h=self.s.run(None,dict(input_ids=x,attention_mask=mask,token_type_ids=np.zeros_like(x)))[0]
            v=(h*mask[:,:,None]).sum(1)/mask.sum(1)[:,None]
            out.append(v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-9))
        return np.vstack(out)
    def query(self,q):
        sim=self.matrix@self.embed([q])[0]
        dense=[self.rows[i]['id'] for i in (-sim).argsort()]
        lex=[r['id'] for r in bm25(self.rows,q,limit=len(self.rows))]
        hybrid=sorted(dense,key=lambda k:-(1/(10+dense.index(k))+1/(10+lex.index(k))))
        return dict(bm25=lex,dense=dense,hybrid=hybrid)

def bench():
    rows=[dict(id=i,body=title+' • '+body) for i,(scope,title,body) in enumerate(RECORDS)
          if scope=='BL-41' and title!='Buyer message']
    idx=Index(rows)
    results=[dict(q=q,gold=gold,**idx.query(q)) for q,gold in QUERIES]
    metrics={}
    for name in ('bm25','dense','hybrid'):
        ranks=[r[name].index(r['gold'])+1 for r in results]
        metrics[name]=dict(top1=ranks.count(1),top3=sum(x<=3 for x in ranks),
                           mrr=round(sum(1/x for x in ranks)/len(ranks),3))
    print(metrics)
    (ROOT/'retrieval.json').write_text(json.dumps(dict(rows=rows,results=results,metrics=metrics),indent=2))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--file');p.add_argument('--query')
    a=p.parse_args()
    if a.file and a.query:
        rows=chunks(a.file)
        for key in Index(rows).query(a.query)['hybrid'][:3]:
            print(key,next(r['body'] for r in rows if r['id']==key))
    elif not a.file and not a.query:bench()
    else:p.error('Supply both --file and --query')
