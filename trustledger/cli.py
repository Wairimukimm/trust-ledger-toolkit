"""Command-line interface. Standard library only, so it installs on a clinic's single computer."""
import argparse
import datetime
import json
import sys
import webbrowser
from pathlib import Path

from . import SPEC_VERSION, __version__, demo as demo_mod, engine, pii, probes, proxy, registry, report, runner, store as S, validate

TTY = sys.stdout.isatty()
C = lambda code, s: f"\033[{code}m{s}\033[0m" if TTY else s
SEVC = {"high": "31;1", "med": "33;1", "low": "36", "ok": "32"}
TEMPLATE = {"org_name": "My Organization", "declared": {"Intake Assistant": ["appointments"]}, "approved_destinations": ["internal"],
            "reviewed_languages": [], "vendor": "openai", "registry": {"opt_in": False, "url": "http://127.0.0.1:8799"}}


def paths(a):
    h = Path(a.home)
    return h / "trustledger.json", h / "trustledger.db"


def load(a):
    cp, dp = paths(a)
    if not cp.exists():
        sys.exit("Not initialised here. Run: trustledger init")
    return json.loads(cp.read_text(encoding="utf-8")), S.Store(dp)


def banner():
    print(C("36;1", "\n  \u25c8 Trust Ledger") + C("2", f"  v{__version__} \u00b7 audit toolkit for AI in small organizations\n"))


