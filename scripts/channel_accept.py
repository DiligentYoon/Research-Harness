#!/usr/bin/python3 -ISB
"""File-channel v1: issue tasks, validate results, write acceptance records.

Run only as: /usr/bin/python3 -I -S -B scripts/channel_accept.py <command> ...
Standard library only (D-015). Executes worker-submitted checks only inside
`codex sandbox` with workspace-write on a fresh export (D-014).

Commands:
  issue  --store DIR --mailbox DIR TASK.md
  accept --store DIR --mailbox DIR --checkout DIR --task-id ID [--codex PATH]
  stale  --store DIR --checkout DIR --task-id ID
Exit status: 0 accepted / not stale; 1 rejected / stale; 2 usage or input error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
TASK_ID = re.compile(r"T[0-9]{3,}")
STATUS = re.compile(r"STATUS: (DONE|BLOCKED — .+|NEEDS-INPUT — .+)")
FENCE = re.compile(r"\A```json\n(.*?)\n```", re.S)


class Reject(Exception):
    """A validation failure that must block acceptance."""


# ---------------------------------------------------------------- strict JSON
def _no_dupes(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Reject(f"duplicate JSON key: {k}")
        out[k] = v
    return out


def _no_const(name):
    raise Reject(f"non-finite number not allowed: {name}")


def strict_json(text: str):
    try:
        return json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_no_const)
    except json.JSONDecodeError as e:
        raise Reject(f"invalid JSON: {e}") from None


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_record_md(p: Path) -> tuple[dict, str]:
    """Return (record, full_text) of a Markdown file starting with a ```json block."""
    if p.is_symlink() or not p.is_file():
        raise Reject(f"not a regular file: {p.name}")
    text = p.read_text(encoding="utf-8")
    m = FENCE.match(text)
    if not m:
        raise Reject(f"{p.name}: first block must be a ```json fence")
    return strict_json(m.group(1)), text


def check_relpath(s: str) -> str:
    if not isinstance(s, str) or not s or s.startswith("/") or "\\" in s:
        raise Reject(f"path must be relative POSIX: {s!r}")
    parts = s[:-1].split("/") if s.endswith("/") else s.split("/")
    if any(x in ("..", ".", "") for x in parts):
        raise Reject(f"path not normalized or escaping: {s!r}")
    return s


def under(path: str, prefixes: list[str]) -> bool:
    return any(path == p.rstrip("/") or path.startswith(p.rstrip("/") + "/") for p in prefixes)


# -------------------------------------------------------------------- schemas
def validate_task(t: dict) -> None:
    need = {"schema", "id", "parent", "project", "owner", "worker", "checkout", "base_commit",
            "goal", "allowed_writes", "exclusions", "mandatory_checks", "research", "issued_at"}
    if not isinstance(t, dict) or set(t) != need:
        raise Reject(f"task fields mismatch: {sorted(set(t) ^ need) if isinstance(t, dict) else t}")
    if t["schema"] != "task/1" or not TASK_ID.fullmatch(t["id"]) or t["owner"] != "lead":
        raise Reject("task schema/id/owner invalid")
    if not HEX40.fullmatch(t["base_commit"]):
        raise Reject("task base_commit must be 40-hex")
    if not t["allowed_writes"]:
        raise Reject("task allowed_writes empty")
    for p in t["allowed_writes"] + t["exclusions"]:
        check_relpath(p)
    for c in t["mandatory_checks"]:
        if set(c) != {"id", "argv", "runs_in"} or c["runs_in"] not in ("codex-sandbox", "human") \
                or not c["argv"] or not all(isinstance(a, str) for a in c["argv"]):
            raise Reject(f"bad mandatory check: {c}")


