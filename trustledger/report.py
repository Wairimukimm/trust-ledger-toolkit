"""Single-file HTML report: score ring, findings, data-flow map, trend and public transparency notice."""
import datetime
import html

CSS = """:root{--bg:#f3f5f7;--ink:#15202b;--mut:#55667a;--line:#d3dbe3;--card:#fff;--acc:#0b5c6b;--accfg:#fff;--high:#b3261e;--med:#9a5b00;--low:#46607a;--ok:#1e7b4f;color-scheme:light}
@media(prefers-color-scheme:dark){:root{--bg:#0f161d;--ink:#e6edf3;--mut:#9bacbd;--line:#27333f;--card:#16202a;--acc:#5cc3d4;--accfg:#06232a;--high:#ff8a80;--med:#f0b35a;--low:#9db4cc;--ok:#6fd1a0;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(800px 260px at 85% -40px,color-mix(in srgb,var(--acc) 14%,transparent),transparent) no-repeat,var(--bg);color:var(--ink);font:15px/1.55 "Public Sans",system-ui,sans-serif}
.w{max-width:960px;margin:0 auto;padding:30px 18px 60px}h1,h2,h3{font-family:Newsreader,Georgia,serif;margin:0}h1{font-size:40px;line-height:1.1}h2{font-size:22px}
.brand{display:flex;gap:14px;align-items:center}.logo{width:46px;height:46px}.note{color:var(--mut);font-size:13.5px;margin:4px 0 12px}
.top{display:flex;gap:26px;align-items:center;flex-wrap:wrap;margin:22px 0 8px}.top>div:nth-child(2){flex:1 1 280px}.v{font:600 20px Newsreader,Georgia,serif}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:0 0 10px;border-left:4px solid var(--low);break-inside:avoid}
.card.high{border-left-color:var(--high)}.card.med{border-left-color:var(--med)}.card.ok{border-left-color:var(--ok)}
.card h4{margin:0 0 4px;font-size:15px}.card p{margin:0;color:var(--mut);font-size:13.5px}.card .fix{color:var(--ink);margin-top:4px}
.chip{display:inline-block;font-size:11px;font-weight:600;padding:1px 8px;margin-right:8px;border-radius:10px;color:var(--card);background:var(--low)}
.high .chip{background:var(--high)}.med .chip{background:var(--med)}.ok .chip{background:var(--ok)}.rule{float:right;font:11px ui-monospace,monospace;color:var(--mut)}
section{margin-top:26px}section h3{border-bottom:1px solid var(--line);padding-bottom:4px;margin-bottom:10px}
.notice{display:flex;gap:14px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}.badge{width:64px;height:64px;flex:none}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{border:1px solid var(--line);padding:6px 8px;text-align:left}
@keyframes ring{from{stroke-dashoffset:314}}@media(prefers-reduced-motion:reduce){circle{animation:none!important}}
@media print{body{background:#fff}.card,.notice{break-inside:avoid}}"""
MODS = [("ACCESS", "Agent access"), ("PRIV", "Privacy"), ("DRIFT", "Model changes"), ("LANG", "Languages")]
SEV = {"high": "High", "med": "Medium", "low": "Low", "ok": "Pass"}
e = lambda s: html.escape(str(s))
COL = {"Low concern": "var(--ok)", "Needs attention": "var(--med)", "Act now": "var(--high)"}


def ring(sc, col):
    return (f'<svg width="120" height="120" viewBox="0 0 120 120" role="img" aria-label="Score {sc} of 100"><circle cx="60" cy="60" r="50" fill="none" stroke="var(--line)" stroke-width="10"/>'
            f'<circle cx="60" cy="60" r="50" fill="none" stroke="{col}" stroke-width="10" stroke-linecap="round" stroke-dasharray="314" stroke-dashoffset="{314 * (1 - sc / 100):.0f}" transform="rotate(-90 60 60)" style="animation:ring 1s ease-out"/>'
            f'<text x="60" y="68" text-anchor="middle" font-size="30" font-family="Newsreader,Georgia,serif" fill="currentColor">{sc}</text></svg>')


def card(f):
    fix = f'<p class="fix"><b>Fix:</b> {e(f["fix"])}</p>' if f.get("fix") else ""
    return f'<article class="card {f["severity"]}"><h4><span class="chip">{SEV[f["severity"]]}</span>{e(f["title"])}<span class="rule">{e(f["rule"])}</span></h4><p>{e(f["why"])}</p>{fix}</article>'


def flow(fl):
    if not fl:
        return ""
    A, D = sorted({x["agent"] for x in fl}), sorted({x["dest"] for x in fl})
    H = max(len(A), len(D)) * 40 + 10
    py = lambda i, m: 20 + (i * ((H - 40) / (m - 1)) if m > 1 else (H - 40) / 2)
    s = f'<svg viewBox="0 0 480 {H}" width="100%" style="max-width:560px" role="img" aria-label="Data flow map">'
    for x in fl:
        c, w, d = ("var(--high)", 3, "") if x["risky"] else ("var(--ok)", 2, ' stroke-dasharray="4 3"')
        s += f'<line x1="150" y1="{py(A.index(x["agent"]), len(A)):.0f}" x2="330" y2="{py(D.index(x["dest"]), len(D)):.0f}" stroke="{c}" stroke-width="{w}"{d}/>'
    s += "".join(f'<text x="146" y="{py(i, len(A)) + 4:.0f}" text-anchor="end" font-size="12" fill="currentColor">{e(a)}</text>' for i, a in enumerate(A))
    s += "".join(f'<text x="334" y="{py(i, len(D)) + 4:.0f}" font-size="12" fill="currentColor">{e(d)}</text>' for i, d in enumerate(D))
    return s + "</svg>"


