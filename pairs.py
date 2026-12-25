"""Train a discriminative pair reader on joint query/passage representations.
Training and test vocabularies are separated by incident not by row."""
from banking import features
from search import Index,ROOT,CACHE
import json,random,numpy as np,sys

# Labels are relative to the proposition "this parcel reached its destination".
LABELS=['supports','contradicts','insufficient']
TRAIN=[
['Signed for at reception','Handed to the named customer','Delivery completed at front door','Parcel collected with valid pickup code','Recipient accepted the box','Left in secure mailroom with signature','Proof of delivery attached','Driver completed handover','Package delivered to authorized neighbour','Received by addressee'],
['Lost at sorting depot','Parcel returned to sender','Driver failed to deliver','Cancelled before dispatch','Order never left warehouse','Package stolen in transit','Delivery refused by buyer','Parcel destroyed during transit','Failed access to building','Carrier confirms no delivery'],
['Estimated delivery tomorrow','Shipment label created','Sorting completed','Courier assigned','In transit to local depot','Out for delivery','Status inquiry received','Insurance details requested','Photo awaiting verification','Pickup code issued']]
TEST=[
['Customer took possession at the counter','Handoff to concierge confirmed','Signed acknowledgment obtained','Consignee now has the goods','Locker opened and package retrieved'],
['Shipment went missing en route','Recipient turned the driver away','Consignment sent back to origin','Access denied on final attempt','Van left without handing over goods'],
['Courier is approaching','Awaiting clearance','Dispatch booked for next week','Sorting centre received container','Waiting for recipient signature']]
def examples(test):
    rnd=random.Random(773 if test else 91)
    sets=TEST if test else TRAIN
    for i in range(600 if test else 1800):
        q=rnd.choice(['Receipt recorded for','Status update on','Last-mile event for'] if test else ['Carrier record for','Tracking message for','Dispatch log for','Courier note for'])
        obj=rnd.choice(['smartwatch','blender','travel chair','gamepad'] if test else ['phone','laptop','battery','tent','jacket'])
        token=f'PK{rnd.randrange(100000,999999)}'
        query=f'Was the {obj} in parcel {token} delivered?'
        for j in range(3):
            yield (i,j,query,f'{q} {token}. {rnd.choice(sets[j])}.')
def encode():
    enc=Index([dict(body='start')])
    for part in ('train','test'):
        rows=list(examples(part=='test'))
        # A single encoder pass attends to both sequences with an explicit separator.
        data=features(enc,[q+' [SEP] '+p for _,_,q,p in rows])
        np.save(CACHE/('joint_'+part+'.npy'),data)
def train():
    import torch
    from torch import nn
    torch.manual_seed(17);torch.set_num_threads(3)
    x,z=[torch.from_numpy(np.load(CACHE/('joint_'+s+'.npy'))) for s in ('train','test')]
    y=torch.arange(len(x))%3
    net=nn.Sequential(nn.Linear(384,64),nn.ReLU(),nn.Dropout(.1),nn.Linear(64,3))
    optimizer=torch.optim.AdamW(net.parameters(),lr=.004)
    losses=[]
    for epoch in range(14):
        total=0
        for batch in torch.randperm(len(x)).split(96):
            loss=nn.functional.cross_entropy(net(x[batch]),y[batch])
            optimizer.zero_grad();loss.backward();optimizer.step()
            total+=float(loss.detach())*len(batch)
        losses.append(round(total/len(x),5))
    net.eval()
    with torch.no_grad():p=net(z).softmax(1).numpy()
    actual=np.arange(len(z))%3
    matrix=np.bincount(3*actual+p.argmax(1),minlength=9).reshape(3,3)
    # Rank the supporting passage, with shuffled ties.
    perm=np.random.default_rng(7).random((len(z)//3,3))*1e-9
    rank=1+(p[:,0].reshape(-1,3)[:,1:]+perm[:,1:]>p[::3,0,None]+perm[:,:1]).sum(1)
    rows=list(examples(True))
    error=[dict(note=rows[i][3],gold=LABELS[actual[i]],predicted=LABELS[p[i].argmax()]) for i in range(len(p)) if actual[i]!=p[i].argmax()]
    result=dict(train=len(x),test=len(z),groups=len(rank),distinct_test_phrases=15,
       labels=LABELS,confusion=matrix.tolist(),accuracy=float(matrix.trace()/matrix.sum()),
       macro_f1=float(np.mean(2*matrix.diagonal()/(matrix.sum(0)+matrix.sum(1)))),
       support_first=float(np.mean(rank==1)),mrr=float(np.mean(1/rank)),loss=losses,errors=error[:8])
    print(result)
    (ROOT/'pair_results.json').write_text(json.dumps(result,indent=2))
    np.savez_compressed(ROOT/'pair.npz',**{k:v.detach().numpy() for k,v in net.state_dict().items()})
def rerank(enc,query,rows):
    with np.load(ROOT/'pair.npz',allow_pickle=False) as w:
        x=features(enc,[query[:160]+' [SEP] '+r['body'] for r in rows])
        logits=np.maximum(0,x@w['0.weight'].T+w['0.bias'])@w['3.weight'].T+w['3.bias']
        scores=np.exp(logits-logits.max(1,keepdims=True))
        scores/=scores.sum(1,keepdims=True)
        return sorted([dict(id=r['id'],label=LABELS[v.argmax()],support=round(float(v[0]),4))
                       for r,v in zip(rows,scores)],key=lambda r:-r['support'])
if __name__=='__main__':
    if '--train-only' not in sys.argv:encode()
    if '--encode-only' not in sys.argv:train()