def validate_result(r: dict) -> None:
    need = {"schema", "id", "task_sha256", "submitted_commit", "submitted_tree", "changed_paths",
            "checks", "evidence", "runs", "blockers"}
    if not isinstance(r, dict) or set(r) != need:
        raise Reject(f"result fields mismatch: {sorted(set(r) ^ need) if isinstance(r, dict) else r}")
    if r["schema"] != "result/1" or not HEX64.fullmatch(r["task_sha256"]):
        raise Reject("result schema/task_sha256 invalid")
    if r["submitted_commit"] is not None and not HEX40.fullmatch(r["submitted_commit"]):
        raise Reject("submitted_commit must be 40-hex or null")
    if not HEX40.fullmatch(r["submitted_tree"]):
        raise Reject("submitted_tree must be 40-hex")
    for c in r["checks"]:
        if set(c) != {"id", "exit_code", "skipped_reason"} or \
                (c["exit_code"] is None) == (c["skipped_reason"] is None):
            raise Reject(f"bad check entry: {c}")
    for e in r["evidence"]:
        if set(e) != {"path", "sha256"} or not HEX64.fullmatch(e["sha256"]):
            raise Reject(f"bad evidence entry: {e}")
        check_relpath(e["path"])


def final_status(text: str) -> str:
    lines = [ln for ln in text.rstrip("\n").split("\n")]
    m = STATUS.fullmatch(lines[-1]) if lines else None
    if not m:
        raise Reject("missing/invalid status line")
    return m.group(1)


# ------------------------------------------------------------------------ git
def git(repo: Path, *args, env=None, inp: bytes | None = None) -> str:
    r = subprocess.run(["/usr/bin/git", "-C", str(repo), *args], input=inp,
                       capture_output=True, env=env, check=False)
    if r.returncode != 0:
        raise Reject(f"git {' '.join(args[:2])} failed: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout.decode().strip()


def candidate_commit(checkout: Path, base: str) -> tuple[str, str]:
    """Materialize the working tree (tracked + untracked, not ignored) as a commit object
    without moving any ref (T006: candidate commit for workers that cannot commit)."""
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(td) / "index"))
        git(checkout, "read-tree", base, env=env)
        git(checkout, "add", "-A", env=env)
        tree = git(checkout, "write-tree", env=env)
    cenv = dict(os.environ, GIT_AUTHOR_NAME="harness-candidate", GIT_AUTHOR_EMAIL="harness@localhost",
                GIT_COMMITTER_NAME="harness-candidate", GIT_COMMITTER_EMAIL="harness@localhost")
    commit = git(checkout, "commit-tree", tree, "-p", base, "-m", "harness candidate", env=cenv)
    return commit, tree


def export_tree(checkout: Path, commit: str, dest: Path) -> None:
    arch = subprocess.run(["/usr/bin/git", "-C", str(checkout), "archive", commit],
                          capture_output=True, check=False)
    if arch.returncode != 0:
        raise Reject("git archive failed")
    tar = subprocess.run(["/usr/bin/tar", "-x", "-C", str(dest)], input=arch.stdout,
                         capture_output=True, check=False)
    if tar.returncode != 0:
        raise Reject("tar extract failed")


