"""Re-implement Cormack, Clarke & Buettcher (SIGIR 2009), Eq. 1."""
import json,random
from pathlib import Path
ROOT=Path(__file__).parent
def fuse(a,b,k=60):
    scores={key:0 for key in a}
    for ranking in [a,b]:
        for rank,key in enumerate(ranking,1):scores[key]+=1/(k+rank)
    return sorted(scores,key=lambda key:(-scores[key],key))
def run():
    rows=json.loads((ROOT/'retrieval.json').read_text())['results']
    out={}
    for method in ['bm25','dense',1,10,60]:
        ranks=[]
        for row in rows:
            order=row[method] if isinstance(method,str) else fuse(row['bm25'],row['dense'],method)
            ranks.append(order.index(row['gold'])+1)
        out[str(method)]=dict(top1=ranks.count(1),mrr=round(sum(1/x for x in ranks)/len(rows),4))
    print(out)
    (ROOT/'fusion.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':run()
