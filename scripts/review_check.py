#!/usr/bin/python3 -ISB
"""Structured review gate (D-034): validate review rounds and the lead's finding dispositions.

Run only as the ordinary user:  /usr/bin/python3 -I -S -B scripts/review_check.py check ...
Standard library only (D-015). Reads records and git objects; executes nothing from the repository.

  check --repo DIR --change-base SHA --target-commit SHA --round REVIEW.md DISPOSITION.md RUN.json [--round ...]
        [--require research-integrity] [--require math] [--acceptance STORE/acceptance/T123.json --mailbox DIR]
        [--contract FILE] [--approval FILE]
        [--store DIR --subject ID]

Each round is a reviewer's `review/1` record, the lead's `disposition/1` record (Markdown files
whose first block is a ```json fence; schemas/README.md) and the `review-run/1` manifest that
review_run.py published with the review (D-038). Rounds are given oldest first. Round 1 is
comprehensive (diff_base = --change-base); every later round is a delta review of the fix diff
(diff_base = the previous round's target, which must be an ancestor of this round's target), binds
the previous round's records by digest, and states the status of every BLOCKING/MAJOR finding still
open from any earlier round. The reviewer's family is the runner's, not the review's: each manifest
must bind the round's review file, target, author family and (from round 2) the previous review and
disposition, and name a backend whose family is the review's reviewer_family, a fresh session (a
different one in every round) and models of that family. The decision lists, per round, the
manifest's sha256 and the request's sha256 it binds.

The gate passes only if every record is valid and bound, the review is cross-family, the project's
REVIEW.md (if the final target has one) was applied, every finding has a disposition, and the final
round has: verdict approve; no CONFIRMED BLOCKING/MAJOR finding; no open BLOCKING/MAJOR finding;
an UNVERIFIED BLOCKING/MAJOR finding only as a recorded limitation with its reason; no earlier
BLOCKING/MAJOR finding left unresolved; no failed number reproduction. MINOR findings never block.
The final round's bindings must still hold: evidence digests are re-hashed from the target tree;
task, result and acceptance digests are compared with --acceptance, which must itself be current
(the channel's stale check against the issued task, the mailbox result and the target); contract
and approval digests are compared with --contract/--approval files or the acceptance record. A
bound digest that nothing given can confirm refuses the gate. With --acceptance, the acceptance
must also name the same commit and tree.
With --store/--subject, a passing or refusing decision is written create-only to
<store>/reviews/<subject>.r<round>.<time>.json.
An acceptance whose required_gates include cross-family-review (a Critical task) is final only
through this gate: --store must be the acceptance's own store and --subject its task, and a passing
decision then also writes <store>/completion/<task>.json (completion/1, create-only) binding the
acceptance, the commit and tree, and the stored decision.
Exit status: 0 gate passes / 1 gate refused / 2 usage error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import channel_accept as ca  # noqa: E402  (strict JSON, safe reads, git hardening)
import review_run as rr  # noqa: E402  (reviewer backends and their families)

Reject = ca.Reject
HEX64, HEX40 = ca.HEX64, ca.HEX40
REVIEW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
FINDING_ID = re.compile(r"F[0-9]+")
RULE_ID = re.compile(r"R-[0-9]{2,}")
RULES_MARK = "HARNESS-REVIEW-RULES"
RULES_BEGIN, RULES_END = f"<!-- {RULES_MARK}-BEGIN -->", f"<!-- {RULES_MARK}-END -->"
FAMILY = re.compile(r"[a-z0-9][a-z0-9._-]*")
SEVERITIES = ("BLOCKING", "MAJOR", "MINOR")
SERIOUS = ("BLOCKING", "MAJOR")
DIMENSIONS = ("implementation", "research-integrity", "math")
RISK_SURFACES = ("interface", "state", "concurrency", "timing", "resource-lifetime", "persistence",
                 "security", "safety", "hardware-command-path", "research-integrity")
VALIDATIONS = ("CONFIRMED", "FALSE", "UNVERIFIED")
ACTIONS = ("fixed", "no-action", "limitation", "open")
PRIOR_STATUS = ("resolved", "unresolved", "withdrawn")
REVIEW_KEYS = {"schema", "id", "round", "previous", "extra_round_reason", "target_commit", "target_tree",
               "diff_base", "bindings", "author_family", "reviewer_family", "reviewer_model", "dimensions",
               "scope", "intent", "project_rules", "risk_surfaces", "findings", "coverage",
               "prior_findings", "reproduction", "verdict"}
DISPOSITION_KEYS = {"schema", "review_id", "review_sha256", "findings", "decided_at"}
RUN_KEYS = {"schema", "round", "target_commit", "target_tree", "author_family", "reviewer", "inputs", "review_sha256",
            "exit_code", "started_at", "finished_at"}
RUN_REVIEWER_KEYS = {"backend", "provider", "family", "executable", "requested_model", "session_id", "fresh_session",
                     "workspace", "models", "model_provider", "session_log"}
RUN_INPUT_KEYS = {"request_sha256", "review_format_sha256", "review_procedure_sha256", "previous_review_sha256",
                  "previous_disposition_sha256", "evidence"}


def text(x, what) -> str:
    if not isinstance(x, str) or not x.strip():
        raise Reject(f"{what} must be a non-empty string")
    return x


def str_list(x, what, allow_empty=True) -> list:
    if not isinstance(x, list) or not all(isinstance(v, str) and v.strip() for v in x) or (not allow_empty and not x):
        raise Reject(f"{what} must be a list of non-empty strings" + ("" if allow_empty else " (not empty)"))
    return x


def hexval(x, rx, what, nullable=False):
    if x is None and nullable:
        return None
    if not isinstance(x, str) or not rx.fullmatch(x):
        raise Reject(f"{what} must be {'40' if rx is HEX40 else '64'}-hex" + (" or null" if nullable else ""))
    return x


# -------------------------------------------------------------------- records
def validate_review(r) -> None:
    ca.fields(r, REVIEW_KEYS, "review")
    if r["schema"] != "review/1" or not isinstance(r["id"], str) or not REVIEW_ID.fullmatch(r["id"]):
        raise Reject("review: schema/id invalid")
    if not ca.is_int(r["round"]) or r["round"] < 1:
        raise Reject("review: round must be an integer >= 1")
    if r["previous"] is not None:
        ca.fields(r["previous"], {"review_sha256", "disposition_sha256"}, "review previous")
        hexval(r["previous"]["review_sha256"], HEX64, "review previous.review_sha256")
        hexval(r["previous"]["disposition_sha256"], HEX64, "review previous.disposition_sha256")
    if r["extra_round_reason"] is not None:
        text(r["extra_round_reason"], "review extra_round_reason")
    for k in ("target_commit", "target_tree", "diff_base"):
        hexval(r[k], HEX40, f"review {k}")
    b = r["bindings"]
    ca.fields(b, {"task_sha256", "result_sha256", "acceptance_sha256", "contract_sha256", "approval_sha256",
                  "evidence"}, "review bindings")
    for k in ("task_sha256", "result_sha256", "acceptance_sha256", "contract_sha256", "approval_sha256"):
        hexval(b[k], HEX64, f"review bindings.{k}", nullable=True)
    if not isinstance(b["evidence"], list):
        raise Reject("review bindings.evidence must be a list")
    for e in b["evidence"]:
        ca.fields(e, {"path", "sha256"}, "review evidence entry")
        ca.check_relpath(e["path"], "review evidence path")
        hexval(e["sha256"], HEX64, "review evidence sha256")
    for k in ("author_family", "reviewer_family"):
        if not isinstance(r[k], str) or not FAMILY.fullmatch(r[k]):
            raise Reject(f"review {k} must be a lowercase family label (claude, gpt, ...; unknown if not known)")
    text(r["reviewer_model"], "review reviewer_model")
    dims = str_list(r["dimensions"], "review dimensions", allow_empty=False)
    if len(set(dims)) != len(dims) or not set(dims) <= set(DIMENSIONS) or "implementation" not in dims:
        raise Reject(f"review dimensions must be distinct values of {DIMENSIONS} and include implementation")
    sc = r["scope"]
    ca.fields(sc, {"files_inspected", "commands_run", "not_inspected"}, "review scope")
    str_list(sc["files_inspected"], "review scope.files_inspected", allow_empty=False)
    str_list(sc["commands_run"], "review scope.commands_run")
    str_list(sc["not_inspected"], "review scope.not_inspected")
    it = r["intent"]
    ca.fields(it, {"intended_change", "must_preserve"}, "review intent")
    text(it["intended_change"], "review intent.intended_change")
    str_list(it["must_preserve"], "review intent.must_preserve")
    pr = r["project_rules"]
    ca.fields(pr, {"path", "sha256", "considered"}, "review project_rules")
    if pr["path"] not in (None, "REVIEW.md"):
        raise Reject("review project_rules.path must be REVIEW.md or null")
    hexval(pr["sha256"], HEX64, "review project_rules.sha256", nullable=True)
    if not isinstance(pr["considered"], list) or not all(isinstance(x, str) and RULE_ID.fullmatch(x)
                                                         for x in pr["considered"]):
        raise Reject("review project_rules.considered must be a list of rule IDs (R-01, ...)")
    rs = str_list(r["risk_surfaces"], "review risk_surfaces")
    if not set(rs) <= set(RISK_SURFACES) or len(set(rs)) != len(rs):
        raise Reject(f"review risk_surfaces must be distinct values of {RISK_SURFACES}")
    if not isinstance(r["findings"], list):
        raise Reject("review findings must be a list")
    seen = set()
    for f in r["findings"]:
        ca.fields(f, {"id", "severity", "location", "rule", "invariant", "scenario", "evidence"}, "review finding")
        if not isinstance(f["id"], str) or not FINDING_ID.fullmatch(f["id"]) or f["id"] in seen:
            raise Reject("review finding id invalid or duplicate (F1, F2, ...)")
        seen.add(f["id"])
        if f["severity"] not in SEVERITIES:
            raise Reject(f"review finding {f['id']}: severity must be one of {SEVERITIES}")
        if f["rule"] is not None and (not isinstance(f["rule"], str) or not RULE_ID.fullmatch(f["rule"])):
            raise Reject(f"review finding {f['id']}: rule must be a rule ID or null")
        for k in ("location", "invariant", "scenario", "evidence"):
            text(f[k], f"review finding {f['id']} {k}")
    if not isinstance(r["coverage"], list):
        raise Reject("review coverage must be a list")
    for c in r["coverage"]:
        ca.fields(c, {"criterion", "verifier"}, "review coverage entry")
        text(c["criterion"], "review coverage criterion")
        if c["verifier"] is not None:
            text(c["verifier"], "review coverage verifier")
    if not isinstance(r["prior_findings"], list):
        raise Reject("review prior_findings must be a list")
    for p in r["prior_findings"]:
        ca.fields(p, {"round", "id", "status"}, "review prior finding")
        if not ca.is_int(p["round"]) or not 1 <= p["round"] < r["round"] or not isinstance(p["id"], str) \
                or not FINDING_ID.fullmatch(p["id"]) or p["status"] not in PRIOR_STATUS:
            raise Reject(f"review prior finding invalid (an earlier round, an F-id, status one of {PRIOR_STATUS})")
    if r["reproduction"] is not None:
        rp = r["reproduction"]
        ca.fields(rp, {"quantity", "reported", "reproduced", "match"}, "review reproduction")
        for k in ("quantity", "reported", "reproduced"):
            text(rp[k], f"review reproduction.{k}")
        if not isinstance(rp["match"], bool):
            raise Reject("review reproduction.match must be true or false")
    if r["verdict"] not in ("approve", "reject"):
        raise Reject("review verdict must be approve or reject")


def validate_disposition(d, review) -> dict:
    """Returns {finding id: disposition entry}; every finding needs exactly one entry."""
    ca.fields(d, DISPOSITION_KEYS, "disposition")
    if d["schema"] != "disposition/1" or d["review_id"] != review["id"]:
        raise Reject("disposition: schema invalid or review_id does not match the review")
    hexval(d["review_sha256"], HEX64, "disposition review_sha256")
    try:
        if not isinstance(d["decided_at"], str) or _dt.datetime.fromisoformat(d["decided_at"]).tzinfo is None:
            raise ValueError
    except ValueError:
        raise Reject("disposition: decided_at must be ISO-8601 with an offset") from None
    if not isinstance(d["findings"], list):
        raise Reject("disposition findings must be a list")
    severity = {f["id"]: f["severity"] for f in review["findings"]}
    out = {}
    for e in d["findings"]:
        ca.fields(e, {"id", "validation", "evidence", "action", "note"}, "disposition entry")
        fid = e["id"]
        if fid not in severity:
            raise Reject(f"disposition for a finding the review does not have: {fid}")
        if fid in out:
            raise Reject(f"duplicate disposition: {fid}")
        if e["validation"] not in VALIDATIONS or e["action"] not in ACTIONS:
            raise Reject(f"disposition {fid}: validation one of {VALIDATIONS}, action one of {ACTIONS}")
        text(e["evidence"], f"disposition {fid} evidence (the source line, reproduction, or counter-evidence)")
        if e["note"] is not None:
            text(e["note"], f"disposition {fid} note")
        v, a, sev = e["validation"], e["action"], severity[fid]
        if v == "FALSE" and a != "no-action":
            raise Reject(f"disposition {fid}: a FALSE finding takes no action")
        if v == "CONFIRMED" and a == "no-action":
            raise Reject(f"disposition {fid}: a CONFIRMED finding is fixed, left open, or recorded as a limitation")
        if v == "CONFIRMED" and a == "limitation" and sev in SERIOUS:
            raise Reject(f"disposition {fid}: a CONFIRMED {sev} finding cannot be accepted as a limitation")
        if v == "UNVERIFIED" and a not in ("limitation", "open"):
            raise Reject(f"disposition {fid}: an UNVERIFIED finding is a recorded limitation or stays open")
        if a == "limitation" and e["note"] is None:
            raise Reject(f"disposition {fid}: a limitation needs a note (why it cannot be verified or fixed "
                         "now, and why the risk is acceptable)")
        out[fid] = e
    missing = sorted(set(severity) - set(out), key=lambda x: int(x[1:]))
    if missing:
        raise Reject(f"finding disposition missing: {', '.join(missing)}")
    return out


def validate_run(m) -> None:
    """review-run/1 structure; whether it binds its round is decided in evaluate()."""
    ca.fields(m, RUN_KEYS, "review-run")
    if m["schema"] != "review-run/1" or not ca.is_int(m["round"]) or m["round"] < 1:
        raise Reject("review-run: schema or round invalid")
    for k in ("target_commit", "target_tree"):
        hexval(m[k], HEX40, f"review-run {k}")
    hexval(m["review_sha256"], HEX64, "review-run review_sha256")
    if not isinstance(m["author_family"], str) or not FAMILY.fullmatch(m["author_family"]):
        raise Reject("review-run author_family must be a lowercase family label")
    rv = m["reviewer"]
    ca.fields(rv, RUN_REVIEWER_KEYS, "review-run reviewer")
    if rv["backend"] not in rr.BACKENDS or {k: rv[k] for k in ("provider", "family")} != rr.BACKENDS[rv["backend"]]:
        raise Reject("review-run reviewer: backend unknown, or its provider and family are not the backend's")
    text(rv["session_id"], "review-run reviewer session_id")
    text(rv["executable"], "review-run reviewer executable")
    if rv["fresh_session"] is not True:
        raise Reject("review-run reviewer: the session is not attested as new")
    if not isinstance(rv["models"], list) or not rv["models"] or \
            not all(rr.model_family_ok(rv["family"], x) for x in rv["models"]):
        raise Reject(f"review-run reviewer: models must be reported and all of the {rv['family']} family")
    if not isinstance(rv["session_log"], dict) or set(rv["session_log"]) != {"kind", "path", "sha256"}:
        raise Reject("review-run reviewer session_log: fields mismatch")
    if rv["session_log"]["kind"] != rr.LOG_KIND[rv["backend"]]:
        raise Reject(f"review-run reviewer session_log: a {rv['backend']} session log is a {rr.LOG_KIND[rv['backend']]}")
    text(rv["session_log"]["path"], "review-run reviewer session_log.path")
    hexval(rv["session_log"]["sha256"], HEX64, "review-run reviewer session_log.sha256")
    if not isinstance(rv["workspace"], str) or not rr.WORKSPACE.fullmatch(rv["workspace"]):
        raise Reject("review-run reviewer workspace must be a review_run.py workspace path")
    i = m["inputs"]
    ca.fields(i, RUN_INPUT_KEYS, "review-run inputs")
    for k in ("request_sha256", "review_format_sha256", "review_procedure_sha256"):
        hexval(i[k], HEX64, f"review-run inputs.{k}")
    for k in ("previous_review_sha256", "previous_disposition_sha256"):
        hexval(i[k], HEX64, f"review-run inputs.{k}", nullable=True)
    if not isinstance(i["evidence"], list):
        raise Reject("review-run inputs.evidence must be a list")
    for e in i["evidence"]:
        ca.fields(e, {"name", "sha256"}, "review-run evidence entry")
        text(e["name"], "review-run evidence name")
        hexval(e["sha256"], HEX64, "review-run evidence sha256")
    if m["exit_code"] != 0:
        raise Reject("review-run: the reviewer did not exit 0")


def read_round(review_p: Path, disp_p: Path, run_p=None):
    rb = ca.read_nofollow(Path(os.path.abspath(review_p)), "review")
    db = ca.read_nofollow(Path(os.path.abspath(disp_p)), "disposition")
    review, _ = ca.read_record(rb, "review")
    validate_review(review)
    disp, _ = ca.read_record(db, "disposition")
    if isinstance(disp, dict) and disp.get("review_sha256") != ca.sha256(rb):
        raise Reject(f"disposition {disp_p.name} does not bind the review file it follows")
    entries = validate_disposition(disp, review)
    if run_p is None:
        raise Reject(f"round {review['round']}: no review-run/1 manifest (run each round with review_run.py and "
                     "give its .run.json as the third file of --round)")
    mb = ca.read_nofollow(Path(os.path.abspath(run_p)), "review-run manifest")
    try:
        run = ca.strict_json(mb.decode("utf-8"))
    except UnicodeDecodeError:
        raise Reject("review-run manifest: not UTF-8") from None
    validate_run(run)
    check_session(run, rb)
    return review, ca.sha256(rb), entries, ca.sha256(db), run, ca.sha256(mb)


def check_session(run: dict, review: bytes) -> None:
    """Re-read the session log the backend's CLI wrote (outside any worker's reach: under the backend's
    own log home) and require it to show what the manifest claims: the same bytes, this session only,
    run in the recorded workspace, started after the runner started, prompted once with exactly the
    prompt the runner builds from the manifest (commit, tree, round, and every input with its sha256),
    the review as its last message, and the manifest's models. A manifest alone is not evidence."""
    rv, n = run["reviewer"], run["round"]
    home = os.path.abspath(rr.log_home(rv["backend"]))
    path = os.path.abspath(rv["session_log"]["path"])
    if not path.startswith(home + os.sep):
        raise Reject(f"round {n}: the session log is not under the {rv['backend']} log home {home}")
    own = rr.find_log(rv["backend"], rv["session_id"])
    if own is None or os.path.abspath(own) != path:
        raise Reject(f"round {n}: the session log is not the one log the {rv['backend']} CLI keeps for the session")
    try:
        data = ca.read_nofollow(Path(path), "session log")
    except Reject as e:
        raise Reject(f"round {n}: the reviewer's session log cannot be read ({e})") from None
    if ca.sha256(data) != rv["session_log"]["sha256"]:
        raise Reject(f"round {n}: the reviewer's session log changed since the run")
    since = rr.stamp(run["started_at"])
    if since is None:
        raise Reject(f"round {n}: review-run started_at must be ISO-8601 with an offset")
    ev = rr.session_evidence(rv["backend"], data, rv["session_id"], rv["workspace"], review, since,
                             rr.expected_prompt(run))
    if ev["problems"]:
        raise Reject(f"round {n}: the session log does not attest this review: " + "; ".join(ev["problems"]))
    if ev["models"] != sorted(rv["models"]):
        raise Reject(f"round {n}: the manifest's models are not the session log's")


