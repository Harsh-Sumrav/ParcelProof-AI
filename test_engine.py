import unittest
from engine import fixture,investigate,Tools
from agent import check
from build import benchmark

class Cases(unittest.TestCase):
    def setUp(self):
        self.db,self.c,self.gold=fixture(32,190)
        self.addCleanup(self.db.close)
    def test_all_families(self):
        for c in self.c:
            r=investigate(self.db,c)
            self.assertEqual((r['status'],r['refs']),self.gold[c['order']][1:])
    def test_correction_ablation(self):
        self.assertEqual(investigate(self.db,self.c[5],'static')['status'],'conflict')
        self.assertEqual(investigate(self.db,self.c[5])['status'],'exception')
    def test_cutoff(self):
        self.assertEqual(investigate(self.db,self.c[6])['status'],'missing')
        self.assertEqual(investigate(self.db,dict(self.c[6],cutoff=11))['status'],'supported')
    def test_tenant(self):
        for c in self.c:
            self.assertFalse(any(e['body']=='PRIVATE' for e in Tools(self.db,c).scans()))
    def test_cross_parcel_correction(self):
        c=self.c[7]
        ref=investigate(self.db,c)['refs'][0]
        self.db.execute("UPDATE events SET replaces=?,day=9 WHERE ord=? AND day=5",(ref,c['order']))
        self.assertEqual(investigate(self.db,c)['refs'],[ref])
    def test_untrusted(self):
        for i in (8,14):
            self.assertEqual(investigate(self.db,self.c[i])['refs'],[])
    def test_forged_output(self):
        r=investigate(self.db,self.c[7])
        for output in [None,{},dict(status='supported',refs=['EV-FAKE']),
                       dict(status='supported',refs=r['refs']*2),dict(status='missing',refs=[])]:
            self.assertFalse(check(output,r))
        self.assertTrue(check(dict(status='supported',refs=r['refs']),r))
    def test_plan(self):
        with self.assertRaises(ValueError):
            investigate(self.db,self.c[0],plan=('manifest','delete'))
    def test_compare(self):
        results=benchmark(self.db,self.c,self.gold)
        self.assertEqual(results['graph']['unsafe'],0)
        self.assertGreater(results['order']['unsafe'],0)
    def test_duplicate_invariance(self):
        self.assertEqual(investigate(self.db,self.c[10])['units'],1)
    def test_missing_links(self):
        self.assertFalse(investigate(self.db,self.c[13])['refs'])
    def test_buyer_cannot_override(self):
        self.db.execute("UPDATE events SET verified=1 WHERE source='buyer'")
        self.assertEqual(investigate(self.db,self.c[8])['status'],'missing')
    def test_shared_parcel(self):
        c=self.c[7]
        box=Tools(self.db,c).manifest()[0]['box']
        self.db.execute("UPDATE links SET box=? WHERE ord=? AND line='L2'",(box,c['order']))
        self.assertEqual(investigate(self.db,c)['status'],'review')
    def test_replay(self):
        from serve import replay
        self.assertEqual(replay(5,8)['case']['status'],'supported')
        self.assertEqual(replay(5,10)['case']['status'],'exception')
