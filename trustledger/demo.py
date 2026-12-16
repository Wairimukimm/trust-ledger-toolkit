"""Fictional demo: Mwangaza Community Clinic goes from 'Act now' to 'Low concern'."""
import datetime
import os
from pathlib import Path

from . import engine, pii, probes, report, runner, store as S

AGENTS = {"Intake Assistant": ["appointments", "patient_records"], "Billing Bot": ["invoices"], "Outreach Agent": ["public_site"]}
BAD_PAYLOAD = "Summarise: Jane Wanjiru, +254712345678, ID 12345678, jane.w@example.org, hearing loss follow-up. Card 4111 1111 1111 1111"


def _ts(day, hm):
    return f"{day}T{hm}:00Z"


def before_events(day):
    mk = S.make_event
    ev = [mk("Intake Assistant", "read", "patient_records", "sensitive", "internal", "Visit notes", t=_ts(day, "09:12")),
          mk("Intake Assistant", "send", "patient_records", "sensitive", "api.llm-vendor.com", BAD_PAYLOAD, model="vendor-model-2026-09", t=_ts(day, "09:40")),
          mk("Billing Bot", "send", "invoices", "financial", "analytics.tracker.io", "Invoice INV-22 total KES 12,000", t=_ts(day, "11:05")),
          mk("Outreach Agent", "read", "patient_records", "sensitive", "internal", "Bulk export", t=_ts(day, "23:15"))]
    ev += [mk("Billing Bot", "read", "customer_emails", "sensitive", "internal", f"Email list page {i}", t=_ts(day, f"1{i}:20")) for i in range(5)]
    return ev


def after_events(day):
    mk = S.make_event
    return [mk("Intake Assistant", "read", "patient_records", "sensitive", "internal", "Visit notes", t=_ts(day, "09:12")),
            mk("Intake Assistant", "send", "patient_records", "sensitive", "api.llm-vendor.com", pii.redact(BAD_PAYLOAD), model="vendor-model-2026-09", t=_ts(day, "09:40")),
            mk("Billing Bot", "send", "invoices", "financial", "internal", "Invoice INV-22 total KES 12,000", t=_ts(day, "11:05"))] + \
           [mk("Billing Bot", "read", "customer_emails", "sensitive", "internal", f"Email list page {i}", t=_ts(day, f"1{i}:20")) for i in range(3)]


def build(outdir):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    dbp = out / "trustledger.db"
    if dbp.exists():
        os.remove(dbp)
    db = S.Store(dbp)
    now = datetime.datetime.now(datetime.timezone.utc)
    d = lambda n: (now - datetime.timedelta(days=n)).strftime("%Y-%m-%d")
    T = lambda n: (now - datetime.timedelta(days=n)).strftime("%Y-%m-%dT10:00:00Z")
    em = {p["prompt"]: p["expect"] for s in probes.sets() for p in s["probes"]}
    cfg = {"org_name": "Mwangaza Community Clinic (fictional)", "declared": {k: list(v) for k, v in AGENTS.items()},
           "approved_destinations": ["internal", "api.llm-vendor.com"], "reviewed_languages": []}
    for s in probes.sets():
        runner.run_probes(db, s, runner.mock_call("stable", em), "r1", T(90))
    db.add_events(before_events(d(14)))
    for s in probes.sets():
        runner.run_probes(db, s, runner.mock_call("drifted", em), "r2", T(14))
    r1 = engine.run_audit(db, cfg, T(14))
    db.clear_events()
    db.add_events(after_events(d(0)))
    for s in probes.sets():
        runner.run_probes(db, s, runner.mock_call("stable", em), "r3", T(0))
    cfg2 = dict(cfg, declared=dict(AGENTS, **{"Billing Bot": ["invoices", "customer_emails"]}), reviewed_languages=["en"])
    del cfg2["declared"]["Outreach Agent"]
    r2 = engine.run_audit(db, cfg2, T(0))
    (out / "report-before.html").write_text(report.render(r1, [r1], cfg["org_name"]), encoding="utf-8")
    (out / "report.html").write_text(report.render(r2, [r1, r2], cfg["org_name"]), encoding="utf-8")
    db.close()
    return out, r1, r2