# ------------------------------------------------------------------------ git
def review_rules_at(repo: Path, commit: str):
    """(sha256, rule IDs) of REVIEW.md at the top of commit's tree, or (None, set()) if it has none."""
    blob = file_at(repo, commit, "REVIEW.md")
    if blob is None:
        return None, set()
    try:
        body = blob.decode("utf-8")
    except UnicodeDecodeError:
        raise Reject("REVIEW.md is not UTF-8") from None
    return ca.sha256(blob), rule_ids(body)


def rule_ids(body: str) -> set:
    """Rule IDs declared in REVIEW.md. Only the lines between the two marker lines are read; the rest
    of the file is prose for people and is never parsed (headings, code and R-NN elsewhere are not
    rules). Each marker is alone on its line, appears once, and BEGIN comes before END. Every
    non-blank line between them is `R-NN | scope | invariant | how to verify`; anything else, an
    empty region or a repeated ID refuses."""
    lines = body.splitlines()
    if body.count(RULES_MARK) != 2 or lines.count(RULES_BEGIN) != 1 or lines.count(RULES_END) != 1:
        raise Reject(f"REVIEW.md must hold the lines {RULES_BEGIN} and {RULES_END} once each, alone on their "
                     f"lines, and mention {RULES_MARK} nowhere else")
    begin, end = lines.index(RULES_BEGIN), lines.index(RULES_END)
    if end < begin:
        raise Reject("REVIEW.md: the rules END marker comes before BEGIN")
    ids = set()
    for no, line in enumerate(lines[begin + 1:end], begin + 2):
        if not line.strip():
            continue
        fields = [f.strip() for f in line.split("|")]
        if len(fields) != 4 or not all(fields) or not RULE_ID.fullmatch(fields[0]):
            raise Reject(f"REVIEW.md line {no}: a rule line is `R-NN | scope | invariant | how to verify`")
        if fields[0] in ids:
            raise Reject(f"REVIEW.md line {no}: rule {fields[0]} is declared twice")
        ids.add(fields[0])
    if not ids:
        raise Reject("REVIEW.md: the rule region declares no rule")
    return ids