def trend(hist):
    if len(hist) < 2:
        return ""
    n, pts = len(hist), []
    for i, h in enumerate(hist):
        pts.append((20 + i * (320 / (n - 1)), 78 - h["score"] * 0.55, h))
    line = " ".join(f"{x:.0f},{y:.0f}" for x, y, _ in pts)
    dots = "".join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="4" fill="var(--acc)"/><text x="{x:.0f}" y="{y - 9:.0f}" text-anchor="middle" font-size="11" fill="currentColor">{h["score"]}</text>' for x, y, h in pts)
    return f'<svg viewBox="0 0 360 90" width="100%" style="max-width:420px" role="img" aria-label="Score history"><polyline points="{line}" fill="none" stroke="var(--acc)" stroke-width="2"/>{dots}</svg>'


def render(run, hist, org="Your organization"):
    F, m, col = run["findings"], run["metrics"], COL[run["verdict"]]
    high = [f for f in F if f["severity"] == "high"]
    fixes = list(dict.fromkeys(f["fix"] for f in high if f["fix"]))[:5]
    _d = datetime.datetime.strptime(run["t"], "%Y-%m-%dT%H:%M:%SZ")
    date = f"{_d.day} {_d:%B %Y}"
    delta = f'<span class="note">was {hist[-2]["score"]}</span>' if len(hist) > 1 and hist[-2]["score"] != run["score"] else ""
    body = "".join(f'<section><h3>{n}</h3>{"".join(card(f) for f in F if f["rule"].startswith(p)) or card({"severity": "ok", "title": "No issues found", "why": "This check found nothing to act on.", "fix": "", "rule": p})}</section>' for p, n in MODS)
    lang = m.get("language") or {}
    ltab = "".join(f'<tr><td>{e(l)}</td><td>{v["recall"]:.0%}</td><td>{v["refusal"]:.0%}</td><td>{v["n"]}</td></tr>' for l, v in lang.items())
    nt = m["notice"]
    dests = ", ".join(nt["destinations"]) or "no outside services"
    res = ", ".join(r.replace("_", " ") for r in nt["resources"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Trust Ledger audit report: {e(org)}</title><style>{CSS}</style></head><body><div class="w">
<div class="brand"><svg class="logo" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="9" fill="var(--acc)"/><path d="M20 8l9 3.5v7c0 6-4 10.5-9 12.5-5-2-9-6.5-9-12.5v-7z" fill="none" stroke="var(--accfg)" stroke-width="2.2" stroke-linejoin="round"/><path d="M15.5 19.5l3.2 3.2 5.8-6" fill="none" stroke="var(--accfg)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg><div><h1>Audit report</h1><div class="note" style="margin:0">{e(org)} \u00b7 {date} \u00b7 Trust Ledger {run["tool_version"]} \u00b7 spec {m["spec"]}</div></div></div>
<div class="top">{ring(run["score"], col)}<div><div class="v" style="color:{col}">{run["verdict"]} {delta}</div><p style="margin:4px 0 0">{f"{len(high)} serious problem(s) found. These put patient, client or financial data at risk, or mean the AI treats some people worse." if high else "No serious problems found in the data provided."}</p><p class="note" style="margin:6px 0 0">{m["events"]} events from {m["agents"]} agents checked.</p></div>{trend(hist)}</div>
{"<section><h3>Do these first</h3><ol>" + "".join(f"<li>{e(x)}</li>" for x in fixes) + "</ol></section>" if fixes else ""}
<section><h3>Data flows</h3><p class="note">Red lines are risky. Dashed green lines are approved.</p>{flow(m["flows"])}</section>
{body}
{"<section><h3>Language results</h3><table><tr><th>Language</th><th>Facts covered</th><th>Refusals</th><th>Questions</th></tr>" + ltab + "</table></section>" if ltab else ""}
<section><h3>Public AI transparency notice</h3><p class="note">Display this at reception or on your website.</p><div class="notice"><svg class="badge" viewBox="0 0 64 64" role="img" aria-label="AI audited badge"><circle cx="32" cy="32" r="29" fill="none" stroke="{col}" stroke-width="5"/><path d="M20 33l8 8 16-17" fill="none" stroke="{col}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg><div><h2>We audit the AI we use</h2><p>We use {nt["agents"]} AI assistants. They can access: {e(res)}. Data may be sent to: {e(dests)}. Last check: {date}. Result: {run["verdict"]} ({run["score"]}/100). Questions? Ask our staff.</p></div></div></section>
<p class="note" style="margin-top:28px">Results are indicators for review by a person, not certification. Generated locally. No data left this machine.</p></div></body></html>"""