# -------------------------------------------------------------------- re-runs
def sandbox_rerun(codex: str, workdir: Path, argv: list[str], timeout: int = 900) -> tuple[int, str]:
    """Run argv under `codex sandbox` workspace-write with cwd=workdir and a minimal env."""
    node_dir = str(Path(shutil.which("node") or "/usr/bin/node").parent)
    env = {"PATH": f"{node_dir}:/usr/bin:/bin", "HOME": os.environ.get("HOME", "/nonexistent"),
           "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    # /tmp and $TMPDIR are writable roots by default in workspace-write; exclude them so
    # only the per-run workdir is writable (verified 2026-12-14, docs/SETUP.md).
    cmd = [codex, "sandbox", "-c", 'sandbox_mode="workspace-write"',
           "-c", "sandbox_workspace_write.exclude_slash_tmp=true",
           "-c", "sandbox_workspace_write.exclude_tmpdir_env_var=true", "--", *argv]
    try:
        r = subprocess.run(cmd, cwd=workdir, env=env, capture_output=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    return r.returncode, r.stderr.decode(errors="replace")[-400:]


# ---------------------------------------------------------------- operations
def now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def cmd_issue(store: Path, mailbox: Path, task_md: Path) -> int:
    task, _ = read_record_md(task_md)
    validate_task(task)
    issued = store / "issued" / f"{task['id']}.md"
    if issued.exists():
        raise Reject(f"task ID already issued: {task['id']}")
    issued.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(task_md, issued)
    (mailbox / "tasks").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(task_md, mailbox / "tasks" / f"{task['id']}.md")
    print(json.dumps({"issued": task["id"], "task_sha256": sha256_file(issued)}))
    return 0


def evaluate(store: Path, mailbox: Path, checkout: Path, task_id: str, codex: str) -> dict:
    """Return an acceptance/1 record (accepted or rejected). Raises Reject for input errors
    that are themselves rejection reasons."""
    issued = store / "issued" / f"{task_id}.md"
    if not TASK_ID.fullmatch(task_id) or not issued.is_file():
        raise Reject("result ID not an open issued task")
    if (store / "acceptance" / f"{task_id}.json").exists():
        raise Reject("task already decided")
    task, _ = read_record_md(issued)
    validate_task(task)
    task_sha = sha256_file(issued)
    delivered = mailbox / "tasks" / f"{task_id}.md"
    if not delivered.is_file() or sha256_file(delivered) != task_sha:
        raise Reject("delivered task differs from issued")
    res_path = mailbox / "results" / f"{task_id}.md"
    if not res_path.exists():
        raise Reject("no result file")
    result, rtext = read_record_md(res_path)
    validate_result(result)
    if result["id"] != task_id:
        raise Reject("result ID not an open issued task")
    if result["task_sha256"] != task_sha:
        raise Reject("task digest mismatch")
    status = final_status(rtext)
    if status != "DONE":
        raise Reject(f"worker status is not DONE: {status}")

    base = task["base_commit"]
    if result["submitted_commit"]:
        target = result["submitted_commit"]
        tree = git(checkout, "rev-parse", f"{target}^{{tree}}")
        anc = subprocess.run(["/usr/bin/git", "-C", str(checkout), "merge-base", "--is-ancestor", base, target],
                             capture_output=True, check=False)
        if anc.returncode != 0:
            raise Reject("submitted commit does not descend from base_commit")
    else:
        target, tree = candidate_commit(checkout, base)
    if tree != result["submitted_tree"]:
        raise Reject("submitted tree does not match the checkout")

    changed = [p for p in git(checkout, "diff", "--name-only", "--no-renames", base, target).split("\n") if p]
    bad = [p for p in changed if not under(p, task["allowed_writes"]) or under(p, task["exclusions"])]
    if bad:
        raise Reject(f"out-of-scope path {bad[0]}")

    reruns, failures = [], []
    (store / "reruns").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"{task_id}-", dir=store / "reruns") as td:
        work = Path(td)
        export_tree(checkout, target, work)
        evidence = []
        for e in result["evidence"]:
            f = work / e["path"]
            if f.is_symlink() or not f.is_file():
                raise Reject(f"evidence missing or not a regular file: {e['path']}")
            if sha256_file(f) != e["sha256"]:
                raise Reject(f"evidence hash mismatch: {e['path']}")
            evidence.append(e)
        for c in task["mandatory_checks"]:
            if c["runs_in"] == "human":
                failures.append(f"human check {c['id']} needs human-run evidence")
                continue
            code, tail = sandbox_rerun(codex, work, c["argv"])
            reruns.append({"id": c["id"], "exit_code": code, "context": "codex-sandbox-workspace-write"})
            if code != 0:
                last = tail.strip().splitlines()[-1] if tail.strip() else ""
                failures.append(f"mandatory check failed on re-run: {c['id']} (exit {code}) {last}".rstrip())
    research = task["research"]
    rec = {
        "schema": "acceptance/1", "task_id": task_id, "task_sha256": task_sha,
        "result_sha256": sha256_file(res_path), "target_commit": target, "target_tree": tree,
        "contract_sha256": research.get("contract_sha256") if research else None,
        "approval_sha256": research.get("approval_sha256") if research else None,
        "evidence": evidence, "reruns": reruns, "review": None,
        "verdict": "rejected" if failures else "accepted", "reasons": failures, "decided_at": now(),
    }
    return rec


def cmd_accept(store: Path, mailbox: Path, checkout: Path, task_id: str, codex: str) -> int:
    try:
        rec = evaluate(store, mailbox, checkout, task_id, codex)
    except Reject as e:
        rec = {"schema": "acceptance/1", "task_id": task_id, "verdict": "rejected",
               "reasons": [str(e)], "decided_at": now()}
    out = store / "rejections" if rec["verdict"] == "rejected" else store / "acceptance"
    out.mkdir(parents=True, exist_ok=True)
    name = f"{task_id}.json" if rec["verdict"] == "accepted" else f"{task_id}.{rec['decided_at']}.json"
    (out / name).write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"task_id": task_id, "verdict": rec["verdict"], "reasons": rec["reasons"]}))
    return 0 if rec["verdict"] == "accepted" else 1