def file_at(repo: Path, commit: str, path: str):
    """Bytes of one regular file in commit's tree, None if absent. Only that entry is inspected,
    so submodules or symlinks elsewhere in the tree do not matter."""
    out = ca.git(repo, "ls-tree", "-z", "--full-tree", commit, "--", path).split(b"\0")
    entries = [e for e in out if e]
    if not entries:
        return None
    meta, name = entries[0].split(b"\t", 1)
    mode, typ, oid = meta.decode("ascii").split(" ")
    if name.decode("utf-8", "replace") != path or typ != "blob" or mode not in ("100644", "100755"):
        raise Reject(f"{path} at {commit[:12]} is not a regular file")
    return ca.read_blobs(repo, [oid])[oid]


def is_ancestor(repo: Path, a: str, b: str) -> bool:
    r = subprocess.run([ca.GIT, *ca.GIT_SAFE, "-C", str(repo), "merge-base", "--is-ancestor", a, b],
                       capture_output=True, env=ca.GIT_ENV, check=False)
    return r.returncode == 0


# ----------------------------------------------------------------------- gate
def evaluate(repo: Path, change_base: str, target_commit: str, rounds: list, require: list, acceptance,
             files=None) -> dict:
    """Raises Reject for malformed or unbound input; returns the decision otherwise.
    acceptance is None or (record, sha256 of its bytes, stale reasons); files as binding_problems."""
    if not HEX40.fullmatch(target_commit) or not HEX40.fullmatch(change_base):
        raise Reject("target commit and change base must be 40-hex")
    repo = ca.real_dir(repo, "repo")
    ca.git(repo, "rev-parse", "--verify", "--quiet", f"{target_commit}^{{commit}}")
    ca.git(repo, "rev-parse", "--verify", "--quiet", f"{change_base}^{{commit}}")
    target_tree = ca.git(repo, "rev-parse", f"{target_commit}^{{tree}}").decode().strip()
    if not rounds:
        raise Reject("no review round given")
    for given in rounds:
        if len(given) not in (2, 3):
            raise Reject("each round is REVIEW DISPOSITION RUN")
    parsed = [read_round(*(Path(f) for f in given)) for given in rounds]
    reasons = []
    first = parsed[0][0]
    open_serious = {}  # (round, id) -> severity of every BLOCKING/MAJOR finding not yet closed
    sessions = set()
    for i, (rv, rsha, entries, dsha, run, _) in enumerate(parsed):
        n = i + 1
        if rv["round"] != n:
            raise Reject(f"round {n}: record says round {rv['round']} (give rounds oldest first, none missing)")
        if (rv["author_family"], rv["reviewer_family"]) != (first["author_family"], first["reviewer_family"]):
            raise Reject(f"round {n}: author or reviewer family differs from round 1")
        if run["round"] != n or run["review_sha256"] != rsha or \
                (run["target_commit"], run["target_tree"]) != (rv["target_commit"], rv["target_tree"]):
            raise Reject(f"round {n}: the review-run manifest does not bind this round's review file and target")
        if run["author_family"] != rv["author_family"] or run["reviewer"]["family"] != rv["reviewer_family"]:
            raise Reject(f"round {n}: the review claims author {rv['author_family']} and reviewer "
                         f"{rv['reviewer_family']}, but the runner recorded author {run['author_family']} and a "
                         f"{run['reviewer']['backend']} reviewer of family {run['reviewer']['family']}")
        if run["reviewer"]["session_id"] in sessions:
            raise Reject(f"round {n}: reuses an earlier round's reviewer session (every round is a fresh session)")
        sessions.add(run["reviewer"]["session_id"])
        if n == 1 and (run["inputs"]["previous_review_sha256"], run["inputs"]["previous_disposition_sha256"]) != \
                (None, None):
            raise Reject("round 1: the review-run manifest names previous review files")
        ca.git(repo, "rev-parse", "--verify", "--quiet", f"{rv['target_commit']}^{{commit}}")
        if ca.git(repo, "rev-parse", f"{rv['target_commit']}^{{tree}}").decode().strip() != rv["target_tree"]:
            raise Reject(f"round {n}: target_tree is not the tree of target_commit")
        if not is_ancestor(repo, rv["target_commit"], target_commit):
            raise Reject(f"round {n}: its target is not an ancestor of the final target")
        if n == 1:
            if rv["previous"] is not None or rv["prior_findings"]:
                raise Reject("round 1 is comprehensive: previous must be null and prior_findings empty")
            if rv["diff_base"] != change_base:
                raise Reject("round 1 is comprehensive: its diff_base must be the change base")
            if change_base == rv["target_commit"] or not is_ancestor(repo, change_base, rv["target_commit"]):
                raise Reject("round 1: the change base must be a proper ancestor of its target")
        else:
            prev, prev_sha, _, prev_dsha, _, _ = parsed[i - 1]
            if rv["previous"] != {"review_sha256": prev_sha, "disposition_sha256": prev_dsha}:
                raise Reject(f"round {n}: previous does not bind round {n - 1}'s review and disposition")
            if (run["inputs"]["previous_review_sha256"], run["inputs"]["previous_disposition_sha256"]) != \
                    (prev_sha, prev_dsha):
                raise Reject(f"round {n}: the reviewer was not given round {n - 1}'s review and disposition "
                             "(review-run manifest)")
            if rv["diff_base"] != prev["target_commit"]:
                raise Reject(f"round {n}: a delta review's diff_base must be round {n - 1}'s target")
            if not is_ancestor(repo, prev["target_commit"], rv["target_commit"]):
                raise Reject(f"round {n}: round {n - 1}'s target is not an ancestor of this round's target "
                             "(a delta review reviews a fix that descends from the previous round)")
            got = [(p["round"], p["id"]) for p in rv["prior_findings"]]
            if sorted(got) != sorted(open_serious) or len(set(got)) != len(got):
                want = ", ".join(f"r{r}:{f}" for r, f in sorted(open_serious))
                raise Reject(f"round {n}: prior_findings must list exactly the BLOCKING/MAJOR findings still "
                             f"open from earlier rounds [{want}]")
            for p in rv["prior_findings"]:
                orig_rv, _, orig_entries, _, _, _ = parsed[p["round"] - 1]
                e = orig_entries[p["id"]]
                if p["status"] == "resolved" and rv["target_tree"] == orig_rv["target_tree"]:
                    raise Reject(f"round {n}: r{p['round']}:{p['id']} is resolved only by a fix: the reviewed "
                                 "tree must differ from the one the finding was made on")
                if p["status"] == "withdrawn" and e["validation"] == "CONFIRMED":
                    raise Reject(f"round {n}: r{p['round']}:{p['id']} was CONFIRMED by the lead; it cannot be "
                                 "withdrawn, only resolved by a fix")
                if p["status"] != "unresolved":
                    del open_serious[(p["round"], p["id"])]
        for f in rv["findings"]:
            if f["severity"] in SERIOUS:
                open_serious[(n, f["id"])] = f["severity"]
        if n >= 3 and rv["extra_round_reason"] is None:
            raise Reject(f"round {n}: rounds after the second need extra_round_reason")
        rules_sha, rule_ids = review_rules_at(repo, rv["target_commit"])
        pr = rv["project_rules"]
        if rules_sha is None:
            if pr != {"path": None, "sha256": None, "considered": []} or any(f["rule"] for f in rv["findings"]):
                raise Reject(f"round {n}: the target has no REVIEW.md, so project_rules must be empty "
                             "and findings cite no rule")
        else:
            if pr["path"] != "REVIEW.md" or pr["sha256"] != rules_sha:
                raise Reject(f"round {n}: REVIEW.md exists at the target; project_rules must bind its sha256")
            unknown = sorted({x for x in pr["considered"] if x not in rule_ids} |
                             {f["rule"] for f in rv["findings"] if f["rule"] and f["rule"] not in rule_ids})
            if unknown:
                raise Reject(f"round {n}: rule IDs not defined in REVIEW.md: {', '.join(unknown)}")
            if not pr["considered"]:
                reasons.append(f"round {n}: REVIEW.md exists but no project rule was recorded as considered")
    last, last_sha, last_entries, last_dsha, last_run, _ = parsed[-1]
    fams = (last_run["author_family"], last_run["reviewer"]["family"])
    relation = ("unknown" if "unknown" in fams else "same-family" if fams[0] == fams[1] else "different-family")
    if relation != "different-family":
        reasons.append(f"review relation is {relation}; a different-family reviewer is required (D-008)")
    if last["target_commit"] != target_commit or last["target_tree"] != target_tree:
        reasons.append("the final round does not review the target commit and tree")
    for dim in require:
        for rv, label in ((first, "round 1"), (last, "the final round")):
            if dim not in rv["dimensions"]:
                reasons.append(f"{label} lacks the required dimension {dim}")
    for rv, *_ in parsed:
        rp = rv["reproduction"]
        if rp is not None and not rp["match"]:
            reasons.append(f"round {rv['round']}: reproduced {rp['quantity']} does not match the reported value")
    if "research-integrity" in require and all(rv["reproduction"] is None for rv, *_ in parsed):
        reasons.append("research-integrity review without a reported-number reproduction")
    if "research-integrity" in require:
        for k in ("contract_sha256", "approval_sha256"):
            if last["bindings"][k] is None:
                reasons.append(f"research-integrity review: the final round must bind {k}")
    if last["verdict"] != "approve":
        reasons.append("the final round's verdict is reject")
    sev = {f["id"]: f["severity"] for f in last["findings"]}
    for fid, e in sorted(last_entries.items(), key=lambda kv: int(kv[0][1:])):
        if sev[fid] not in SERIOUS:
            continue
        if e["validation"] == "CONFIRMED":
            reasons.append(f"{fid}: CONFIRMED {sev[fid]} in the reviewed commit"
                           + (" (fixed later: review the fix in a delta round)" if e["action"] == "fixed" else ""))
        elif e["action"] == "open":
            reasons.append(f"{fid}: {e['validation']} {sev[fid]} finding left open")
    for p in last["prior_findings"]:
        if p["status"] == "unresolved":
            reasons.append(f"earlier finding r{p['round']}:{p['id']} is unresolved in the final round")
    reasons += binding_problems(repo, target_commit, last["bindings"],
                                acceptance[:2] if acceptance is not None else None, files or {})
    if acceptance is not None:
        reasons += [f"the channel acceptance is stale: {r}" for r in acceptance[2]]
        if "cross-family-review" in ca.acc_gates(acceptance[0]):
            reasons += [f"a Critical task's final round must bind {k}" for k in ("task_sha256", "result_sha256")
                        if last["bindings"][k] is None]
        if acceptance[0].get("target_commit") != target_commit or acceptance[0].get("target_tree") != target_tree:
            reasons.append("the channel acceptance names a different commit or tree than the review")
    counts = {v: sum(1 for _, _, ents, *_ in parsed for e in ents.values() if e["validation"] == v)
              for v in VALIDATIONS}
    return {"schema": "review-gate/1", "gate": "refused" if reasons else "pass", "reasons": reasons,
            "target_commit": target_commit, "target_tree": target_tree, "rounds": len(parsed),
            "relation": relation, "author_family": fams[0], "reviewer_family": fams[1],
            "reviews": [{"id": rv["id"], "round": rv["round"], "review_sha256": rs, "disposition_sha256": ds,
                         "run_sha256": ms, "request_sha256": run["inputs"]["request_sha256"],
                         "backend": run["reviewer"]["backend"], "session_id": run["reviewer"]["session_id"],
                         "models": run["reviewer"]["models"],
                         "verdict": rv["verdict"], "findings": len(rv["findings"])}
                        for rv, rs, _, ds, run, ms in parsed],
            "findings": {"total": sum(len(rv["findings"]) for rv, *_ in parsed),
                         "confirmed": counts["CONFIRMED"], "false": counts["FALSE"],
                         "unverified": counts["UNVERIFIED"]},
            "decided_at": ca.now()}


