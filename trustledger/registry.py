"""Drift registry: anonymous, opt-in signals. An alert needs k distinct organizations (default 3)."""
import json
import sqlite3
import statistics
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import validate

DRIFT_BELOW = 0.7


class Server(ThreadingHTTPServer):
    def server_close(self):
        super().server_close()
        self.db.close()


def make_server(db_path, host="127.0.0.1", port=8799, k=3):
    db = sqlite3.connect(str(db_path), check_same_thread=False)
    db.execute("CREATE TABLE IF NOT EXISTS signals(token TEXT, vendor TEXT, model TEXT, week TEXT, score REAL, probe_set TEXT, PRIMARY KEY(token,vendor,model,week,probe_set))")
    lock = threading.Lock()

    class H(BaseHandler):
        pass
    srv = Server((host, port), H)
    srv.db, srv.lock, srv.k = db, lock, k
    return srv


class BaseHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        if self.path != "/v1/signals":
            return self._send(404, {"error": "not found"})
        try:
            sig = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except ValueError:
            return self._send(400, {"error": "invalid JSON"})
        errs = validate.validate("signal", sig)
        if errs or set(sig) - set(validate.schema("signal")["properties"]):
            return self._send(400, {"error": "signal does not conform to spec", "details": errs})
        with self.server.lock:  # one signal per organization, vendor, model, week and probe set: a replay replaces, never inflates
            self.server.db.execute("INSERT OR REPLACE INTO signals VALUES(?,?,?,?,?,?)", (sig["org_token"], sig["vendor"], sig["model"], sig["week"], sig["drift_score"], sig["probe_set"]))
            self.server.db.commit()
        self._send(201, {"ok": True})

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/health":
            return self._send(200, {"ok": True})
        if u.path != "/v1/alerts":
            return self._send(404, {"error": "not found"})
        k = int(parse_qs(u.query).get("k", [self.server.k])[0])
        rows = self.server.db.execute("SELECT vendor, model, week, COUNT(DISTINCT token), group_concat(score) FROM signals WHERE score < ? GROUP BY vendor, model, week HAVING COUNT(DISTINCT token) >= ?", (DRIFT_BELOW, k)).fetchall()
        self._send(200, {"alerts": [{"vendor": v, "model": m, "week": w, "organizations": n, "median_similarity": round(statistics.median(float(x) for x in s.split(",")), 2)} for v, m, w, n, s in rows]})


def submit(url, sig):
    req = urllib.request.Request(url.rstrip("/") + "/v1/signals", json.dumps(sig).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=15).read())


def alerts(url):
    return json.loads(urllib.request.urlopen(url.rstrip("/") + "/v1/alerts", timeout=15).read())["alerts"]
