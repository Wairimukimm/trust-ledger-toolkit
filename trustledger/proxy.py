"""Local audit proxy. Point an agent's AI base URL at it. Records hashes and data types, never raw payloads."""
import json
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import store as S

ROUTES = {"openai": ("api.openai.com", "https://api.openai.com"), "anthropic": ("api.anthropic.com", "https://api.anthropic.com")}
KEYS = {"content", "text", "prompt", "input", "system", "instructions"}
DROP = {"host", "content-length", "accept-encoding", "connection", "x-trustledger-agent", "x-trustledger-resource", "x-trustledger-class"}


def texts(o):
    if isinstance(o, str):
        return [o]
    if isinstance(o, list):
        return [t for x in o for t in texts(x)]
    if isinstance(o, dict):
        return [t for k, v in o.items() if k in KEYS or isinstance(v, (dict, list)) for t in texts(v)]
    return []


class Server(ThreadingHTTPServer):
    def server_close(self):
        super().server_close()
        self.store.close()


def make_server(db_path, host="127.0.0.1", port=8787, routes=None):
    srv = Server((host, port), Handler)
    srv.store, srv.routes, srv.on_event = S.Store(db_path), routes or ROUTES, None
    return srv


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _fail(self, code, msg):
        b = json.dumps({"error": msg}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _handle(self):
        name, _, rest = self.path.lstrip("/").partition("/")
        if name not in self.server.routes:
            return self._fail(404, "Unknown route. Use /openai/... or /anthropic/...")
        label, base = self.server.routes[name]
        body = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))
        try:
            obj = json.loads(body) if body else {}
        except ValueError:
            obj = {}
        h = self.headers
        headers = {k: v for k, v in h.items() if k.lower() not in DROP}
        req = urllib.request.Request(f"{base}/{rest}", data=body or None, method=self.command, headers=headers)
        try:
            r = urllib.request.urlopen(req, timeout=120)
            code, data, ctype = r.status, r.read(), r.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as ex:
            code, data, ctype = ex.code, ex.read(), ex.headers.get("Content-Type", "application/json")
        except Exception as ex:
            return self._fail(502, f"Upstream error: {ex}")
        try:
            model = json.loads(data).get("model")
        except (ValueError, AttributeError):
            model = None
        ev = S.make_event(h.get("X-TrustLedger-Agent", "unknown-agent"), "send", h.get("X-TrustLedger-Resource", "unspecified"),
                          h.get("X-TrustLedger-Class", "internal"), label, "\n".join(texts(obj)), model)
        self.server.store.add_events([ev])
        if self.server.on_event:
            self.server.on_event(ev)
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_POST = do_GET = _handle
