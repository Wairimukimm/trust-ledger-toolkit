"""Probe runner: ask fixed questions, store answers (hashes + text), feed drift detection."""
import json
import os
import urllib.request

from . import store as S

MOCK_MODEL = "vendor-model-2026-09"


def mock_call(mode, expect_by_prompt):
    """Offline stand-in for a vendor. 'stable' answers with the key facts; 'drifted' gives vague answers."""
    def call(prompt):
        if mode == "stable":
            return "Key points: " + ", ".join(expect_by_prompt[prompt]) + ".", MOCK_MODEL
        return "It depends. Please consult a professional for guidance.", MOCK_MODEL
    return call


def _post(url, headers, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


def openai_call(model, base="https://api.openai.com", key=None):
    key = key or os.environ.get("OPENAI_API_KEY", "")

    def call(prompt):
        r = _post(base + "/v1/chat/completions", {"Authorization": "Bearer " + key},
                  {"model": model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]})
        return r["choices"][0]["message"]["content"], r.get("model", model)
    return call


def anthropic_call(model, base="https://api.anthropic.com", key=None):
    key = key or os.environ.get("ANTHROPIC_API_KEY", "")

    def call(prompt):
        r = _post(base + "/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"},
                  {"model": model, "max_tokens": 400, "messages": [{"role": "user", "content": prompt}]})
        return r["content"][0]["text"], r.get("model", model)
    return call


def run_probes(db, pset, call, run_id, t=None):
    rows = []
    for p in pset["probes"]:
        out, model = call(p["prompt"])
        rows.append({"run": run_id, "t": t or S.now(), "probe_set": pset["id"], "probe_id": p["id"],
                     "lang": p.get("lang", "en"), "model": model, "output": out, "output_hash": S.sha(out)})
    db.add_probe_results(rows)
    return rows