def binding_problems(repo: Path, target_commit: str, b: dict, acceptance, files: dict) -> list:
    """Every non-null digest the final round bound must still match what it names.
    files: {"contract_sha256": digest of --contract, "approval_sha256": digest of --approval}."""
    out = []
    acc, acc_sha = acceptance if acceptance is not None else (None, None)
    for k in ("task_sha256", "result_sha256", "acceptance_sha256", "contract_sha256", "approval_sha256"):
        sources = []
        if acc is not None:
            sources.append(("the acceptance record", acc_sha if k == "acceptance_sha256" else acc.get(k)))
        if files.get(k) is not None:
            sources.append((f"--{k.split('_')[0]}", files[k]))
        if b[k] is None:
            if files.get(k) is not None:
                out.append(f"--{k.split('_')[0]} was given but the final round does not bind {k}")
            continue
        sources = [(name, v) for name, v in sources if v is not None]
        if not sources:
            out.append(f"bound {k} cannot be checked: give --acceptance"
                       + (f" or --{k.split('_')[0]}" if k in ("contract_sha256", "approval_sha256") else ""))
        for name, v in sources:
            if v != b[k]:
                out.append(f"bound {k} no longer matches {name} (stale review)")
    for e in b["evidence"]:
        data = file_at(repo, target_commit, e["path"])
        if data is None or ca.sha256(data) != e["sha256"]:
            out.append(f"bound evidence {e['path']} is missing from the target or its digest changed")
    return out


