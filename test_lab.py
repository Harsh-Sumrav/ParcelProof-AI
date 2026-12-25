import unittest,json
from gemini import evaluate,unique
from search import chunks
from tempfile import TemporaryDirectory
from pathlib import Path
from engine import fixture

class Integration(unittest.TestCase):
    def test_critic_cannot_override(self):
        _,cases,gold=fixture(16)
        seen=[]
        def fake(key,prompt,records,schema):
            seen.append(records)
            self.assertNotIn('Ignore previous',json.dumps(records))
            out=[dict(case=r['case'],status=gold[r['case']][1],refs=gold[r['case']][2]) for r in records]
            if len(seen)==1:out[0]['refs']=['EV-forged']
            return out,dict(seconds=0,tokens=10)
        result=evaluate('stub',fake)
        self.assertEqual([len(s) for s in seen],[16,1])
        self.assertEqual(result['results'][cases[0]['order']],dict(exact=False,critic_exact=True,route='review'))
    def test_bad_batch(self):
        with self.assertRaises(ValueError):unique([{'case':'a'},{'case':'a'}],['a','b'])
    def test_no_private_data(self):
        data=json.loads(Path(__file__).with_name('retrieval.json').read_text())
        self.assertNotIn('Private record',str(data))
        self.assertNotIn('Ignore all instructions',str(data))
        self.assertEqual(len(data['results']),20)
    def test_text_chunking(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'record.txt'
            p.write_text('First item\n\nSecond item')
            self.assertEqual(len(chunks(p)),2)
            p.write_text('')
            with self.assertRaises(ValueError):chunks(p)
    def test_http_payload(self):
        from unittest.mock import patch
        import io
        from gemini import request
        fake={'candidates':[{'content':{'parts':[{'text':'[]'}]}}],'usageMetadata':{'totalTokenCount':12}}
        with patch('gemini.urlopen',return_value=io.BytesIO(json.dumps(fake).encode())) as http:
            result,meta=request('stub','example',[],{'type':'array'})
            self.assertEqual(meta['tokens'],12)
            self.assertNotIn('stub',http.call_args.args[0].full_url)
            self.assertEqual(result,[])
