"""Audit engine: store in, scored audit run out."""
import uuid

from . import SPEC_VERSION, __version__, probes, rules, store as S


def score(findings):
    pen = sum(rules.W[f["severity"]] for f in findings)
    s = round(100 / (1 + pen / 40))
    return s, ("Low concern" if s >= 85 else "Needs attention" if s >= 60 else "Act now")


def group(findings):
    g = {}
    for f in findings:
        k = (f["rule"], f["title"])
        if k in g:
            g[k]["evidence"] += f["evidence"]
            g[k]["_n"] += 1
        else:
            g[k] = dict(f, _n=1)
    out = []
    for f in g.values():
        n = f.pop("_n")
        if n > 1:
            f["why"] += f" Seen {n} times."
        out.append(f)
    return sorted(out, key=lambda f: -rules.W[f["severity"]])


def run_audit(db, cfg, t=None):
    allow = cfg.get("approved_destinations", ["internal"])
    declared = cfg.get("declared", {})
    evs = db.events()
    F = rules.access(evs, declared, allow) + rules.privacy(evs)
    em, items, sims = probes.expect_map(), [], []
    for ps in probes.sets():
        runs = db.runs(ps["id"])
        if not runs:
            continue
        cur = db.run_results(runs[-1][0], ps["id"])
        items += [dict(r, expect=em.get(r["probe_id"], [])) for r in cur["rows"]]
        if len(runs) >= 2:
            d, m = rules.drift(db.run_results(runs[0][0], ps["id"]), cur)
            F += d
            sims.append(m)
    lf, table = rules.language(items, set(cfg.get("reviewed_languages", [])))
    F = group(F + lf)
    sc, verdict = score(F)
    run = {"id": "run_" + uuid.uuid4().hex[:8], "t": t or S.now(), "score": sc, "verdict": verdict,
           "tool_version": __version__, "findings": F,
           "metrics": {"spec": SPEC_VERSION, "events": len(evs), "agents": len({e["agent"] for e in evs}),
                       "mean_similarity": (sum(sims) / len(sims)) if sims else None, "language": table,
                       "flows": rules.flows(evs, allow),
                       "notice": {"agents": len(declared),
                                  "resources": sorted({r for v in declared.values() for r in v}),
                                  "destinations": [d for d in allow if d != "internal"]}}}
    db.add_audit(run)
    return run