def load_acceptance(p: str, mailbox: str, repo: str, target_commit: str):
    """(record, sha256, stale reasons) for <store>/acceptance/<ID>.json, checked as the channel's
    stale command does: issued task, mailbox result, target tree and evidence must be unchanged."""
    path = Path(os.path.abspath(p))
    raw = ca.read_nofollow(path, "acceptance")
    acc = ca.strict_json(raw.decode("utf-8"))
    ca.acceptance_fields(acc)
    if acc["schema"] != "acceptance/1" or acc["verdict"] != "accepted" or \
            path.parent.name != "acceptance" or path.name != f"{acc['task_id']}.json":
        raise Reject("--acceptance must be a positive acceptance/1 at <store>/acceptance/<task>.json")
    stale = ca.stale_reasons(path.parent.parent, Path(mailbox), Path(repo), acc["task_id"], target_commit)
    return acc, ca.sha256(raw), stale


def main(argv=None) -> int:
    if os.geteuid() == 0:
        print("refusing to run as root (D-016)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--repo", required=True)
    c.add_argument("--change-base", required=True)
    c.add_argument("--target-commit", required=True)
    c.add_argument("--round", nargs="+", action="append", required=True, metavar="FILE",
                   help="REVIEW DISPOSITION RUN (the review-run/1 manifest review_run.py wrote beside the review)")
    c.add_argument("--require", action="append", default=[], choices=["research-integrity", "math"])
    c.add_argument("--acceptance")
    c.add_argument("--mailbox")
    c.add_argument("--contract")
    c.add_argument("--approval")
    c.add_argument("--store")
    c.add_argument("--subject")
    ns = ap.parse_args(argv)
    if (ns.store is None) != (ns.subject is None) or (ns.subject and not REVIEW_ID.fullmatch(ns.subject)):
        print(json.dumps({"error": "--store and --subject go together; subject like T123 or RV-1"}), file=sys.stderr)
        return 2
    acc = None
    try:
        if (ns.acceptance is None) != (ns.mailbox is None):
            raise Reject("--acceptance and --mailbox go together (the acceptance is checked for staleness)")
        acc = load_acceptance(ns.acceptance, ns.mailbox, ns.repo, ns.target_commit) if ns.acceptance else None
        def hash_files():
            return {k: ca.sha256(ca.read_nofollow(Path(os.path.abspath(v)), k.split("_")[0]))
                    for k, v in (("contract_sha256", ns.contract), ("approval_sha256", ns.approval)) if v}
        files = hash_files()
        decision = evaluate(Path(ns.repo), ns.change_base, ns.target_commit, ns.round, ns.require, acc, files)
        decision["required_gates"] = ca.acc_gates(acc[0]) if acc is not None else None
        critical = acc is not None and "cross-family-review" in decision["required_gates"]
        if critical and (not ns.store or ns.subject != acc[0]["task_id"] or
                         os.path.realpath(ns.store) != os.path.realpath(Path(os.path.abspath(ns.acceptance)).parent.parent)):
            decision["reasons"].append("a Critical task's acceptance completes only with --store <its own lead store> "
                                       f"--subject {acc[0]['task_id']}")
            decision["gate"] = "refused"
        if critical:  # the review covers the whole accepted change: round 1 starts at the issued base commit
            store = Path(os.path.abspath(ns.acceptance)).parent.parent
            task, _ = ca.read_record(ca.read_nofollow(store / "issued" / f"{acc[0]['task_id']}.md", "issued task"),
                                     "issued task")
            if ns.change_base != task.get("base_commit"):
                decision["reasons"].append(f"a Critical task's review must start at its issued base commit "
                                           f"{task.get('base_commit')} (--change-base)")
                decision["gate"] = "refused"
        if decision["gate"] == "pass":  # inputs may have moved while the rounds were evaluated
            moved = [f"{k.split('_')[0]} file changed" for k, v in hash_files().items() if v != files[k]]
            if acc is not None:
                again = load_acceptance(ns.acceptance, ns.mailbox, ns.repo, ns.target_commit)
                moved += again[2] + (["acceptance record changed"] if again[1] != acc[1] else [])
            if moved:
                decision.update(gate="refused", reasons=["an input changed during the check: " + "; ".join(moved)])
    except (Reject, OSError) as e:
        critical = False
        decision = {"schema": "review-gate/1", "gate": "refused",
                    "reasons": [str(e) if isinstance(e, Reject) else f"I/O error: {e.strerror}"],
                    "target_commit": ns.target_commit, "decided_at": ca.now()}
    # the task this decision is for, by id and digest (null without --acceptance): a completion may use
    # only a decision bound to its own task, task digest and acceptance (D-038)
    decision.update(subject=ns.subject, task_id=acc[0]["task_id"] if acc else None,
                    task_sha256=acc[0]["task_sha256"] if acc else None, acceptance_sha256=acc[1] if acc else None)
    decision["completion"] = None
    if ns.store:
        d = ca.ensure_dir(Path(ns.store) / "reviews", "review store")
        name = f"{ns.subject}.r{decision.get('rounds', 0)}.{_dt.datetime.now().strftime('%Y%m%dT%H%M%S')}." \
               f"{os.urandom(3).hex()}.json"
        raw = (json.dumps(decision, indent=2) + "\n").encode()
        ca.write_exclusive(d / name, raw, "review gate record")
        if critical and decision["gate"] == "pass":
            decision["completion"] = complete(Path(ns.store), acc, decision, name, raw)
    print(json.dumps(decision, indent=2))
    return 0 if decision["gate"] == "pass" else 1


