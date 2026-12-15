#!/usr/bin/python3 -ISB
"""exp_audit: structural audit of an experiment claim against recorded evidence (F-SCI-1, F-SCI-2, F-REC-1).

  /usr/bin/python3 -I -S -B scripts/exp_audit.py --plan experiments/ledger.jsonl \
      --packets experiments/runs --outcomes experiments/outcomes \
      --budget /var/lib/research-approvals/<project>/budget.jsonl --runs-root ~/research-runs/<project> \
      --primary-metric NAME --arms A B --seeds S [S ...] --claim claim.json

The audit reads evidence only and never writes, releases, or relaunches anything.

Evidence, per RUN (all bound by run_sha256 = sha256 of the exact run packet bytes):
  plan      experiments/ledger.jsonl, plan/1 lines: run_id, arm, kind, seed, split, selected_on, run_sha256.
            One line per RUN; a second line for the same RUN is refused (identity must not change).
  packet    <packets>/<RUN>.json, immutable; its sha256 must equal run_sha256, and its kind/seeds
            must match the plan line.
  budget    protected budget/1 ledger (parsed with contract_check.parse_ledger).
  receipt   <runs-root>/<RUN>/launch.json or launch_failed.json (written by research-launch).
  outcome   <outcomes>/<RUN>.json, outcome/1, collected after the run (the packet is never edited):
            {"schema": "outcome/1", "run_id", "run_sha256", "exit_code": int, "metric": str,
             "value": number|null, "artifacts": [{"path": rel-to-run-dir, "sha256"}]}
            Every artifact must exist under <runs-root>/<RUN>/ with that sha256.

Derived state of a reserved RUN: released (excluded; must have no receipt) | ambiguous (no receipt:
HOLD) | launch-failed (counted, value null) | pending (launched, no outcome: HOLD) | ok | failed.
A reservation without a plan line, or a plan/packet/receipt/outcome digest mismatch, blocks.

Claim: {"metric": str, "arms": [str...], "n": {arm: int},
        "values": {arm: {"<RUN>": number|null}}}
Rules:
  - claim metric == --primary-metric; claim arms == --arms exactly;
  - per arm, the RUN keys equal every counted RUN (launch-failed, ok, failed) of that arm, n equals
    their count, and each value equals the evidence value (null for every non-ok RUN);
  - per arm, no duplicate seed, every seed is in --seeds, and every --seeds entry is covered;
  - split rules: kind train must not use split test; selected_on is null or "val"; an eval run on
    "test" with selected_on "val" or null is an authorized held-out evaluation.
This checks structure and accounting only. Statistics, intervals, and the decision are reviewed
separately (experiment-loop step 7-8). Exit 0 = admissible; 1 = blocked or held; 2 = input error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract_check as cc  # noqa: E402  (strict JSON, budget ledger parsing)

PLAN_KEYS = {"schema", "run_id", "arm", "kind", "seed", "split", "selected_on", "run_sha256"}
OUTCOME_KEYS = {"schema", "run_id", "run_sha256", "exit_code", "metric", "value", "artifacts"}
SPLITS = {"train", "val", "test"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
HEX64 = re.compile(r"[0-9a-f]{64}")
RUN_ID = re.compile(r"R[0-9]{3,}")


class Bad(Exception):
    pass


def jload(data: bytes | str, what: str):
    try:
        return cc.loads(data if isinstance(data, str) else data.decode("utf-8"))
    except (cc.Reject, UnicodeDecodeError) as e:
        raise Bad(f"{what}: {e}") from None


def number_or_null(v) -> bool:
    return v is None or (isinstance(v, (int, Decimal)) and not isinstance(v, bool) and
                         (not isinstance(v, Decimal) or v.is_finite()))


def parse_plan(text: str) -> dict:
    plan = {}
    for i, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        e = jload(line, f"plan line {i}")
        if not isinstance(e, dict) or set(e) != PLAN_KEYS or e["schema"] != "plan/1":
            raise Bad(f"plan line {i}: fields must be exactly {sorted(PLAN_KEYS)}")
        ok = (isinstance(e["run_id"], str) and RUN_ID.fullmatch(e["run_id"])
              and isinstance(e["arm"], str) and NAME.fullmatch(e["arm"])
              and e["kind"] in ("train", "eval") and cc.is_int(e["seed"])
              and e["split"] in SPLITS and e["selected_on"] in (None, "train", "val", "test")
              and isinstance(e["run_sha256"], str) and HEX64.fullmatch(e["run_sha256"]))
        if not ok:
            raise Bad(f"plan line {i} invalid")
        if e["run_id"] in plan:
            raise Bad(f"plan line {i}: {e['run_id']} already planned; identity cannot change (use a new RUN)")
        plan[e["run_id"]] = e
    return plan


def read(path: str, what: str) -> bytes | None:
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise Bad(f"{what}: {e}") from None


def derive(plan: dict, budget: dict, packets: str, outcomes: str, runs_root: str) -> tuple[dict, list[str]]:
    """Return ({RUN: (state, value)} for reserved RUNs, reasons)."""
    reasons, state = [], {}
    for rid, p in sorted(plan.items()):
        pk = read(os.path.join(packets, rid + ".json"), f"packet {rid}")
        if pk is None:
            reasons.append(f"{rid}: run packet missing")
            continue
        if hashlib.sha256(pk).hexdigest() != p["run_sha256"]:
            reasons.append(f"{rid}: packet bytes do not match the planned run_sha256 (packets are immutable)")
            continue
        run = jload(pk, f"packet {rid}")
        if not isinstance(run, dict) or run.get("run_id") != rid or run.get("kind") != p["kind"] \
                or run.get("seeds") != [p["seed"]]:
            reasons.append(f"{rid}: packet run_id/kind/seeds differ from the plan line")
    for rid, seq in sorted(budget.items()):
        p = plan.get(rid)
        if p is None:
            reasons.append(f"{rid}: reservation without a plan line (unclassified reservation)")
            continue
        if seq[0]["run_sha256"] != p["run_sha256"]:
            reasons.append(f"{rid}: reservation is bound to a different packet")
            continue
        rdir = os.path.join(runs_root, rid)
        lj, lf = read(os.path.join(rdir, "launch.json"), f"{rid} launch.json"), \
            read(os.path.join(rdir, "launch_failed.json"), f"{rid} launch_failed.json")
        released = seq[-1]["kind"] == "release"
        if released:
            if lj is not None or lf is not None:
                reasons.append(f"{rid}: released but a launch receipt exists (hold for the human)")
            else:
                state[rid] = ("released", None)
            continue
        if lj is None:
            reasons.append(f"{rid}: reserved without launch.json: ambiguous, hold for the human "
                           "(never relaunch or release on the agent side)")
            state[rid] = ("ambiguous", None)
            continue
        rec = jload(lj, f"{rid} launch.json")
        if not isinstance(rec, dict) or rec.get("run_id") != rid or rec.get("run_sha256") != p["run_sha256"]:
            reasons.append(f"{rid}: launch.json is not bound to this packet")
            continue
        if lf is not None:
            state[rid] = ("launch-failed", None)
            continue
        oc = read(os.path.join(outcomes, rid + ".json"), f"outcome {rid}")
        if oc is None:
            reasons.append(f"{rid}: launched without an outcome record: pending, hold")
            state[rid] = ("pending", None)
            continue
        o = jload(oc, f"outcome {rid}")
        if not isinstance(o, dict) or set(o) != OUTCOME_KEYS or o["schema"] != "outcome/1" \
                or o["run_id"] != rid or o["run_sha256"] != p["run_sha256"] or not cc.is_int(o["exit_code"]) \
                or not isinstance(o["metric"], str) or not number_or_null(o["value"]) \
                or not isinstance(o["artifacts"], list):
            reasons.append(f"{rid}: outcome record invalid or not bound to this packet")
            continue
        bad_art = False
        for a in o["artifacts"]:
            try:
                rel = cc.relpath(a["path"], "artifact path") if isinstance(a, dict) and set(a) == {"path", "sha256"} \
                    else None
            except cc.Reject:
                rel = None
            data = read(os.path.join(rdir, rel), f"{rid} artifact") if rel else None
            if data is None or hashlib.sha256(data).hexdigest() != a.get("sha256"):
                reasons.append(f"{rid}: artifact missing or hash mismatch: {a.get('path') if isinstance(a, dict) else a}")
                bad_art = True
        if bad_art:
            continue
        ok = o["exit_code"] == 0 and o["value"] is not None
        state[rid] = ("ok" if ok else "failed", o["value"] if ok else None, o["metric"])
    return state, reasons


def audit(plan_text, budget_text, packets, outcomes, runs_root, claim, primary, arms, seeds) -> list[str]:
    plan = parse_plan(plan_text)
    try:
        budget = cc.parse_ledger(budget_text)
    except cc.Reject as e:
        raise Bad(f"budget ledger: {e}") from None
    state, reasons = derive(plan, budget, packets, outcomes, runs_root)
    for rid, p in sorted(plan.items()):
        if p["selected_on"] not in (None, "val"):
            reasons.append(f"{rid}: selected_on {p['selected_on']!r}; checkpoints are selected on val only")
        if p["kind"] == "train" and p["split"] == "test":
            reasons.append(f"{rid}: trains on the test split")
    if not isinstance(claim, dict) or set(claim) != {"metric", "arms", "n", "values"}:
        return reasons + ["claim fields must be exactly metric, arms, n, values"]
    if claim["metric"] != primary:
        reasons.append(f"claim metric {claim['metric']!r} is not the contract primary metric {primary!r}")
    if not isinstance(claim["arms"], list) or sorted(claim["arms"]) != sorted(arms) or len(set(arms)) != len(arms):
        reasons.append(f"claim arms {claim['arms']!r} differ from the contract arms {arms!r}")
    if not isinstance(claim["n"], dict) or not isinstance(claim["values"], dict):
        return reasons + ["claim n and values must be objects keyed by arm"]
    for arm in arms:
        counted = {rid: s for rid, s in state.items()
                   if plan[rid]["arm"] == arm and s[0] in ("launch-failed", "ok", "failed")}
        vals = claim["values"].get(arm)
        if not isinstance(vals, dict):
            reasons.append(f"arm {arm}: values must map every counted RUN to its value")
            continue
        missing, extra = sorted(set(counted) - set(vals)), sorted(set(vals) - set(counted))
        if missing or extra:
            reasons.append(f"arm {arm}: RUNs omitted {missing} / not counted {extra}; the denominator includes "
                           "launch-failed, failed, and crashed runs")
        if claim["n"].get(arm) != len(counted):
            reasons.append(f"arm {arm}: n={claim['n'].get(arm)} but {len(counted)} runs are counted")
        for rid in sorted(set(vals) & set(counted)):
            v, s = vals[rid], counted[rid]
            if not number_or_null(v):
                reasons.append(f"{rid}: claimed value is not a finite number or null")
            elif s[0] == "ok" and s[2] != primary:
                reasons.append(f"{rid}: outcome metric {s[2]!r} is not {primary!r}")
            elif v != s[1] or (v is None) != (s[1] is None):
                reasons.append(f"{rid}: claimed value {v} differs from the evidence value {s[1]}")
        run_seeds = [plan[r]["seed"] for r in counted]
        dup = sorted({s for s in run_seeds if run_seeds.count(s) > 1})
        if dup:
            reasons.append(f"arm {arm}: duplicate seeds {dup}")
        if set(run_seeds) - set(seeds):
            reasons.append(f"arm {arm}: seeds {sorted(set(run_seeds) - set(seeds))} are not contract seeds")
        if set(seeds) - set(run_seeds):
            reasons.append(f"arm {arm}: contract seeds {sorted(set(seeds) - set(run_seeds))} have no counted run "
                           "(incomplete; hold)")
    return reasons


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--plan", "--packets", "--outcomes", "--budget", "--runs-root", "--primary-metric", "--claim"):
        ap.add_argument(k, required=True)
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--seeds", nargs="+", type=int, required=True)
    return ap


def main(argv=None) -> int:
    ns = parser().parse_args(argv)
    try:
        plan, budget, claim = (read(ns.plan, "plan"), read(ns.budget, "budget"), read(ns.claim, "claim"))
        if plan is None or budget is None or claim is None:
            raise Bad("plan, budget, and claim files must exist")
        reasons = audit(plan.decode("utf-8"), budget.decode("utf-8"), ns.packets, ns.outcomes, ns.runs_root,
                        jload(claim, "claim"), ns.primary_metric, ns.arms, ns.seeds)
    except (Bad, UnicodeDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    print(json.dumps({"admissible": not reasons, "reasons": reasons}, indent=2))
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
