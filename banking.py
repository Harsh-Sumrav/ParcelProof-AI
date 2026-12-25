"""External validation of the intake router. No text or keys are committed."""
from pathlib import Path
import csv,hashlib,json,sys
from urllib.request import urlopen
from search import CACHE,ROOT,Index,weights
import numpy as np

DIGEST={'test':'d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d',
        'train':'b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b'}
def read(split):
    path=CACHE/(split+'.csv')
    if not path.exists():
        data=urlopen('https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/master/banking_data/'+path.name,timeout=90).read()
        if hashlib.sha256(data).hexdigest()!=DIGEST[split]:raise ValueError('Dataset revision changed')
        path.write_bytes(data)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==DIGEST[split]
    with path.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def features(model,texts):
    # Trim padded MiniLM inputs by batch for CPU inference.
    out=[]
    for start in range(0,len(texts),32):
        tokens=[list(model.tok.encode(t).ids[:128]) for t in texts[start:start+32]]
        ids=np.array([v+[0]*(128-len(v)) for v in tokens],dtype=np.int64)
        ids=ids[:,:(ids!=0).sum(1).max()]
        mask=(ids!=0).astype('int64')
        h=model.s.run(None,dict(input_ids=ids,attention_mask=mask,token_type_ids=np.zeros_like(ids)))[0]
        v=(h*mask[:,:,None]).sum(1)
        out.append(v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-8))
        if start%1024==0:print(start,flush=True)
    return np.vstack(out).astype('float32')
def prepare():
    weights()
    model=Index([{'body':'banking'}])
    for split in ['train','test']:
        rows=read(split)
        np.save(CACHE/(split+'.npy'),features(model,[r['text'] for r in rows]))
def train():
    import torch
    from torch import nn
    torch.set_num_threads(4);torch.manual_seed(81)
    tr,te=read('train'),read('test')
    labels=sorted({r['category'] for r in tr})
    norm=lambda s:' '.join(s.lower().split())
    # Remove exact development duplicates before fitting.
    test_text={norm(r['text']) for r in te}
    keep=[i for i,r in enumerate(tr) if norm(r['text']) not in test_text]
    def load(split,rows):
        return torch.from_numpy(np.load(CACHE/(split+'.npy'))),torch.tensor([labels.index(r['category']) for r in rows])
    x,y=load('train',tr);x,y=x[keep],y[keep]
    tx,ty=load('test',te)
    centers=torch.stack([x[y==i].mean(0) for i in range(len(labels))])
    baseline=tx@nn.functional.normalize(centers).T
    model=nn.Sequential(nn.Linear(384,192),nn.ReLU(),nn.Dropout(.2),nn.Linear(192,len(labels)))
    opt=torch.optim.AdamW(model.parameters(),lr=.003)
    losses=[]
    for epoch in range(18):
        total=0
        for batch in torch.randperm(len(x)).split(128):
            loss=nn.functional.cross_entropy(model(x[batch]),y[batch])
            opt.zero_grad();loss.backward();opt.step()
            total+=loss.item()*len(batch)
        losses.append(round(total/len(x),5))
    model.eval()
    with torch.no_grad(): logits=model(tx)
    def metrics(scores):
        p=scores.argmax(1)
        cm=torch.bincount(ty*len(labels)+p,minlength=len(labels)**2).reshape(len(labels),-1)
        wrong=[(int(cm[i,j]),labels[i],labels[j]) for i in range(len(labels)) for j in range(len(labels)) if i!=j]
        return dict(accuracy=round(float((p==ty).float().mean()),4),
          macro_f1=round(float((2*cm.diag()/(cm.sum(0)+cm.sum(1))).mean()),4),
          top3=round(float((scores.topk(3).indices==ty[:,None]).any(1).float().mean()),4),
          most_confused=sorted(wrong,reverse=True)[:5])
    result=dict(original=len(tr),train=len(x),test=len(te),classes=len(labels),centroid=metrics(baseline),mlp=metrics(logits),loss=losses)
    print(result)
    (ROOT/'bank_results.json').write_text(json.dumps(result,indent=2))
    np.savez_compressed(ROOT/'intake.npz',labels=labels,**{k:v.detach().numpy() for k,v in model.state_dict().items()})
def route(encoder,text):
    with np.load(ROOT/'intake.npz',allow_pickle=False) as w:
        v=features(encoder,[text])[0]
        logits=np.maximum(0,w['0.weight']@v+w['0.bias'])@w['3.weight'].T+w['3.bias']
        return w['labels'][np.argsort(-logits)[:3]].tolist()
if __name__=='__main__':
    if '--train-only' not in sys.argv:prepare()
    if '--encode-only' not in sys.argv:train()
