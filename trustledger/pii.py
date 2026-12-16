"""Detection of personal and secret data. Kenyan formats are first-class."""
import re


def _luhn(s):
    d = [int(c) for c in re.sub(r"\D", "", s)][::-1]
    t = sum(c * 2 - 9 if i % 2 and c * 2 > 9 else c * 2 if i % 2 else c for i, c in enumerate(d))
    return len(d) >= 13 and t % 10 == 0


PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), None),
    ("ke_phone", re.compile(r"(?:\+?254|\b0)[17]\d{8}\b"), None),
    ("kra_pin", re.compile(r"\b[AP]\d{9}[A-Z]\b"), None),
    ("national_id", re.compile(r"\b\d{8}\b"), None),
    ("card", re.compile(r"\b(?:\d[ -]?){13,19}\b"), _luhn),
    ("api_key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), None),
    ("mpesa_ref", re.compile(r"\b(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{10}\b"), None),
]
SECRET = {"card", "api_key"}


def scan(text):
    """Return a list of (type, matched_text)."""
    out = []
    for name, rx, chk in PATTERNS:
        for m in rx.findall(text or ""):
            if not chk or chk(m):
                out.append((name, m))
    return out


def pii_types(text):
    return sorted({n for n, _ in scan(text)})


def redact(text):
    for n, m in scan(text):
        text = text.replace(m, f"[{n.upper()}]")
    return text
