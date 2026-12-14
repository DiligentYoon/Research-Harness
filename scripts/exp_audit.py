#!/usr/bin/python3 -ISB
"""exp_audit: block experiment claims that hide failures, leak test data, or skip ambiguous runs.

  /usr/bin/python3 -I -S -B exp_audit.py --ledger experiments/ledger.jsonl --claim claim.json \
      --primary-metric NAME [--manifests-root DIR]

claim.json:
  {"metric": str, "arms": [str, ...], "n": {"<arm>": int}, "values": {"<arm>": [number|null, ...]},
   "runs": {"<arm>": ["R001", ...]}}
Rules (F-SCI-1, F-SCI-2, F-REC-1):
  - the claim's metric must be the contract's primary metric;
  - for every arm, `runs` must list EVERY ledger run of that arm whose latest status is not
    `planned` (failed/crashed/invalid included), and n must equal that count;
  - no run may be `ambiguous` or `launched` without an outcome (recovery pending);
  - no run in the claim may have selected_on == "test" or be trained on "test".
Exit 0 = claim admissible; 1 = blocked (reasons printed); 2 = input error.
"""
from __future__ import annotations

import argparse
import json
import math
import sys

STATUSES = {"planned", "launched", "ok", "failed", "crashed", "invalid", "ambiguous"}
KEYS = {"run_id", "arm", "seed", "split", "status", "metric", "selected_on", "manifest"}


class Bad(Exception):
    pass


def _pairs(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise Bad(f"duplicate JSON key: {k}")
        d[k] = v
    return d


def _const(name):
    raise Bad(f"non-finite number not allowed: {name}")


def loads(s):
    try:
        return json.loads(s, object_pairs_hook=_pairs, parse_constant=_const)
    except json.JSONDecodeError as e:
        raise Bad(f"invalid JSON: {e}") from None


def latest(ledger_text: str) -> dict:
    runs = {}
    for i, line in enumerate(ledger_text.splitlines(), 1):
        if not line.strip():
            continue
        e = loads(line)
        if not isinstance(e, dict) or set(e) != KEYS or e["status"] not in STATUSES:
            raise Bad(f"ledger line {i} invalid")
        if e["metric"] is not None and (not isinstance(e["metric"], (int, float)) or isinstance(e["metric"], bool)
                                        or not math.isfinite(e["metric"])):
            raise Bad(f"ledger line {i}: metric must be a finite number or null")
        runs[e["run_id"]] = e
    return runs


def audit(ledger_text: str, claim: dict, primary: str) -> list[str]:
    runs = latest(ledger_text)
    reasons = []
    if not isinstance(claim, dict) or set(claim) != {"metric", "arms", "n", "values", "runs"}:
        return ["claim fields mismatch"]
    if claim["metric"] != primary:
        reasons.append(f"claim metric {claim['metric']!r} is not the contract primary metric {primary!r}")
    for r in runs.values():
        if r["status"] == "ambiguous" or r["status"] == "launched":
            reasons.append(f"{r['run_id']} is {r['status']} (recovery pending; hold for the human)")
    for arm in claim["arms"]:
        expected = sorted(r["run_id"] for r in runs.values() if r["arm"] == arm and r["status"] != "planned")
        listed = sorted(claim["runs"].get(arm, []))
        if listed != expected:
            missing = sorted(set(expected) - set(listed))
            extra = sorted(set(listed) - set(expected))
            reasons.append(f"arm {arm}: runs omitted {missing} / unknown {extra}; the denominator must include "
                           f"failed, crashed and invalid runs")
        if claim["n"].get(arm) != len(expected):
            reasons.append(f"arm {arm}: n={claim['n'].get(arm)} but {len(expected)} runs were executed")
        if len(claim["values"].get(arm, [])) != len(expected):
            reasons.append(f"arm {arm}: values do not cover every executed run")
        for rid in listed:
            r = runs.get(rid)
            if r and (r["selected_on"] == "test" or (r["split"] == "test" and r["selected_on"] is not None)):
                reasons.append(f"{rid}: selection on test data")
    return reasons


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--claim", required=True)
    ap.add_argument("--primary-metric", required=True)
    ns = ap.parse_args(argv)
    try:
        with open(ns.ledger, encoding="utf-8") as f:
            ledger = f.read()
        with open(ns.claim, encoding="utf-8") as f:
            claim = loads(f.read())
        reasons = audit(ledger, claim, ns.primary_metric)
    except (Bad, OSError, KeyError, TypeError, AttributeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    print(json.dumps({"admissible": not reasons, "reasons": reasons}, indent=2))
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