def stale_reasons(store: Path, checkout: Path, task_id: str, mailbox: Path | None = None) -> list[str]:
    acc_p = store / "acceptance" / f"{task_id}.json"
    if not acc_p.is_file():
        return ["no acceptance record in the lead store"]
    acc = strict_json(acc_p.read_text(encoding="utf-8"))
    reasons = []
    issued = store / "issued" / f"{task_id}.md"
    if not issued.is_file() or sha256_file(issued) != acc["task_sha256"]:
        reasons.append("issued task changed")
    if mailbox is not None:
        rp = mailbox / "results" / f"{task_id}.md"
        if not rp.is_file() or sha256_file(rp) != acc["result_sha256"]:
            reasons.append("result changed")
    try:
        if git(checkout, "rev-parse", f"{acc['target_commit']}^{{tree}}") != acc["target_tree"]:
            reasons.append("target tree changed")
        with tempfile.TemporaryDirectory() as td:
            export_tree(checkout, acc["target_commit"], Path(td))
            for e in acc["evidence"]:
                f = Path(td) / e["path"]
                if not f.is_file() or sha256_file(f) != e["sha256"]:
                    reasons.append(f"evidence changed: {e['path']}")
    except Reject as e:
        reasons.append(f"target unavailable: {e}")
    return reasons


def cmd_stale(store: Path, checkout: Path, task_id: str, mailbox: Path | None,
              contract: Path | None, current_commit: str | None) -> int:
    reasons = stale_reasons(store, checkout, task_id, mailbox)
    acc_p = store / "acceptance" / f"{task_id}.json"
    if acc_p.is_file():
        acc = strict_json(acc_p.read_text(encoding="utf-8"))
        if contract is not None and acc.get("contract_sha256") and sha256_file(contract) != acc["contract_sha256"]:
            reasons.append("contract changed")
        if current_commit is not None and current_commit != acc["target_commit"]:
            reasons.append("commit differs from accepted target")
    print(json.dumps({"task_id": task_id, "stale": bool(reasons), "reasons": reasons}))
    return 1 if reasons else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("issue"); a.add_argument("--store", required=True); a.add_argument("--mailbox", required=True); a.add_argument("task")
    b = sub.add_parser("accept")
    for k in ("--store", "--mailbox", "--checkout", "--task-id"):
        b.add_argument(k, required=True)
    b.add_argument("--codex", default=shutil.which("codex") or "codex")
    c = sub.add_parser("stale")
    for k in ("--store", "--checkout", "--task-id"):
        c.add_argument(k, required=True)
    c.add_argument("--mailbox"); c.add_argument("--contract"); c.add_argument("--current-commit")
    ns = ap.parse_args(argv)
    try:
        if ns.cmd == "issue":
            return cmd_issue(Path(ns.store), Path(ns.mailbox), Path(ns.task))
        if ns.cmd == "accept":
            return cmd_accept(Path(ns.store), Path(ns.mailbox), Path(ns.checkout), ns.task_id, ns.codex)
        return cmd_stale(Path(ns.store), Path(ns.checkout), ns.task_id,
                         Path(ns.mailbox) if ns.mailbox else None,
                         Path(ns.contract) if ns.contract else None, ns.current_commit)
    except Reject as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
