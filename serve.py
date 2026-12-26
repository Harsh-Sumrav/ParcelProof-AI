"""Loopback-only model workbench. No access to arbitrary local files or remote APIs."""

import base64
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Timer

from compare import BASE
from fixtures import showcase
from learn import ROOT, Mini, json, np
from passages import extract, search
from review import alternatives, examine

CASES = {x["id"]: x for x in showcase()}
lock = Lock()
model = None
llm = None


class Handler(BaseHTTPRequestHandler):
    def send(self, code, data, mime="application/json"):
        payload = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(payload)

    def valid(self):
        return self.headers.get("Host") == self.server.address

    def do_GET(self):
        if not self.valid():
            return self.send(403, {})
        files = {
            "/": "index.html",
            "/index.html": "index.html",
            "/classic/index.html": "classic/index.html",
            "/classic/walkthrough.mp4": "classic/walkthrough.mp4",
            "/classic/EXPERIMENTS.md": "classic/EXPERIMENTS.md",
        }
        if self.path == "/status":
            return self.send(200, dict(agent=has_agent()))
        f = files.get(self.path)
        if not f:
            return self.send(404, {})
        self.send(
            200,
            (ROOT / f).read_bytes(),
            "video/mp4"
            if f.endswith("mp4")
            else "text/html; charset=utf-8"
            if f.endswith("html")
            else "text/plain; charset=utf-8",
        )

    def do_POST(self):
        global llm, model
        if (
            not self.valid()
            or self.headers.get("Origin") != "http://" + self.server.address
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send(403, {})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= (2700000 if self.path == "/search" else 4096):
                raise ValueError
            request = json.loads(self.rfile.read(n))
            if self.path == "/search":
                if not isinstance(request["query"], str):
                    raise ValueError
                with lock:
                    try:
                        passages = extract(
                            base64.b64decode(request["data"], validate=True), request["ext"]
                        )
                    except Exception:
                        raise ValueError("Cannot read document") from None
                    if model is None:
                        model = Mini()
                    return self.send(
                        200,
                        dict(matches=search(model, request["query"], passages, request["method"])),
                    )
            case = CASES[request["id"]]
            day = int(request["day"])
            if not 0 <= day < 100:
                raise ValueError
            case = dict(case, cutoff=day)
            if self.path == "/read":
                note = request["note"]
                if not isinstance(note, str) or not 1 <= len(note.strip()) <= 240:
                    raise ValueError
                with lock:
                    if model is None:
                        model = Mini()
                    s = case["claim"] + " [SEP] " + note
                    with np.load(ROOT / "adapter.npz") as p:
                        prob = model.predict([s], p)[0]
                    return self.send(200, dict(scores=prob.tolist(), tokens=len(model.tokenize(s))))
            if self.path == "/agent" and has_agent():
                from bound import load_model, render

                with lock:
                    if llm is None:
                        llm = load_model("model")
                    return self.send(200, render(llm, case))
            if self.path == "/review":
                return self.send(200, dict(**examine(case), options=alternatives(case)))
            return self.send(404, {})
        except (ValueError, KeyError, TypeError, OverflowError):
            self.send(400, {"error": "Invalid case input."})
        except Exception:
            self.send(500, {"error": "Local model unavailable. Check the runtime and checkpoint."})


def has_agent():
    import importlib.util

    return bool(importlib.util.find_spec("llama_cpp") and (BASE / "model.gguf").is_file())


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.address = "127.0.0.1:" + str(server.server_port)
    url = "http://" + server.address + "/"
    print(
        "ParcelProof local preview", url, "\nClose this window or press Ctrl+C to stop.", flush=True
    )
    if "--quiet" not in sys.argv:
        Timer(0.5, webbrowser.open, args=[url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