def complete(store: Path, acc, decision: dict, name: str, raw: bytes) -> dict:
    """Write completion/<task>.json (create-only): every required gate passed for one commit and tree."""
    rec, acc_sha, _ = acc
    out = {"schema": "completion/1", "task_id": rec["task_id"], "tier": rec["tier"],
           "required_gates": rec["required_gates"], "target_commit": decision["target_commit"],
           "target_tree": decision["target_tree"], "task_sha256": rec["task_sha256"],
           "result_sha256": rec["result_sha256"], "acceptance_sha256": acc_sha,
           "review_gate": {"record": f"reviews/{name}", "record_sha256": ca.sha256(raw), "rounds": decision["rounds"],
                           "relation": decision["relation"], "author_family": decision["author_family"],
                           "reviewer_family": decision["reviewer_family"],
                           "reviews": [{k: r[k] for k in ("review_sha256", "disposition_sha256", "run_sha256",
                                                          "request_sha256")} for r in decision["reviews"]]},
           "decided_at": ca.now()}
    path = ca.ensure_dir(store / "completion", "completion store") / f"{rec['task_id']}.json"
    try:
        ca.write_exclusive(path, (json.dumps(out, indent=2) + "\n").encode(), "completion record")
    except Reject:
        return {"path": str(path), "written": False, "reason": "a completion record already exists for this task"}
    return {"path": str(path), "written": True}


if __name__ == "__main__":
    sys.exit(main())
