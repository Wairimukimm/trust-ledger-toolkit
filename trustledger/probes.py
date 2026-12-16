"""Open probe sets: fixed questions asked on a schedule to detect model drift."""
import json
from pathlib import Path

_DIR = Path(__file__).parent / "probes"


def sets():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(_DIR.glob("*.json"))]


def get(set_id):
    return next((s for s in sets() if s["id"] == set_id or s["domain"] == set_id), None)


def expect_map():
    return {p["id"]: p["expect"] for s in sets() for p in s["probes"]}
