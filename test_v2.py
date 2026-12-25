import unittest,json
from pathlib import Path
from connections import leads
from fusion import fuse
from api import triage,traverse
from banking import route
from pairs import rerank
from search import ROOT
import numpy as np
class Stub:
    class T:
        def encode(self,t):
            class Token:
                ids=[101,102]
            return Token()
    class S:
        def run(self,_,payload):
            return [np.ones((*payload['input_ids'].shape,384))]
    tok=T()
    s=S()
class V2(unittest.TestCase):
    def test_two_hops(self):
        rows=json.loads((ROOT/'relationships.json').read_text())
        paths=leads(rows,'C1',10)
        self.assertEqual([p[-1][1] for p in paths],['C2','C3'])
        self.assertEqual(len(paths[-1]),5)
    def test_kiosk(self):
        rows=[dict(shop='Atlas',case=str(i),device='D',day=1) for i in range(6)]
        self.assertEqual(leads(rows,'0',1),[])
    def test_fusion(self):
        self.assertEqual(fuse([1,2,3],[2,3,1])[0],2)
    def test_ood(self):
        self.assertIn('shipping specialist',triage('Where is my monitor?')[0])
    def test_intake_dimensions(self):
        self.assertEqual(len(set(route(Stub(),'test'))),3)
    def test_reader_dimensions(self):
        r=rerank(Stub(),'test',[dict(id='z',body='x')])
        self.assertTrue(0<=r[0]['support']<=1)
    def test_graph_boundary(self):
        base=dict(shop='Atlas',order='O1',box='B1')
        packet=dict(order='O1',line='L1',day=4,qty=1,zone='Z1',links=[dict(base,line='L1',active=True)],
            events=[dict(base,day=5,zone='Z1',code='POD',id='E',verified=True,source='carrier')])
        self.assertEqual(traverse(packet)['status'],'missing')
        packet['day']=5
        self.assertEqual(traverse(packet)['refs'],['E'])
    def test_pair_holdout(self):
        from pairs import TRAIN,TEST
        self.assertFalse(set(sum(TRAIN,[]))&set(sum(TEST,[])))
    def test_gemini_hold(self):
        r=json.loads((ROOT/'gemini_results.json').read_text())
        self.assertTrue(all(x['route']=='review' for x in r['results'].values() if not x['exact']))
