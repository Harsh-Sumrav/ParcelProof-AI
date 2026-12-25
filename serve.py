"""Single-user, loopback-only replay server. No arbitrary input records."""
import argparse,json
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import urlsplit,parse_qs
from engine import fixture,investigate
from build import ROOT

def replay(i,day,reader=None):
    db,cases,_=fixture(16)
    try:
        c=dict(cases[i],cutoff=day)
        return dict(case=dict(c,**investigate(db,c)),run=reader.run(db,c) if reader else None)
    finally:
        db.close()

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.headers.get('Host')!='127.0.0.1:8765' or self.headers.get('Origin')!='http://127.0.0.1:8765':
            return self.send_error(403)
        if self.path!='/search':return self.send_error(404)
        import tempfile
        from pathlib import Path
        from search import Index,chunks
        try:
            size=int(self.headers['Content-Length'])
            ext=self.headers['X-Extension']
            from urllib.parse import unquote
            query=unquote(self.headers['X-Query'])
            if not 0<size<=5000000 or ext not in ('.pdf','.txt','.md') or not 0<len(query)<=500:
                raise ValueError
            with tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/('input'+ext)
                path.write_bytes(self.rfile.read(size))
                rows=chunks(path)
            order=Index(rows).query(query)
            docs={r['id']:r['body'] for r in rows}
            content=json.dumps({name:[[k,docs[k]] for k in keys[:3]] for name,keys in order.items()}).encode()
        except Exception:
            return self.send_error(400,'Check PDF text layer, file size and local search dependencies')
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(content)
    def do_GET(self):
        if self.headers.get('Host')!='127.0.0.1:8765':
            return self.send_error(403)
        if self.headers.get('Sec-Fetch-Site','none') not in ('none','same-origin'):
            return self.send_error(403)
        url=urlsplit(self.path)
        if url.path=='/':
            content=(ROOT/'index.html').read_bytes()
            mime='text/html'
        elif url.path=='/replay':
            args=parse_qs(url.query)
            try:
                i=int(args['i'][0]);day=int(args['day'][0])
                if not 0<=i<16 or not 1<=day<=12:raise ValueError
            except (KeyError,ValueError):
                return self.send_error(400)
            content=json.dumps(replay(i,day,self.server.reader)).encode()
            mime='application/json'
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(content)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--model')
    model=parser.parse_args().model
    server=HTTPServer(('127.0.0.1',8765),Handler)
    from agent import Reader
    server.reader=Reader(model) if model else None
    print('Open http://127.0.0.1:8765/   Ctrl+C to stop',flush=True)
    server.serve_forever()