def show(run):
    sc, col = run["score"], {"Low concern": "32;1", "Needs attention": "33;1", "Act now": "31;1"}[run["verdict"]]
    bar = "\u2588" * (sc // 5) + "\u2591" * (20 - sc // 5)
    print(f"  Score  {C(col, f'{sc:>3}/100')}  {C(col, bar)}  {C(col, run['verdict'])}\n")
    for f in run["findings"]:
        print(f"  {C(SEVC[f['severity']], f['severity'].upper().ljust(5))} {C('2', f['rule'].ljust(10))} {f['title']}")
    if not run["findings"]:
        print(C("32", "  No issues found."))
    print()


def cmd_init(a):
    cp, dp = paths(a)
    Path(a.home).mkdir(parents=True, exist_ok=True)
    if not cp.exists():
        cp.write_text(json.dumps(TEMPLATE, indent=2), encoding="utf-8")
    S.Store(dp)
    banner()
    print(f"  Created {cp} and {dp}\n  Edit the config, then run: trustledger ingest <log.json>\n")


def cmd_demo(a):
    banner()
    out, r1, r2 = demo_mod.build(a.out)
    print(C("1", "  Mwangaza Community Clinic (fictional): before fixes"))
    show(r1)
    print(C("1", "  After applying the fixes"))
    show(r2)
    print(f"  Reports written to {out}/report.html and {out}/report-before.html\n")
    if a.open:
        webbrowser.open((out / "report.html").resolve().as_uri())


def to_event(x):
    if "payload_hash" in x:
        return x
    return S.make_event(x["agent"], x.get("action", "read"), x["resource"], x.get("class", x.get("cls", "internal")), x.get("dest", "internal"), x.get("payload", ""), x.get("model"), x.get("t"))


def cmd_ingest(a):
    cfg, db = load(a)
    data = json.loads(Path(a.file).read_text(encoding="utf-8"))
    evs = [to_event(x) for x in (data["events"] if isinstance(data, dict) else data)]
    bad = [(e["id"], err) for e in evs for err in validate.validate("event", e)]
    if bad:
        sys.exit(f"Events do not conform to spec {SPEC_VERSION}: {bad[:3]}")
    db.add_events(evs)
    print(f"Ingested {len(evs)} events. Raw payloads were hashed and discarded.")


def cmd_probe(a):
    cfg, db = load(a)
    sets = probes.sets() if a.set == "all" else [probes.get(a.set)]
    if None in sets:
        sys.exit("Unknown probe set. Try: all, health, finance, education")
    em = {p["prompt"]: p["expect"] for s in probes.sets() for p in s["probes"]}
    t0 = S.now()
    run_id = "run-" + t0.replace(":", "")
    for s in sets:
        call = runner.mock_call(a.mock, em) if a.mock else (runner.anthropic_call(a.model, a.base_url or "https://api.anthropic.com") if a.vendor == "anthropic" else runner.openai_call(a.model, a.base_url or "https://api.openai.com"))
        rows = runner.run_probes(db, s, call, run_id, t0)
        print(f"  {s['id']}: {len(rows)} answers stored (model: {rows[0]['model']})")


def cmd_audit(a):
    cfg, db = load(a)
    run = engine.run_audit(db, cfg)
    if a.json:
        print(json.dumps(run, indent=2))
    else:
        banner()
        show(run)


def cmd_report(a):
    cfg, db = load(a)
    h = db.history()
    if not h:
        sys.exit("No audits yet. Run: trustledger audit")
    Path(a.out).write_text(report.render(h[-1], h, cfg.get("org_name", "Your organization")), encoding="utf-8")
    print(f"Wrote {a.out}")
    if a.open:
        webbrowser.open(Path(a.out).resolve().as_uri())


def cmd_history(a):
    cfg, db = load(a)
    h = db.history()
    banner()
    spark = "\u2581\u2582\u2583\u2584\u2585\u2586\u2587\u2588"
    print("  " + C("36", "".join(spark[min(7, r["score"] * 8 // 101)] for r in h)) + "\n")
    for r in h:
        print(f"  {r['t'][:10]}  {r['score']:>3}  {r['verdict']}")
    print()


def cmd_scan(a):
    text = Path(a.file).read_text(encoding="utf-8")
    found = pii.scan(text)
    banner()
    for n, m in found:
        # print(f"  {C('33', n.ljust(12))} {m[:2]}{'\u2022' * max(3, len(m) - 3)}{m[-1:]}")
        dots = "\u2022" * max(3, len(m) - 3)
        print(f"  {C('33', n.ljust(12))} {m[:2]}{dots}{m[-1:]}")
    print(f"\n  {len(found)} items found.\n" + (C("2", "  Redacted:\n") + pii.redact(text) if found else ""))


def cmd_proxy(a):
    cfg, db = load(a)
    srv = proxy.make_server(paths(a)[1], a.host, a.port)
    srv.on_event = lambda e: print(f"  {C('2', e['t'][11:19])} {e['agent']} \u2192 {e['dest']}  " + (C("31;1", "PII: " + ",".join(e["pii_types"])) if e["pii_types"] else C("32", "clean")))
    banner()
    print(f"  Proxy on http://{a.host}:{a.port}\n  Set your agent's base URL to .../openai or .../anthropic and send header X-TrustLedger-Agent.\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")


def cmd_registry(a):
    if a.action == "serve":
        srv = registry.make_server(a.db, a.host, a.port, a.k)
        print(f"Registry on http://{a.host}:{a.port} (alert threshold: {a.k} organizations)")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            return
    cfg, db = load(a)
    rc = cfg.get("registry", {})
    h = db.history()
    if rc.get("opt_in") and h and h[-1]["metrics"].get("mean_similarity") is not None:
        y, w, _ = datetime.date.today().isocalendar()
        r = db.runs("core-health")
        sig = {"vendor": cfg.get("vendor", "unknown"), "model": (r[-1][2] if r else "unknown"), "week": f"{y}-W{w:02d}",
               "drift_score": round(h[-1]["metrics"]["mean_similarity"], 3), "probe_set": "core-health", "org_token": db.token()}
        registry.submit(rc["url"], sig)
        print("Submitted anonymous signal:", json.dumps(sig))
    else:
        print("Registry sharing is off. Set registry.opt_in to true in the config to share anonymous signals.")
    for al in registry.alerts(rc.get("url", "http://127.0.0.1:8799")):
        print(C("31;1", f"  ALERT {al['vendor']} {al['model']} {al['week']}: {al['organizations']} organizations report drift"))


def main(argv=None):
    p = argparse.ArgumentParser(prog="trustledger", description="Audit the AI your organization uses.")
    p.add_argument("--home", default=".", help="folder holding trustledger.json and trustledger.db")
    p.add_argument("--version", action="version", version=f"trustledger {__version__} (spec {SPEC_VERSION})")
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("init", help="create config and local database").set_defaults(f=cmd_init)
    d = s.add_parser("demo", help="run the fictional clinic demo")
    d.add_argument("--out", default="trustledger-demo"); d.add_argument("--open", action="store_true"); d.set_defaults(f=cmd_demo)
    i = s.add_parser("ingest", help="load events from a JSON file"); i.add_argument("file"); i.set_defaults(f=cmd_ingest)
    pr = s.add_parser("probe", help="run probe sets (use --mock for offline)")
    pr.add_argument("--set", default="all"); pr.add_argument("--vendor", default="openai", choices=["openai", "anthropic"])
    pr.add_argument("--model", default="gpt-4o-mini"); pr.add_argument("--base-url"); pr.add_argument("--mock", choices=["stable", "drifted"]); pr.set_defaults(f=cmd_probe)
    au = s.add_parser("audit", help="run all checks"); au.add_argument("--json", action="store_true"); au.set_defaults(f=cmd_audit)
    r = s.add_parser("report", help="write the HTML report"); r.add_argument("--out", default="report.html"); r.add_argument("--open", action="store_true"); r.set_defaults(f=cmd_report)
    s.add_parser("history", help="score over time").set_defaults(f=cmd_history)
    sc = s.add_parser("scan", help="find personal data in a text file"); sc.add_argument("file"); sc.set_defaults(f=cmd_scan)
    px = s.add_parser("proxy", help="start the local audit proxy"); px.add_argument("--host", default="127.0.0.1"); px.add_argument("--port", type=int, default=8787); px.set_defaults(f=cmd_proxy)
    rg = s.add_parser("registry", help="drift registry"); rg.add_argument("action", choices=["serve", "sync"])
    rg.add_argument("--db", default="registry.db"); rg.add_argument("--host", default="127.0.0.1"); rg.add_argument("--port", type=int, default=8799); rg.add_argument("--k", type=int, default=3); rg.set_defaults(f=cmd_registry)
    a = p.parse_args(argv)
    a.f(a)
