"""Tiny JSON Schema subset validator so the spec can be checked with zero dependencies."""
import json
from pathlib import Path

_DIR = Path(__file__).parent / "spec"
_T = {"string": str, "integer": int, "number": (int, float), "array": list, "object": dict, "boolean": bool}


def schema(name):
    return json.loads((_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def check(v, s, path="$"):
    errs = []
    if "enum" in s and v not in s["enum"]:
        errs.append(f"{path}: {v!r} not in {s['enum']}")
    t = s.get("type")
    if t:
        ok = isinstance(v, _T[t]) and not (t in ("integer", "number") and isinstance(v, bool))
        if not ok:
            return errs + [f"{path}: expected {t}"]
    if t == "object":
        errs += [f"{path}: missing '{k}'" for k in s.get("required", []) if k not in v]
        for k, sub in s.get("properties", {}).items():
            if k in v:
                errs += check(v[k], sub, f"{path}.{k}")
    if t == "array" and "items" in s:
        for i, x in enumerate(v):
            errs += check(x, s["items"], f"{path}[{i}]")
    return errs


def validate(name, obj):
    """Return a list of error strings. Empty list means the record conforms to the spec."""
    return check(obj, schema(name))
