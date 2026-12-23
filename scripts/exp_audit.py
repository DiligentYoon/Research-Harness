#!/usr/bin/python3 -ISB
"""exp_audit: structural audit of an experiment claim against recorded evidence (F-SCI-1, F-SCI-2, F-REC-1).

  /usr/bin/python3 -I -S -B scripts/exp_audit.py --plan experiments/ledger.jsonl \
      --packets experiments/runs --outcomes experiments/outcomes \
      --budget /var/lib/research-approvals/<project>/budget.jsonl --runs-root ~/research-runs/<project> \
      --primary-metric NAME --eval-split test --arms A B --seeds S [S ...] --claim claim.json

The audit reads evidence only and never writes, releases, or relaunches anything.

Evidence, per RUN (all bound by run_sha256 = sha256 of the exact run packet bytes):
  plan      experiments/ledger.jsonl, plan/1 lines: run_id, arm, kind, seed, split, selected_on, run_sha256.
            One line per RUN; a second line for the same RUN is refused (identity must not change).
  packet    <packets>/<RUN>.json, immutable; its sha256 must equal run_sha256, and its kind/seeds
            must match the plan line.
  budget    protected budget/1 ledger. The CLI reads it like contract_check does: canonical path named
            budget.jsonl under /var/lib/research-approvals, root-owned chain, no symlinks, and a
            nonempty ledger must end with a newline (an interrupted append holds the audit).
  receipt   <runs-root>/<RUN>/launch.json (launch/1, state "exec") and launch_failed.json
            (launch/1, state "exec-failed"), parsed exactly; malformed or contradictory receipts hold.
  outcome   <outcomes>/<RUN>.json, outcome/1, collected after the run (the packet is never edited):
            {"schema": "outcome/1", "run_id", "run_sha256", "exit_code": int, "metric": str,
             "value": number|null, "artifacts": [{"path": rel-to-run-dir, "sha256"}]}
            Every artifact must be a regular file under <runs-root>/<RUN>/, reached without following
            symlinks, with that sha256.

Derived state of a reserved RUN: released (excluded; must have no receipt) | ambiguous (no receipt:
HOLD) | launch-failed (counted, value null) | pending (launched, no outcome: HOLD) | ok | failed.
A reservation without a plan line, or a plan/packet/receipt/outcome digest mismatch, blocks.

Claim: {"metric": str, "arms": [str...], "n": {arm: int},
        "values": {arm: {"<RUN>": number|null}}}
Rules:
  - claim metric == --primary-metric; claim arms == --arms exactly;
  - --eval-split is a held-out split (val or test, never train). An eval RUN on that split whose
    checkpoint was selected on the same split is refused as evidence;
  - evaluation evidence = plan kind "eval" on --eval-split. Only those RUNs are counted; training,
    smoke, and other preparation RUNs are still reconciled (reservation states) but never count;
  - per arm, the RUN keys equal every counted RUN (launch-failed, ok, failed) of that arm, n equals
    their count, and each value equals the evidence value (null for every non-ok RUN);
  - per arm, no duplicate seed, every seed is in --seeds, and every --seeds entry is covered;
  - split rules: kind train must not use split test; selected_on is null or "val"; an eval run on
    "test" with selected_on "val" or null is an authorized held-out evaluation.
Autonomous mode (D-040): --auto-ledger PATH replaces --budget. PATH is the campaign ledger that
auto_launch.py keeps in the lead store (user-owned, read as a plain file). Then:
  - --eval-split must be val; any plan line on the test split blocks (held-out test is Human-directed);
  - evidence counts runs of kind train and eval on val (a train run's outcome metric is computed on the
    split named in its plan line);
  - every launched RUN needs its <runs-root>/<RUN>/finish.json (finish/1, bound to the packet); until
    it exists the RUN holds (`auto_launch.py status` finalizes a stopped one). A RUN whose finish.json is
    not "exited" with exit code 0 (timeout, sandbox-failed, interrupted, or a non-zero exit) counts as
    failed, value null, with or without an outcome record; an outcome claiming a value for such a RUN
    blocks. A reservation without launch.json holds until `auto_launch.py status` finalizes it;
  - a seed may appear more than once in an arm: a rerun after a failure is a new RUN, and every attempt
    stays in the denominator;
  - selection on val is the campaign's design (results are exploratory), so the same-split
    selection rule is not applied.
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
              and isinstance(e["kind"], str) and e["kind"] in ("train", "eval") and cc.is_int(e["seed"])
              and isinstance(e["split"], str) and e["split"] in SPLITS
              and (e["selected_on"] is None or (isinstance(e["selected_on"], str) and e["selected_on"] in SPLITS))
              and isinstance(e["run_sha256"], str) and HEX64.fullmatch(e["run_sha256"]))
        if not ok:
            raise Bad(f"plan line {i} invalid")
        if e["run_id"] in plan:
            raise Bad(f"plan line {i}: {e['run_id']} already planned; identity cannot change (use a new RUN)")
        plan[e["run_id"]] = e
    return plan


def jtry(data: bytes, what: str):
    """Parse an evidence record; a malformed record is returned as None (the caller holds)."""
    try:
        return jload(data, what)
    except Bad:
        return None


def read_under(root: str, parts: list[str], what: str) -> bytes | None:
    """Read root/parts... component by component with O_NOFOLLOW; None if absent. Symlinks or
    non-regular files anywhere under root are refused (evidence must physically live there)."""
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None
    except OSError as e:
        raise Bad(f"{what}: cannot open {root} without following links: {e.strerror}") from None
    try:
        for i, part in enumerate(parts):
            last = i == len(parts) - 1
            flags = os.O_RDONLY | os.O_NOFOLLOW | (0 if last else os.O_DIRECTORY)
            try:
                nfd = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                return None
            except OSError as e:
                raise Bad(f"{what}: refused {'/'.join(parts[:i + 1])} (symlink or not a directory): "
                          f"{e.strerror}") from None
            os.close(fd)
            fd = nfd
        import stat
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Bad(f"{what}: not a regular file")
        with os.fdopen(fd, "rb") as f:
            fd = -1
            return f.read()
    finally:
        if fd >= 0:
            os.close(fd)


def read(path: str, what: str) -> bytes | None:
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise Bad(f"{what}: {e}") from None


def derive(plan: dict, budget: dict, packets: str, outcomes: str, runs_root: str,
           auto: bool = False) -> tuple[dict, list[str]]:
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
        try:
            lj = read_under(runs_root, [rid, "launch.json"], f"{rid} launch.json")
            lf = read_under(runs_root, [rid, "launch_failed.json"], f"{rid} launch_failed.json")
        except Bad as e:
            reasons.append(f"{rid}: {e}; hold")
            continue
        released = seq[-1]["kind"] == "release"
        if released:
            if lj is not None or lf is not None:
                reasons.append(f"{rid}: released but a launch receipt exists (hold for the human)")
            else:
                state[rid] = ("released", None)
            continue
        if lj is None and auto:
            reasons.append(f"{rid}: reserved without launch.json; run auto_launch.py status to finalize it; hold")
            state[rid] = ("ambiguous", None)
            continue
        if lj is None:
            reasons.append(f"{rid}: reserved without launch.json: ambiguous, hold for the human "
                           "(never relaunch or release on the agent side)")
            state[rid] = ("ambiguous", None)
            continue
        rec = jtry(lj, f"{rid} launch.json")
        if not isinstance(rec, dict) or rec.get("schema") != "launch/1" or rec.get("state") != "exec" \
                or rec.get("run_id") != rid or rec.get("run_sha256") != p["run_sha256"]:
            reasons.append(f"{rid}: launch.json is malformed or not bound to this packet; hold")
            continue
        oc = read(os.path.join(outcomes, rid + ".json"), f"outcome {rid}")
        if lf is not None:
            fail = jtry(lf, f"{rid} launch_failed.json")
            if not isinstance(fail, dict) or set(fail) != {"schema", "state", "error"} \
                    or fail["schema"] != "launch/1" or fail["state"] != "exec-failed" \
                    or not isinstance(fail["error"], str) or not fail["error"].strip():
                reasons.append(f"{rid}: launch_failed.json is malformed; hold for the human")
            elif oc is not None:
                reasons.append(f"{rid}: both launch_failed.json and an outcome record exist (contradictory); hold")
            else:
                state[rid] = ("launch-failed", None)
            continue
        if auto:
            try:
                fj = read_under(runs_root, [rid, "finish.json"], f"{rid} finish.json")
            except Bad as e:
                reasons.append(f"{rid}: {e}; hold")
                continue
            if fj is None:
                reasons.append(f"{rid}: launched without finish.json: live or not finalized "
                               "(run auto_launch.py status); hold")
                state[rid] = ("pending", None)
                continue
            fin = jtry(fj, f"{rid} finish.json")
            if not isinstance(fin, dict) or fin.get("schema") != "finish/1" \
                    or fin.get("run_id") != rid or fin.get("run_sha256") != p["run_sha256"]:
                reasons.append(f"{rid}: finish.json is malformed or not bound to this packet; hold")
                continue
            if not (fin.get("state") == "exited" and fin.get("exit_code") == 0):
                o = jtry(oc, f"outcome {rid}") if oc is not None else None
                if isinstance(o, dict) and o.get("value") is not None:
                    reasons.append(f"{rid}: outcome claims a value but finish.json records "
                                   f"{fin.get('state')} (exit {fin.get('exit_code')}); a failed run has no value")
                    continue
                state[rid] = ("failed", None, None)
                continue
        if oc is None:
            reasons.append(f"{rid}: launched without an outcome record: pending, hold")
            state[rid] = ("pending", None)
            continue
        o = jtry(oc, f"outcome {rid}")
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
            try:
                data = read_under(runs_root, [rid] + rel.split("/"), f"{rid} artifact") if rel else None
            except Bad:
                data = None
            if data is None or hashlib.sha256(data).hexdigest() != a.get("sha256"):
                reasons.append(f"{rid}: artifact missing or hash mismatch: {a.get('path') if isinstance(a, dict) else a}")
                bad_art = True
        if bad_art:
            continue
        ok = o["exit_code"] == 0 and o["value"] is not None
        state[rid] = ("ok" if ok else "failed", o["value"] if ok else None, o["metric"])
    return state, reasons


def audit(plan_text, budget_text, packets, outcomes, runs_root, claim, primary, arms, seeds,
          eval_split="test", auto=False) -> list[str]:
    plan = parse_plan(plan_text)
    if budget_text and not budget_text.endswith("\n"):
        raise Bad("budget ledger does not end with a newline (interrupted append?); reconcile first")
    try:
        budget = cc.parse_ledger(budget_text)
    except cc.Reject as e:
        raise Bad(f"budget ledger: {e}") from None
    state, reasons = derive(plan, budget, packets, outcomes, runs_root, auto)
    kinds = ("train", "eval") if auto else ("eval",)
    for rid, p in sorted(plan.items()):
        if auto and p["split"] == "test":
            reasons.append(f"{rid}: autonomous campaigns never use the test split (Human-directed only)")
        if p["selected_on"] not in (None, "val"):
            reasons.append(f"{rid}: selected_on {p['selected_on']!r}; checkpoints are selected on val only")
        if p["kind"] == "train" and p["split"] == "test":
            reasons.append(f"{rid}: trains on the test split")
    if not isinstance(claim, dict) or set(claim) != {"metric", "arms", "n", "values"}:
        return reasons + ["claim fields must be exactly metric, arms, n, values"]
    if claim["metric"] != primary:
        reasons.append(f"claim metric {claim['metric']!r} is not the contract primary metric {primary!r}")
    if not isinstance(claim["arms"], list) or not all(isinstance(a, str) for a in claim["arms"]):
        return reasons + ["claim arms must be a list of strings"]
    if sorted(claim["arms"]) != sorted(arms) or len(set(arms)) != len(arms):
        reasons.append(f"claim arms {claim['arms']!r} differ from the contract arms {arms!r}")
    if not isinstance(claim["n"], dict) or not isinstance(claim["values"], dict):
        return reasons + ["claim n and values must be objects keyed by arm"]
    if sorted(claim["n"]) != sorted(arms) or sorted(claim["values"]) != sorted(arms):
        reasons.append("claim n and values must have exactly the contract arms as keys")
    for rid, p in sorted(plan.items()):
        if not auto and p["kind"] == "eval" and p["split"] == eval_split and p["selected_on"] == eval_split:
            reasons.append(f"{rid}: checkpoint selected on the evaluation split {eval_split!r}; not held-out evidence")
    if auto:  # every launched RUN of a claimed arm belongs in its denominator, so none may sit on another split
        for rid, s in sorted(state.items()):
            if plan[rid]["arm"] in arms and plan[rid]["split"] != eval_split and s[0] in ("launch-failed", "ok", "failed"):
                reasons.append(f"{rid}: arm {plan[rid]['arm']} ran on split {plan[rid]['split']!r}; every RUN of a "
                               f"claimed arm is on {eval_split!r} so that none drops out of the denominator")
    for arm in arms:
        counted = {rid: s for rid, s in state.items()
                   if plan[rid]["arm"] == arm and plan[rid]["kind"] in kinds and plan[rid]["split"] == eval_split
                   and s[0] in ("launch-failed", "ok", "failed")}
        vals = claim["values"].get(arm)
        if not isinstance(vals, dict):
            reasons.append(f"arm {arm}: values must map every counted RUN to its value")
            continue
        missing, extra = sorted(set(counted) - set(vals)), sorted(set(vals) - set(counted))
        if missing or extra:
            reasons.append(f"arm {arm}: RUNs omitted {missing} / not evaluation evidence {extra}; the denominator "
                           f"is every eval RUN on {eval_split!r}, including launch-failed, failed, and crashed runs")
        n = claim["n"].get(arm)
        if not cc.is_int(n) or n != len(counted):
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
        if dup and not auto:
            reasons.append(f"arm {arm}: duplicate seeds {dup}")
        if set(run_seeds) - set(seeds):
            reasons.append(f"arm {arm}: seeds {sorted(set(run_seeds) - set(seeds))} are not contract seeds")
        if set(seeds) - set(run_seeds):
            reasons.append(f"arm {arm}: contract seeds {sorted(set(seeds) - set(run_seeds))} have no counted run "
                           "(incomplete; hold)")
    return reasons


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--plan", "--packets", "--outcomes", "--runs-root", "--primary-metric", "--eval-split", "--claim"):
        ap.add_argument(k, required=True)
    ledger = ap.add_mutually_exclusive_group(required=True)
    ledger.add_argument("--budget", help="the protected budget/1 ledger (Human-directed Mode)")
    ledger.add_argument("--auto-ledger", help="an autonomous campaign's ledger (D-040)")
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--seeds", nargs="+", type=int, required=True)
    return ap


def read_budget(path: str, trusted_uid: int) -> bytes:
    """The protected ledger, read with the checker's rules (production when trusted_uid == 0)."""
    from pathlib import Path
    p = Path(path)
    try:
        if trusted_uid == 0:
            p = cc.canonical_abs(p, "budget ledger")
            if p.parent.parent != cc.APPROVAL_ROOT:
                raise Bad(f"budget ledger must be {cc.APPROVAL_ROOT}/<project>/{cc.LEDGER_NAME}")
        if p.name != cc.LEDGER_NAME:
            raise Bad(f"budget ledger must be named {cc.LEDGER_NAME}")
        return cc.read_trusted(p, trusted_uid, cc.APPROVAL_ROOT if trusted_uid == 0 else None, "budget ledger")
    except (cc.Reject, OSError) as e:
        raise Bad(str(e)) from None


def main(argv=None, trusted_uid: int = 0) -> int:
    ns = parser().parse_args(argv)
    auto = ns.auto_ledger is not None
    if auto and ns.eval_split != "val":
        print(json.dumps({"error": "autonomous campaigns are evaluated on val (--eval-split val)"}), file=sys.stderr)
        return 2
    if ns.eval_split not in ("val", "test"):
        print(json.dumps({"error": "--eval-split must be a held-out split: val or test (never train)"}),
              file=sys.stderr)
        return 2
    try:
        plan, claim = read(ns.plan, "plan"), read(ns.claim, "claim")
        if plan is None or claim is None:
            raise Bad("plan and claim files must exist")
        if auto:
            budget = read(ns.auto_ledger, "campaign ledger")
            if budget is None:
                raise Bad("the campaign ledger must exist")
        else:
            budget = read_budget(ns.budget, trusted_uid)
        reasons = audit(plan.decode("utf-8"), budget.decode("utf-8"), ns.packets, ns.outcomes, ns.runs_root,
                        jload(claim, "claim"), ns.primary_metric, ns.arms, ns.seeds, ns.eval_split, auto)
    except (Bad, UnicodeDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    print(json.dumps({"admissible": not reasons, "reasons": reasons}, indent=2))
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
