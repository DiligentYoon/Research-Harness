#!/usr/bin/python3 -ISB
"""Token usage observability (D-036): record what an agent interface reported, per stage.

Run only as the ordinary user:  /usr/bin/python3 -I -S -B scripts/usage_record.py ...
Standard library only (D-015). Reads usage logs; executes nothing; changes no agent behavior.

  record  --store DIR --subject ID --stage STAGE --actor NAME --source KIND [--file PATH]
          [--since TIME] [--until TIME] [--tier routine|standard|critical]
  summary --store DIR --subject ID   per stage, per actor (lead, codex, ...) and per kind
          (implementation, review, discussion: stage-name prefixes; other stages are "other")

Sources (only usage the interface itself reports; nothing is estimated from text length):
  codex-rollout      ~/.codex/sessions/.../rollout-*.jsonl: `token_usage_record` entries, one per
                     model response (deduplicated by response id)
  claude-transcript  ~/.claude/projects/<project>/<session>.jsonl: assistant entries with
                     message.usage (deduplicated by message id, last entry wins)
  claude-print-json  the JSON printed by `claude -p --output-format json` (one invocation; no window)
  none               a stage without a model (tests, builds, re-runs): "LLM usage: none"

--since/--until (ISO-8601 with offset) bound the entries by their own timestamps: since <= t < until.
A field that any entry in the window lacks is null. A malformed entry (bad JSON, a non-integer or
negative count) makes the whole record unavailable: no partial number is ever written.
`record` exits 0 even when usage is unavailable, so a missing log never fails a workflow; it exits
2 only on a usage error. Records go create-only to <store>/usage/<subject>.<stage>.<time>.<rand>.json.

The usage summary is observational and must never be used as completion authority: it reports usage
and which acceptance, rejection and review-gate records exist, never whether a task is accepted, final
or complete. Only completion/<task>.json, as `channel_accept.py stale` checks it, makes a Critical task
final (D-038).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import channel_accept as ca  # noqa: E402  (strict JSON, safe reads, create-only writes)

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
STAGE = re.compile(r"[a-z0-9][a-z0-9-]*")
SOURCES = ("codex-rollout", "claude-transcript", "claude-print-json", "none")
TIERS = ("routine", "standard", "critical")
# Normalized fields. input_tokens counts every input token the model read, cached or not.
FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens",
          "reasoning_output_tokens", "total_tokens")


class Malformed(Exception):
    pass


def when(s, what) -> _dt.datetime:
    try:
        t = _dt.datetime.fromisoformat(s) if isinstance(s, str) else None
    except ValueError:
        t = None
    if t is None or t.tzinfo is None:
        raise Malformed(f"{what}: timestamp is not ISO-8601 with an offset")
    return t


def count(d: dict, key: str, what: str):
    """The integer d[key], None if absent; Malformed if present but not a non-negative integer."""
    if key not in d or d[key] is None:
        return None
    v = d[key]
    if not ca.is_int(v) or v < 0:
        raise Malformed(f"{what}: {key} is not a non-negative integer")
    return v


def lines(data: bytes, what: str):
    for n, raw in enumerate(data.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            yield ca.strict_json(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, ca.Reject):
            raise Malformed(f"{what}: line {n} is not valid strict JSON") from None


def in_window(t, since, until) -> bool:
    return (since is None or t >= since) and (until is None or t < until)


def codex_rollout(data: bytes, since, until):
    """{response id: (normalized, reported, model)} for token_usage_record entries in the window."""
    out = {}
    for o in lines(data, "codex rollout"):
        if not isinstance(o, dict) or o.get("type") != "token_usage_record":
            continue
        p = o.get("payload")
        if not isinstance(p, dict) or not isinstance(p.get("usage"), dict):
            raise Malformed("codex rollout: token_usage_record without a usage object")
        if not in_window(when(o.get("timestamp"), "codex rollout"), since, until):
            continue
        u, rid = p["usage"], p.get("response_id")
        if not isinstance(rid, str) or not rid:
            raise Malformed("codex rollout: token_usage_record without a response id")
        w = f"codex response {rid}"
        norm = {k: count(u, k, w) for k in FIELDS}
        reported = {k: count(u, k, w) for k in u if not isinstance(u[k], dict)}
        out[rid] = (norm, reported, p.get("model") if isinstance(p.get("model"), str) else None)
    return list(out.values()), []


def claude_usage(u: dict, what: str):
    """Normalized fields from an Anthropic usage object: (normalized, reported as named by the API)."""
    raw_in = count(u, "input_tokens", what)
    read = count(u, "cache_read_input_tokens", what)
    write = count(u, "cache_creation_input_tokens", what)
    out = count(u, "output_tokens", what)
    details = u.get("output_tokens_details")
    if details is not None and not isinstance(details, dict):
        raise Malformed(f"{what}: output_tokens_details is not an object")
    thinking = count(details, "thinking_tokens", what) if details is not None else None
    parts = (raw_in, read, write)
    total_in = None if None in parts else sum(parts)
    norm = {"input_tokens": total_in, "cached_input_tokens": read, "cache_write_input_tokens": write,
            "output_tokens": out, "reasoning_output_tokens": thinking,
            "total_tokens": None if total_in is None or out is None else total_in + out}
    reported = {k: count(u, k, what) for k in ("input_tokens", "cache_read_input_tokens",
                                                "cache_creation_input_tokens", "output_tokens") if k in u}
    return norm, reported


def claude_transcript(data: bytes, since, until):
    out = {}
    for o in lines(data, "claude transcript"):
        if not isinstance(o, dict) or o.get("type") != "assistant" or not isinstance(o.get("message"), dict):
            continue
        m = o["message"]
        if "usage" not in m:
            continue
        if not isinstance(m["usage"], dict) or not isinstance(m.get("id"), str):
            raise Malformed("claude transcript: assistant entry with a malformed usage object or id")
        if not in_window(when(o.get("timestamp"), "claude transcript"), since, until):
            continue
        norm, reported = claude_usage(m["usage"], f"claude message {m['id']}")
        out[m["id"]] = (norm, reported, m.get("model") if isinstance(m.get("model"), str) else None)
    return list(out.values()), ["input_tokens", "total_tokens"]


def claude_print_json(data: bytes, since, until):
    try:
        o = ca.strict_json(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, ca.Reject):
        raise Malformed("claude print json: not valid strict JSON") from None
    if not isinstance(o, dict) or "usage" not in o:
        return [], []
    if not isinstance(o["usage"], dict):
        raise Malformed("claude print json: usage is not an object")
    norm, reported = claude_usage(o["usage"], "claude print json")
    models = sorted(o["modelUsage"]) if isinstance(o.get("modelUsage"), dict) else []
    return [(norm, reported, models[0] if len(models) == 1 else None)], ["input_tokens", "total_tokens"]


PARSERS = {"codex-rollout": codex_rollout, "claude-transcript": claude_transcript,
           "claude-print-json": claude_print_json}


def aggregate(entries):
    """Sum each field over all entries; a field missing from any entry is null."""
    norm = {k: (None if not entries or any(e[0][k] is None for e in entries) else sum(e[0][k] for e in entries))
            for k in FIELDS}
    reported = {}
    keys = set().union(*(e[1] for e in entries)) if entries else set()
    for k in sorted(keys):
        vals = [e[1].get(k) for e in entries]
        reported[k] = None if any(v is None for v in vals) else sum(vals)
    return norm, reported


def build(source: str, data: bytes | None, since, until, error: str | None):
    empty = {k: None for k in FIELDS}
    if source == "none":
        return {"usage_available": False, "reason": "LLM usage: none", "responses": 0, "models": [],
                **empty, "reported": {}, "derived": []}
    if error is not None:
        return {"usage_available": False, "reason": error, "responses": 0, "models": [], **empty,
                "reported": {}, "derived": []}
    try:
        entries, derived = PARSERS[source](data, since, until)
    except Malformed as e:
        return {"usage_available": False, "reason": f"malformed usage: {e}", "responses": 0, "models": [],
                **empty, "reported": {}, "derived": []}
    norm, reported = aggregate(entries)
    available = any(v is not None for v in norm.values())
    return {"usage_available": available,
            "reason": None if available else ("no usage entries in the window" if not entries
                                               else "usage entries report none of the token fields"),
            "responses": len(entries), "models": sorted({e[2] for e in entries if e[2]}),
            **norm, "reported": reported, "derived": [d for d in derived if norm.get(d) is not None]}


def cmd_record(ns) -> int:
    since = when(ns.since, "--since") if ns.since else None
    until = when(ns.until, "--until") if ns.until else None
    if since and until and until <= since:
        raise Malformed("--until must be after --since")
    data, error = None, None
    if ns.source != "none":
        try:
            data = ca.read_nofollow(Path(os.path.abspath(ns.file)), "usage source")
        except (ca.Reject, OSError) as e:
            error = f"usage source unreadable: {e}"
    rec = {"schema": "usage/1", "subject": ns.subject, "stage": ns.stage, "actor": ns.actor,
           "provider": {"codex-rollout": "openai", "claude-transcript": "anthropic",
                        "claude-print-json": "anthropic", "none": None}[ns.source],
           "source": ns.source, "tier": ns.tier,
           "window": {"since": ns.since, "until": ns.until,
                      "wall_seconds": (until - since).total_seconds() if since and until else None},
           **build(ns.source, data, since, until, error), "recorded_at": ca.now()}
    d = ca.ensure_dir(Path(ns.store) / "usage", "usage store")
    name = f"{ns.subject}.{ns.stage}.{_dt.datetime.now().strftime('%Y%m%dT%H%M%S')}.{os.urandom(3).hex()}.json"
    ca.write_exclusive(d / name, (json.dumps(rec, indent=2) + "\n").encode(), "usage record")
    print(json.dumps(rec, indent=2))
    return 0


def total_of(recs, field):
    """Sum of a field over records; None if any model-backed record lacks it."""
    vals = [r[field] for r in recs if r["source"] != "none"]
    return None if any(v is None for v in vals) else sum(vals)


KINDS = ("implementation", "review", "discussion")  # stage-name prefixes; anything else is "other"


def kind_of(stage: str) -> str:
    return next((k for k in KINDS if stage == k or stage.startswith(k + "-")), "other")


def grouped(recs, key) -> dict:
    """Per group (an actor, or a stage kind): records, providers, token fields and wall time, summed with
    the same rule as the stage table (null when any model-backed record lacks a field)."""
    out = {}
    for g in sorted({key(r) for r in recs}):
        rs = [r for r in recs if key(r) == g]
        walls = [r["window"]["wall_seconds"] for r in rs]
        out[g] = {"records": len(rs), "model_records": sum(1 for r in rs if r["source"] != "none"),
                  "providers": sorted({r["provider"] for r in rs if r["provider"]}),
                  **{k: total_of(rs, k) for k in FIELDS},
                  "wall_seconds": None if None in walls else sum(walls)}
    return out


def cmd_summary(ns) -> int:
    store = Path(ns.store)
    recs = []
    udir = store / "usage"
    for p in sorted(udir.glob(f"{ns.subject}.*.json")) if udir.is_dir() else []:
        r = ca.strict_json(ca.read_nofollow(p, "usage record").decode("utf-8"))
        if isinstance(r, dict) and r.get("schema") == "usage/1" and r.get("subject") == ns.subject:
            recs.append(r)
    stages = {}
    for r in recs:
        stages.setdefault(r["stage"], []).append(r)
    by_stage = {}
    for s, rs in sorted(stages.items()):
        if all(r["source"] == "none" for r in rs):
            by_stage[s] = {"records": len(rs), "llm_usage": "none"}
        else:
            by_stage[s] = {"records": len(rs), "llm_usage": "reported",
                           "unavailable": sum(1 for r in rs if r["source"] != "none" and not r["usage_available"]),
                           **{k: total_of(rs, k) for k in FIELDS}}
    total = {k: total_of(recs, k) for k in FIELDS}
    review = total_of([r for r in recs if r["stage"].startswith("review")], "total_tokens")
    share = (None if review is None or not total["total_tokens"] else
             round(100.0 * review / total["total_tokens"], 1))
    acc = store / "acceptance" / f"{ns.subject}.json"
    rejections = sorted((store / "rejections").glob(f"{ns.subject}.*.json")) if (store / "rejections").is_dir() else []
    gates = sorted((store / "reviews").glob(f"{ns.subject}.*.json")) if (store / "reviews").is_dir() else []
    last_gate = ca.strict_json(ca.read_nofollow(gates[-1], "review gate").decode("utf-8")) if gates else None
    walls = [r["window"]["wall_seconds"] for r in recs]
    out = {"schema": "usage-summary/1", "subject": ns.subject,
           "tiers": sorted({r["tier"] for r in recs if r["tier"]}),
           "stages": by_stage, "total": total, "review_share_percent": share,
           "by_actor": grouped(recs, lambda r: r["actor"]),
           "by_kind": grouped(recs, lambda r: kind_of(r["stage"])),
           "wall_seconds": None if not walls or None in walls else sum(walls),
           # what records exist, as observed; never a workflow state (accepted, final, complete): only
           # completion/<task>.json, checked by channel_accept.py stale, makes a Critical task final
           "observed": {"acceptance_record": acc.is_file(), "rejection_records": len(rejections),
                        "latest_review_gate": last_gate.get("gate") if isinstance(last_gate, dict) else None,
                        "latest_review_findings": last_gate.get("findings") if isinstance(last_gate, dict) else None}}
    print(json.dumps(out, indent=2))
    return 0


def main(argv=None) -> int:
    if os.geteuid() == 0:
        print("refusing to run as root (D-016)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--store", required=True)
    r.add_argument("--subject", required=True)
    r.add_argument("--stage", required=True)
    r.add_argument("--actor", required=True)
    r.add_argument("--source", required=True, choices=SOURCES)
    r.add_argument("--file")
    r.add_argument("--since")
    r.add_argument("--until")
    r.add_argument("--tier", choices=TIERS)
    s = sub.add_parser("summary")
    s.add_argument("--store", required=True)
    s.add_argument("--subject", required=True)
    ns = ap.parse_args(argv)
    try:
        if not NAME.fullmatch(ns.subject):
            raise Malformed("subject must look like T123 or RV-1")
        if ns.cmd == "summary":
            return cmd_summary(ns)
        if not STAGE.fullmatch(ns.stage) or not NAME.fullmatch(ns.actor):
            raise Malformed("stage like implementation or review-round-1; actor like lead or codex")
        if (ns.source == "none") != (ns.file is None):
            raise Malformed("--file is required for a model source and not allowed with --source none")
        if ns.source == "claude-print-json" and (ns.since or ns.until):
            raise Malformed("claude -p JSON has no per-response timestamps; record one invocation without "
                            "--since/--until")
        return cmd_record(ns)
    except (Malformed, ca.Reject, ValueError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
