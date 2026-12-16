"""Local SQLite store. Raw payloads are never stored: only hashes and detected data types."""
import datetime
import hashlib
import json
import sqlite3
import threading
import uuid

from . import pii

SCHEMA = """CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, t TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS probe_results(run TEXT, t TEXT, probe_set TEXT, probe_id TEXT, lang TEXT, model TEXT, output TEXT, output_hash TEXT);
CREATE TABLE IF NOT EXISTS audit_runs(id TEXT PRIMARY KEY, t TEXT, score INTEGER, body TEXT);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);"""


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(text):
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()


def make_event(agent, action, resource, cls, dest, payload="", model=None, t=None):
    """Build a spec-conformant event. The payload is hashed and scanned, then discarded."""
    e = {"id": "evt_" + uuid.uuid4().hex[:10], "t": t or now(), "agent": agent, "action": action,
         "resource": resource, "class": cls, "dest": dest, "payload_hash": sha(payload),
         "pii_types": pii.pii_types(payload), "bytes": len(payload.encode())}
    if model:
        e["model"] = model
    return e


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def close(self):
        self.db.close()

    def add_events(self, evs):
        with self.lock:
            self.db.executemany("INSERT OR REPLACE INTO events VALUES(?,?,?)", [(e["id"], e["t"], json.dumps(e)) for e in evs])
            self.db.commit()

    def events(self):
        return [json.loads(b) for (b,) in self.db.execute("SELECT body FROM events ORDER BY t")]

    def clear_events(self):
        with self.lock:
            self.db.execute("DELETE FROM events")
            self.db.commit()

    def add_probe_results(self, rows):
        with self.lock:
            self.db.executemany("INSERT INTO probe_results VALUES(?,?,?,?,?,?,?,?)",
                                [(r["run"], r["t"], r["probe_set"], r["probe_id"], r.get("lang", "en"), r["model"], r.get("output", ""), r["output_hash"]) for r in rows])
            self.db.commit()

    def runs(self, probe_set):
        return self.db.execute("SELECT run, MIN(t), model FROM probe_results WHERE probe_set=? GROUP BY run ORDER BY MIN(t)", (probe_set,)).fetchall()

    def run_results(self, run, probe_set):
        rows = self.db.execute("SELECT probe_id, lang, model, output FROM probe_results WHERE run=? AND probe_set=?", (run, probe_set)).fetchall()
        return {"model": rows[0][2] if rows else "", "probes": {r[0]: r[3] for r in rows}, "rows": [{"probe_id": r[0], "lang": r[1], "output": r[3]} for r in rows]}

    def add_audit(self, a):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO audit_runs VALUES(?,?,?,?)", (a["id"], a["t"], a["score"], json.dumps(a)))
            self.db.commit()

    def history(self, limit=50):
        rows = self.db.execute("SELECT body FROM audit_runs ORDER BY t DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(b) for (b,) in rows][::-1]

    def meta(self, k, default=None):
        r = self.db.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r[0] if r else default

    def set_meta(self, k, v):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, v))
            self.db.commit()

    def token(self):
        t = self.meta("org_token")
        if not t:
            t = "anon-" + uuid.uuid4().hex[:12]
            self.set_meta("org_token", t)
        return t
