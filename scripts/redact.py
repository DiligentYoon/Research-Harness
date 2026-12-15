#!/usr/bin/python3 -ISB
"""redact: remove secrets from text before it is persisted as evidence (D-013, F-PRIV-1).

  /usr/bin/python3 -I -S -B redact.py < in.txt > out.txt        (filter)
  /usr/bin/python3 -I -S -B redact.py --check FILE...           (exit 1 if anything would be redacted)

Redacts:
  - values of environment variables present in the CURRENT environment whose NAME looks secret
    (KEY, TOKEN, SECRET, PASSWORD, PASS, CREDENTIAL, AUTH, COOKIE, SESSION, PRIVATE), wherever they appear;
  - NAME=value / NAME: value / --name value / --name=value where NAME looks secret;
  - common token shapes (hf_, sk-, ghp_, gho_, xox?-, AKIA..., glpat-, Bearer ...);
  - PEM private-key blocks;
  - the user's home directory path (replaced by ~).
  /usr/bin/python3 -I -S -B redact.py --json < in.json > out.json (structured: secret-named keys and every string)

Redaction is best-effort: it can miss secrets and cannot certify their absence (accepted V1
limitation, ARCHITECTURE §10). Keep secrets out of approved arguments in the first place
(draft_approval refuses them) and keep restricted originals separately, never in evidence.
"""
from __future__ import annotations

import os
import re
import sys

SECRET_NAME = r"[A-Za-z0-9_.-]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PASS|CREDENTIAL|AUTH|COOKIE|SESSION|PRIVATE)[A-Za-z0-9_.-]*"
PATTERNS = [
    re.compile(r"(?i)\b(Bearer)(\s+)([A-Za-z0-9._~+/=-]{8,})"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
    re.compile(r"(?i)\b(" + SECRET_NAME + r")([\"']?\s*[=:]\s*)(\"(?:[^\"\\]|\\.)*\"|'[^']*'|[^\s,}]+)"),
    re.compile(r"(?i)(--" + SECRET_NAME + r")(=|\s+)(\"(?:[^\"\\]|\\.)*\"|'[^']*'|\S+)"),
    re.compile(r"\b(?:hf_[A-Za-z0-9]{8,}|sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}"
               r"|AKIA[0-9A-Z]{16}|glpat-[A-Za-z0-9_-]{16,})\b"),
]
NAME_RX = re.compile(r"(?i)^" + SECRET_NAME + r"$")
MASK = "[REDACTED]"


def env_secret_values(env=None) -> list[str]:
    env = os.environ if env is None else env
    vals = {v for k, v in env.items() if NAME_RX.match(k) and len(v) >= 6}
    return sorted(vals, key=len, reverse=True)


def redact(text: str, env=None, home: str | None = None) -> str:
    for v in env_secret_values(env):
        text = text.replace(v, MASK)
    for rx in PATTERNS:
        if rx.groups == 3:
            text = rx.sub(lambda m: m.group(0) if m.group(3).strip("\"'") == MASK
                          else m.group(1) + m.group(2) + MASK, text)  # idempotent
        else:
            text = rx.sub(MASK, text)
    home = os.path.expanduser("~") if home is None else home
    if home and home != "/":
        text = text.replace(home, "~")
    return text


def redact_obj(obj, env=None, home: str | None = None):
    """Structured redaction before serialization: values under secret-looking keys are masked,
    every other string is filtered with redact()."""
    if isinstance(obj, dict):
        return {k: (MASK if isinstance(k, str) and NAME_RX.match(k) and v not in (None, "") else
                    redact_obj(v, env, home)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_obj(v, env, home) for v in obj]
    if isinstance(obj, str):
        return redact(obj, env, home)
    return obj


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--check":
        dirty = []
        for p in argv[1:]:
            with open(p, encoding="utf-8", errors="replace") as f:
                t = f.read()
            if redact(t) != t:
                dirty.append(p)
        for p in dirty:
            print(f"would redact: {p}", file=sys.stderr)
        return 1 if dirty else 0
    if argv and argv[0] == "--json":
        import json
        sys.stdout.write(json.dumps(redact_obj(json.loads(sys.stdin.read())), indent=2) + "\n")
        return 0
    sys.stdout.write(redact(sys.stdin.read()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
