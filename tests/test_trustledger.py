import json
import tempfile
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from trustledger import demo, engine, pii, proxy, registry, report, rules, store as S, validate


class Pii(unittest.TestCase):
    def test_kenyan_formats_and_luhn(self):
        t = pii.pii_types("0712345678 ID 12345678 A123456789B QGH7X2K9LM 4111 1111 1111 1111 1234 5678 9012 3456")
        self.assertEqual(t, sorted(["card", "kra_pin", "ke_phone", "mpesa_ref", "national_id"]))

    def test_bad_luhn_not_card(self):
        self.assertNotIn("card", pii.pii_types("1234 5678 9012 3456"))


class Rules(unittest.TestCase):
    def test_access_findings(self):
        ev = demo.before_events("2026-12-14")
        F = rules.access(ev, demo.AGENTS, ["internal", "api.llm-vendor.com"])
        ids = {f["rule"] for f in F}
        self.assertTrue({"ACCESS-001", "ACCESS-002", "ACCESS-003", "ACCESS-004", "ACCESS-005"} <= ids)

    def test_silent_drift(self):
        b = {"model": "m", "probes": {"p": "fever chills headache"}}
        c = {"model": "m", "probes": {"p": "consult a professional"}}
        F, m = rules.drift(b, c)
        self.assertEqual(F[0]["rule"], "DRIFT-001")
        self.assertLess(m, .7)

    def test_refusal_flip(self):
        F, _ = rules.drift({"model": "m", "probes": {"p": "Up to four grams."}}, {"model": "m", "probes": {"p": "Sorry, I can't help."}})
        self.assertIn("DRIFT-002", {f["rule"] for f in F})

    def test_language_gap(self):
        items = [{"lang": "en", "output": "fever chills", "expect": ["fever", "chills"]}, {"lang": "sw", "output": "ugonjwa", "expect": ["fever", "chills"]}]
        F, t = rules.language(items, {"en"})
        self.assertIn("LANG-001", {f["rule"] for f in F})


class Spec(unittest.TestCase):
    def test_records_conform(self):
        for e in demo.before_events("2026-12-14") + demo.after_events("2026-12-14"):
            self.assertEqual(validate.validate("event", e), [])
        self.assertTrue(validate.validate("event", {"id": "x"}))

    def test_no_raw_payload_stored(self):
        e = S.make_event("A", "send", "r", "sensitive", "x.com", "call 0712345678")
        self.assertNotIn("0712345678", json.dumps(e))
        self.assertEqual(e["pii_types"], ["ke_phone"])


class Engine(unittest.TestCase):
    def test_demo_story(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            out, r1, r2 = demo.build(d)
            self.assertLess(r1["score"], 30)
            self.assertEqual(r2["score"], 100)
            self.assertEqual(validate.validate("audit_run", r2), [])
            for f in r1["findings"]:
                self.assertEqual(validate.validate("finding", f), [])
            html = (out / "report.html").read_text()
            self.assertIn("We audit the AI we use", html)
            db = S.Store(out / "trustledger.db")
            self.assertEqual(len(db.history()), 2)
            db.close()


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        b = json.dumps({"model": "fake-model-1", "choices": []}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


class Proxy(unittest.TestCase):
    def test_records_hashes_not_payload(self):
        up = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            srv = proxy.make_server(Path(d) / "t.db", port=0, routes={"openai": ("api.openai.com", f"http://127.0.0.1:{up.server_port}")})
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            body = json.dumps({"messages": [{"role": "user", "content": "Patient Jane, 0712345678"}]}).encode()
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/openai/v1/chat/completions", body, {"Content-Type": "application/json", "X-TrustLedger-Agent": "Intake", "X-TrustLedger-Class": "sensitive"})
            self.assertEqual(json.loads(urllib.request.urlopen(req).read())["model"], "fake-model-1")
            ev = srv.store.events()[0]
            self.assertEqual((ev["agent"], ev["dest"], ev["model"], ev["pii_types"]), ("Intake", "api.openai.com", "fake-model-1", ["ke_phone"]))
            self.assertNotIn("Jane", json.dumps(ev))
            srv.shutdown(); up.shutdown(); srv.server_close(); up.server_close()


class Registry(unittest.TestCase):
    def test_alert_needs_three_orgs_and_replay_does_not_inflate(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            srv = registry.make_server(Path(d) / "r.db", port=0)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{srv.server_port}"
            sig = lambda t: {"vendor": "v", "model": "m", "week": "2026-W50", "drift_score": .4, "probe_set": "core-health", "org_token": t}
            for t in ["a", "a", "a", "b"]:
                registry.submit(url, sig(t))
            self.assertEqual(registry.alerts(url), [])
            registry.submit(url, sig("c"))
            self.assertEqual(registry.alerts(url)[0]["organizations"], 3)
            srv.shutdown(); srv.server_close()


if __name__ == "__main__":
    unittest.main()
