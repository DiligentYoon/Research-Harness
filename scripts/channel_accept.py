#!/usr/bin/python3 -ISB
"""File-channel v1 (lead side): issue tasks, accept or reject results, check staleness.

Run only as the ordinary user:  /usr/bin/python3 -I -S -B scripts/channel_accept.py <cmd> ...
Standard library only (D-015). Never executes worker-submitted code outside `codex sandbox`.

  issue  --store DIR --mailbox DIR TASK.md
  accept --store DIR --mailbox DIR --checkout DIR --task-id ID [--codex PATH]
  stale  --store DIR --mailbox DIR --checkout DIR --task-id ID --current-commit SHA

A task may name its tier ("tier": routine | standard | critical; absent = standard). The tier fixes
the gates the task needs, recorded in its acceptance as required_gates: ["deterministic"], or for a
Critical task ["deterministic", "cross-family-review"]. Acceptance is the deterministic gate only: a
Critical task is final only when review_check.py has also passed for the same commit and tree and
written <store>/completion/<task>.json (completion/1). `stale` reports final and pending_gates.

v1 scope (D-019): engineering tasks only. `research` must be null and every mandatory check
must run in `codex-sandbox`; other task classes are refused at issue. The worker must commit;
the checkout must equal the submitted commit (mailbox excepted). Each check runs on a fresh
tree materialized from verified git blobs (no clone, no .git, no export filters).
Checks marked "parallel_safe": true run concurrently (D-035), each in its own fresh tree and
sandbox; checks sharing a "resources" label never overlap; all other checks run alone, one at a time.
Exit status: 0 accepted / issued / not stale; 1 rejected / stale; 2 usage or input error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import threading
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract_check as cc  # noqa: E402  (tree_id, commit_tree, Reject)

HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
TASK_ID = re.compile(r"T[0-9]{3,}")
CHECK_ID = re.compile(r"[a-z0-9][a-z0-9_.-]*")
CHECK_REQUIRED = {"id", "argv", "runs_in"}
CHECK_OPTIONAL = {"parallel_safe", "resources", "timeout_s"}  # D-035; absent = serial, no resources, 900 s
DEFAULT_TIMEOUT_S = 900
MAX_TIMEOUT_S = 3600
MAX_PARALLEL = 8
PROJECT = re.compile(r"[a-z0-9][a-z0-9_-]*")
STATUS = re.compile(r"STATUS: (DONE|BLOCKED — .+|NEEDS-INPUT — .+)")
FENCE = re.compile(rb"\A```json\n(.*?)\n```", re.S)
GIT = "/usr/bin/git"
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_ATTR_NOSYSTEM": "1",
           "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1", "LANG": "C", "PATH": "/usr/bin:/bin"}
GIT_SAFE = ["-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.quotePath=false"]


Reject = cc.Reject  # one exception type across the harness tools


# ----------------------------------------------------------------- strict JSON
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


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def fields(obj, need: set, what: str):
    if not isinstance(obj, dict) or set(obj) != need:
        raise Reject(f"{what}: fields mismatch")


def check_relpath(s, what="path") -> str:
    if not isinstance(s, str) or not s or s.startswith("/") or "\\" in s or "\0" in s:
        raise Reject(f"{what} must be a relative POSIX path: {s!r}")
    parts = s[:-1].split("/") if s.endswith("/") else s.split("/")
    if any(x in ("", ".", "..") for x in parts):
        raise Reject(f"{what} not normalized or escaping: {s!r}")
    return s


def under(path: str, prefixes) -> bool:
    return any(path == p.rstrip("/") or path.startswith(p.rstrip("/") + "/") for p in prefixes)


# ------------------------------------------------------------------- safe I/O
def real_dir(p: Path, what: str) -> Path:
    """p must exist as a directory with no symlink in any component."""
    p = Path(os.path.abspath(p))
    for q in list(reversed(p.parents)) + [p]:
        st = os.lstat(q)
        if stat.S_ISLNK(st.st_mode):
            raise Reject(f"{what}: symlink in path: {q}")
    if not stat.S_ISDIR(os.lstat(p).st_mode):
        raise Reject(f"{what}: not a directory: {p}")
    return p


def read_nofollow(p: Path, what: str) -> bytes:
    """The bytes of a regular file at p, read without following a symlink at p. The open never waits (a
    FIFO, socket or device opens or fails at once under O_NONBLOCK), and the file is judged by fstat on
    the descriptor that is read, so there is no window between the check and the read."""
    real_dir(p.parent, what)
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        raise Reject(f"{what}: missing") from None
    except OSError as e:
        raise Reject(f"{what}: cannot open without following links ({e.strerror})") from None
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise Reject(f"{what}: not a regular file")
    with os.fdopen(fd, "rb") as f:
        return f.read()


def write_exclusive(p: Path, data: bytes, what: str) -> None:
    """Create p atomically; never replace an existing file."""
    d = real_dir(p.parent, what)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(tmp, p)
        except FileExistsError:
            raise Reject(f"{what}: already exists: {p.name}") from None
    finally:
        os.unlink(tmp)


def ensure_dir(p: Path, what: str) -> Path:
    """Create p one component at a time, refusing any existing symlink before creating below it."""
    p = Path(os.path.abspath(p))
    for q in list(reversed(p.parents)) + [p]:
        try:
            st = os.lstat(q)
        except FileNotFoundError:
            os.mkdir(q, 0o700)
            st = os.lstat(q)
        if stat.S_ISLNK(st.st_mode):
            raise Reject(f"{what}: symlink in path: {q}")
        if not stat.S_ISDIR(st.st_mode):
            raise Reject(f"{what}: not a directory: {q}")
    return p


def mkdirs(p: Path) -> Path:
    return ensure_dir(p, "store directory")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_record(b: bytes, what: str) -> tuple[dict, str]:
    """Parse a Markdown record (first block = ```json fence) from captured bytes."""
    m = FENCE.match(b)
    if not m:
        raise Reject(f"{what}: first block must be a ```json fence")
    try:
        return strict_json(m.group(1).decode("utf-8")), b.decode("utf-8")
    except UnicodeDecodeError:
        raise Reject(f"{what}: not UTF-8") from None


# -------------------------------------------------------------------- schemas
TASK_KEYS = {"schema", "id", "parent", "project", "owner", "worker", "checkout", "base_commit",
             "goal", "allowed_writes", "exclusions", "mandatory_checks", "research", "issued_at"}
TIERS = ("routine", "standard", "critical")
RESULT_KEYS = {"schema", "id", "task_sha256", "submitted_commit", "submitted_tree", "changed_paths",
               "checks", "evidence", "runs", "blockers"}


def validate_task(t) -> None:
    if not isinstance(t, dict) or set(t) not in (TASK_KEYS, TASK_KEYS | {"tier"}):
        raise Reject("task: fields mismatch")
    if "tier" in t and t["tier"] not in TIERS:
        raise Reject(f"task: tier must be one of {TIERS}")
    if t["schema"] != "task/1" or not isinstance(t["id"], str) or not TASK_ID.fullmatch(t["id"]):
        raise Reject("task: schema/id invalid")
    if t["parent"] is not None and (not isinstance(t["parent"], str) or not TASK_ID.fullmatch(t["parent"])):
        raise Reject("task: parent invalid")
    if t["owner"] != "lead" or not isinstance(t["project"], str) or not PROJECT.fullmatch(t["project"]):
        raise Reject("task: owner/project invalid")
    if not isinstance(t["worker"], str) or not isinstance(t["goal"], str) or not isinstance(t["issued_at"], str):
        raise Reject("task: worker/goal/issued_at must be strings")
    try:
        if _dt.datetime.fromisoformat(t["issued_at"]).tzinfo is None:
            raise ValueError
    except ValueError:
        raise Reject("task: issued_at must be ISO-8601 with an offset") from None
    if not isinstance(t["checkout"], str) or not t["checkout"].startswith("/"):
        raise Reject("task: checkout must be an absolute path")
    if not isinstance(t["base_commit"], str) or not HEX40.fullmatch(t["base_commit"]):
        raise Reject("task: base_commit must be 40-hex")
    for k in ("allowed_writes", "exclusions"):
        if not isinstance(t[k], list):
            raise Reject(f"task: {k} must be a list")
        for p in t[k]:
            check_relpath(p, k)
    if not t["allowed_writes"]:
        raise Reject("task: allowed_writes empty")
    if not isinstance(t["mandatory_checks"], list) or not t["mandatory_checks"]:
        raise Reject("task: mandatory_checks must be a non-empty list")
    ids = set()
    for c in t["mandatory_checks"]:
        if not isinstance(c, dict) or not CHECK_REQUIRED <= set(c) or not set(c) <= CHECK_REQUIRED | CHECK_OPTIONAL:
            raise Reject("mandatory check: fields mismatch")
        if not isinstance(c["id"], str) or not CHECK_ID.fullmatch(c["id"]) or c["id"] in ids:
            raise Reject("task: check id invalid or duplicate")
        ids.add(c["id"])
        if not isinstance(c["argv"], list) or not c["argv"] or \
                not all(isinstance(a, str) and "\0" not in a for a in c["argv"]):
            raise Reject(f"task: check {c['id']} argv invalid")
        if c["runs_in"] not in ("codex-sandbox", "human"):
            raise Reject(f"task: check {c['id']} runs_in invalid")
        if "parallel_safe" in c and not isinstance(c["parallel_safe"], bool):
            raise Reject(f"task: check {c['id']} parallel_safe must be true or false")
        if "resources" in c:
            r = c["resources"]
            if not isinstance(r, list) or len(set(map(str, r))) != len(r) or \
                    not all(isinstance(x, str) and CHECK_ID.fullmatch(x) for x in r):
                raise Reject(f"task: check {c['id']} resources must be a list of distinct labels")
        if "timeout_s" in c and not (is_int(c["timeout_s"]) and 1 <= c["timeout_s"] <= MAX_TIMEOUT_S):
            raise Reject(f"task: check {c['id']} timeout_s must be an integer in 1..{MAX_TIMEOUT_S}")


def task_tier(t) -> str:
    return t.get("tier", "standard")


def required_gates(tier: str) -> list:
    """The gates a task of this tier needs before it is final (D-038)."""
    return ["deterministic", "cross-family-review"] if tier == "critical" else ["deterministic"]


def supported_v1(t) -> None:
    if t["research"] is not None:
        raise Reject("unsupported in channel v1: research tasks (manual acceptance, ARCHITECTURE §6)")
    if any(c["runs_in"] != "codex-sandbox" for c in t["mandatory_checks"]):
        raise Reject("unsupported in channel v1: human-run checks (manual acceptance, ARCHITECTURE §6)")


def validate_result(r) -> None:
    fields(r, RESULT_KEYS, "result")
    if r["schema"] != "result/1" or not isinstance(r["id"], str) or not TASK_ID.fullmatch(r["id"]):
        raise Reject("result: schema/id invalid")
    if not isinstance(r["task_sha256"], str) or not HEX64.fullmatch(r["task_sha256"]):
        raise Reject("result: task_sha256 invalid")
    if r["submitted_commit"] is not None and \
            (not isinstance(r["submitted_commit"], str) or not HEX40.fullmatch(r["submitted_commit"])):
        raise Reject("result: submitted_commit must be 40-hex or null")
    if not isinstance(r["submitted_tree"], str) or not HEX40.fullmatch(r["submitted_tree"]):
        raise Reject("result: submitted_tree must be 40-hex")
    for k in ("changed_paths", "checks", "evidence", "runs", "blockers"):
        if not isinstance(r[k], list):
            raise Reject(f"result: {k} must be a list")
    ids = set()
    for c in r["checks"]:
        fields(c, {"id", "exit_code", "skipped_reason"}, "result check")
        if not isinstance(c["id"], str) or c["id"] in ids:
            raise Reject("result: check id invalid or duplicate")
        ids.add(c["id"])
        ok_code = c["exit_code"] is None or is_int(c["exit_code"])
        ok_skip = c["skipped_reason"] is None or isinstance(c["skipped_reason"], str)
        if not (ok_code and ok_skip) or (c["exit_code"] is None) == (c["skipped_reason"] is None):
            raise Reject(f"result: check {c['id']} must have exactly one of exit_code/skipped_reason")
    seen = set()
    for e in r["evidence"]:
        fields(e, {"path", "sha256"}, "evidence entry")
        check_relpath(e["path"], "evidence path")
        if not isinstance(e["sha256"], str) or not HEX64.fullmatch(e["sha256"]) or e["path"] in seen:
            raise Reject("result: evidence entry invalid or duplicate")
        seen.add(e["path"])
    for k in ("changed_paths", "runs", "blockers"):
        if not all(isinstance(x, str) for x in r[k]):
            raise Reject(f"result: {k} must contain strings")


def final_status(text: str) -> str:
    lines = text.rstrip("\n").split("\n")
    m = STATUS.fullmatch(lines[-1]) if lines else None
    if not m:
        raise Reject("missing/invalid status line")
    return m.group(1)


# ------------------------------------------------------------------------ git
def git(repo: Path, *args, inp: bytes | None = None) -> bytes:
    r = subprocess.run([GIT, *GIT_SAFE, "-C", str(repo), *args], input=inp,
                       capture_output=True, env=GIT_ENV, check=False)
    if r.returncode != 0:
        raise Reject(f"git {args[0]} failed")
    return r.stdout


def tree_listing(repo: Path, rev: str) -> dict[str, tuple[str, str]]:
    """{path: (mode, blob oid)} for every entry of rev's tree; only regular files allowed."""
    out = {}
    for rec in git(repo, "ls-tree", "-r", "-z", "--full-tree", rev).split(b"\0"):
        if not rec:
            continue
        meta, raw = rec.split(b"\t", 1)
        mode, typ, oid = meta.decode("ascii").split(" ")
        try:
            path = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise Reject("non-UTF-8 path in tree") from None
        if typ != "blob" or mode not in ("100644", "100755"):
            raise Reject(f"unsupported tree entry ({mode} {typ}): {path}")
        out[path] = (mode, oid)
    return out


def read_blobs(repo: Path, oids: list[str]) -> dict[str, bytes]:
    """Read blobs via cat-file --batch (no filters) and verify each content hash."""
    uniq = sorted(set(oids))
    if not uniq:
        return {}
    raw = git(repo, "cat-file", "--batch", inp=("\n".join(uniq) + "\n").encode())
    out, i = {}, 0
    for oid in uniq:
        nl = raw.index(b"\n", i)
        head = raw[i:nl].decode("ascii").split(" ")
        if len(head) != 3 or head[0] != oid or head[1] != "blob":
            raise Reject(f"blob unavailable: {oid}")
        size = int(head[2])
        data = raw[nl + 1:nl + 1 + size]
        if hashlib.sha1(b"blob %d\0" % size + data).hexdigest() != oid:
            raise Reject(f"blob content does not match its id: {oid}")
        out[oid] = data
        i = nl + 1 + size + 1
    return out


def materialize(listing, blobs, dest: Path) -> None:
    """Write the exact tracked tree into an empty directory we created (no links possible)."""
    for path, (mode, oid) in sorted(listing.items()):
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o755 if mode == "100755" else 0o644)
        with os.fdopen(fd, "wb") as f:
            f.write(blobs[oid])


def git_blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def checkout_matches(checkout: Path, listing, mailbox_rel: str | None) -> None:
    """The worker checkout must equal the submitted commit: every tracked file identical
    (bytes and exec bit, compared without git filters) and no untracked non-ignored file
    outside the mailbox. Ignored files are not part of any submission."""
    skip = [mailbox_rel] if mailbox_rel else []
    for path, (mode, oid) in listing.items():
        if under(path, skip):
            continue
        p = checkout / path
        try:
            st = os.lstat(p)
        except FileNotFoundError:
            raise Reject(f"checkout differs from submitted commit: {path} missing") from None
        if not stat.S_ISREG(st.st_mode):
            raise Reject(f"checkout differs from submitted commit: {path} not a regular file")
        exe = "100755" if st.st_mode & 0o100 else "100644"
        if exe != mode or git_blob_id(read_nofollow(p, path)) != oid:
            raise Reject(f"checkout differs from submitted commit: {path}")
    for raw in git(checkout, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0"):
        if raw:
            path = raw.decode("utf-8", errors="replace")
            if not under(path, skip):
                raise Reject(f"untracked file outside the mailbox: {path}")


def index_matches(checkout: Path, listing, mailbox_rel: str | None) -> None:
    """The index must equal the submitted tree (no staged extras, no conflict stages)."""
    skip = [mailbox_rel] if mailbox_rel else []
    seen = {}
    for rec in git(checkout, "ls-files", "-s", "-z").split(b"\0"):
        if not rec:
            continue
        meta, raw = rec.split(b"\t", 1)
        mode, oid, stage = meta.decode("ascii").split(" ")
        path = raw.decode("utf-8", errors="replace")
        if under(path, skip):
            continue
        if stage != "0":
            raise Reject(f"index has a conflict entry: {path}")
        seen[path] = (mode, oid)
    want = {p: v for p, v in listing.items() if not under(p, skip)}
    if seen != want:
        diff = sorted(set(seen.items()) ^ set(want.items()))
        raise Reject(f"index differs from submitted commit: {diff[0][0]}")


# -------------------------------------------------------------------- re-runs
def sandbox_cmd(codex: str, argv: list[str]) -> list[str]:
    # /tmp and $TMPDIR are writable roots by default in workspace-write; exclude them so
    # only the per-check workdir is writable (verified 2026-12-14, docs/SETUP.md).
    return [codex, "sandbox", "-c", 'sandbox_mode="workspace-write"',
            "-c", "sandbox_workspace_write.exclude_slash_tmp=true",
            "-c", "sandbox_workspace_write.exclude_tmpdir_env_var=true", "--", *argv]


def sandbox_env(workdir: Path) -> dict:
    node = shutil.which("node")
    path = (str(Path(node).parent) + ":" if node else "") + "/usr/bin:/bin"
    return {"PATH": path, "HOME": str(workdir), "CODEX_HOME": str(Path.home() / ".codex"),
            "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}


def sandbox_run(codex: str, workdir: Path, argv: list[str], timeout: int = 900) -> int:
    """Exit code of argv under codex sandbox. Output is discarded (D-013: no diagnostics are
    persisted, because check output may contain secrets readable inside the sandbox)."""
    try:
        r = subprocess.run(sandbox_cmd(codex, argv), cwd=workdir, env=sandbox_env(workdir),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return 124
    except OSError:
        return 127  # launcher missing or not executable
    return r.returncode


def sandbox_preflight(codex: str, scratch: Path) -> None:
    """Positive control: the launcher must start and the workdir must be writable."""
    d = Path(tempfile.mkdtemp(prefix="preflight-", dir=scratch))
    try:
        code = sandbox_run(codex, d, ["/usr/bin/python3", "-ISB", "-c", "open('ok','w').write('1')"], 120)
        if code != 0 or not (d / "ok").is_file():
            raise Reject(f"sandbox launcher unavailable (preflight exit {code}); nothing was evaluated")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def run_one_check(codex: str, scratch: Path, task_id: str, listing, blobs, c: dict) -> int:
    """One mandatory check on its own freshly materialized tree; the tree is removed afterwards."""
    work = Path(tempfile.mkdtemp(prefix=f"{task_id}-{c['id']}-", dir=scratch))
    try:
        materialize(listing, blobs, work)
        return sandbox_run(codex, work, c["argv"], c.get("timeout_s", DEFAULT_TIMEOUT_S))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_checks(codex: str, scratch: Path, task_id: str, listing, blobs, checks: list) -> dict:
    """Exit code per check id. Parallel-safe checks run concurrently, except that checks sharing a
    resource label are serialized against each other; every other check runs alone afterwards.
    Every check runs even when another check exits non-zero (the record lists all exit codes). An
    infrastructure error (I/O, thread start) cancels the checks not yet started, waits for the
    running ones to end, and rejects.
    The trees live in a private parent that cannot be listed while checks run (mode 0300), so a
    check cannot find a concurrent check's randomly named tree. The sandbox itself does not
    isolate reads; parallel_safe asserts that a check reads only its own tree."""
    parent = Path(tempfile.mkdtemp(prefix=f"{task_id}-", dir=scratch))
    os.chmod(parent, 0o300)
    try:
        return _run_checks(codex, parent, task_id, listing, blobs, checks)
    except RuntimeError as e:
        raise Reject(f"re-run scheduling failed: {e}") from None
    finally:
        os.chmod(parent, 0o700)
        shutil.rmtree(parent, ignore_errors=True)


def _run_checks(codex: str, scratch: Path, task_id: str, listing, blobs, checks: list) -> dict:
    parallel = [c for c in checks if c.get("parallel_safe") is True]
    serial = [c for c in checks if c.get("parallel_safe") is not True]
    codes = {}
    if parallel:
        locks = {r: threading.Lock() for c in parallel for r in c.get("resources", [])}

        failed = threading.Event()  # set by the first infrastructure error: later checks do not start

        def guarded(c):
            if failed.is_set():
                return None
            held = [locks[r] for r in sorted(c.get("resources", []))]  # fixed order: no deadlock
            for lk in held:
                lk.acquire()
            try:
                if failed.is_set():
                    return None
                return run_one_check(codex, scratch, task_id, listing, blobs, c)
            except BaseException:
                failed.set()
                raise
            finally:
                for lk in reversed(held):
                    lk.release()

        workers = max(1, min(len(parallel), os.cpu_count() or 1, MAX_PARALLEL))
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = [(c["id"], pool.submit(guarded, c)) for c in parallel]
            for cid, f in futures:
                codes[cid] = f.result()  # re-raises an I/O error from the worker thread
        except BaseException:
            failed.set()  # wrappers still waiting for a resource lock do not start their check
            pool.shutdown(wait=True, cancel_futures=True)  # queued checks never start; running ones finish
            raise
        pool.shutdown(wait=True)
    for c in serial:
        codes[c["id"]] = run_one_check(codex, scratch, task_id, listing, blobs, c)
    return codes


# ----------------------------------------------------------------- operations
def now() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


class StorePaths:
    """The store layout without creating anything (for read-only checks)."""

    def __init__(self, root: Path):
        self.root = root
        for name in ("issued", "acceptance", "rejections", "superseded", "reruns", "completion"):
            setattr(self, name, root / name)


class Store:
    def __init__(self, root: Path):
        self.root = mkdirs(root)
        self.issued = mkdirs(self.root / "issued")
        self.acceptance = mkdirs(self.root / "acceptance")
        self.rejections = mkdirs(self.root / "rejections")
        self.superseded = mkdirs(self.root / "superseded")
        self.reruns = mkdirs(self.root / "reruns")

    def lock(self):
        fd = os.open(self.root / ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        return fd


def mailbox_dirs(mailbox: Path) -> tuple[Path, Path]:
    mb = ensure_dir(mailbox, "mailbox")
    return ensure_dir(mb / "tasks", "mailbox/tasks"), ensure_dir(mb / "results", "mailbox/results")


def cmd_issue(store_p: Path, mailbox: Path, task_md: Path) -> int:
    raw = read_nofollow(Path(os.path.abspath(task_md)), "task file")
    task, _ = read_record(raw, "task")
    validate_task(task)
    supported_v1(task)
    st = Store(store_p)
    fd = st.lock()
    try:
        tid = task["id"]
        issued_p = st.issued / f"{tid}.md"
        retry = issued_p.exists()
        if retry and read_nofollow(issued_p, "issued task") != raw:
            raise Reject(f"task ID already issued with different content: {tid}")
        if task["parent"] is not None:
            if not (st.issued / f"{task['parent']}.md").exists():
                raise Reject("parent task was never issued")
            if (st.acceptance / f"{task['parent']}.json").exists():
                raise Reject("parent task already accepted; a follow-up needs parent=null")
        tasks_dir, _ = mailbox_dirs(mailbox)
        if not retry:
            write_exclusive(issued_p, raw, "issued task")
        delivered = tasks_dir / f"{tid}.md"
        if os.path.lexists(delivered):
            if read_nofollow(delivered, "delivered task") != raw:
                raise Reject("a different task file is already delivered under this ID")
        else:
            write_exclusive(delivered, raw, "delivered task")
        # Supersede only after successful delivery (an interrupted issue can be retried).
        if task["parent"] is not None:
            p = st.superseded / task["parent"]
            if not p.exists():
                write_exclusive(p, (tid + "\n").encode(), "supersession marker")
    finally:
        os.close(fd)
    print(json.dumps({"issued": tid, "task_sha256": sha256(raw)}))
    return 0


def evaluate(st: Store, mailbox: Path, checkout: Path, task_id: str, codex: str) -> dict:
    issued_p = st.issued / f"{task_id}.md"
    if not issued_p.exists():
        raise Reject("result ID not an open issued task")
    if (st.superseded / task_id).exists():
        raise Reject("task superseded by a re-issued task")
    if (st.acceptance / f"{task_id}.json").exists():
        raise Reject("task already accepted")
    issued_raw = read_nofollow(issued_p, "issued task")
    task, _ = read_record(issued_raw, "issued task")
    validate_task(task)
    supported_v1(task)
    task_sha = sha256(issued_raw)

    checkout = real_dir(checkout, "checkout")
    if os.path.realpath(task["checkout"]) != str(checkout):
        raise Reject("checkout is not the task's issued checkout")
    tasks_dir, results_dir = mailbox_dirs(mailbox)
    mb_abs = str(Path(os.path.abspath(mailbox)))
    mailbox_rel = os.path.relpath(mb_abs, checkout) if mb_abs.startswith(str(checkout) + "/") else None

    if read_nofollow(tasks_dir / f"{task_id}.md", "delivered task") != issued_raw:
        raise Reject("delivered task differs from issued")
    res_raw = read_nofollow(results_dir / f"{task_id}.md", "result")
    result, rtext = read_record(res_raw, "result")
    validate_result(result)
    if result["id"] != task_id:
        raise Reject("result ID not an open issued task")
    if result["task_sha256"] != task_sha:
        raise Reject("task digest mismatch")
    status = final_status(rtext)
    if status != "DONE":
        raise Reject(f"worker status is not DONE: {status.split(' ')[0]}")
    if result["blockers"]:
        raise Reject("result lists blockers")
    if result["runs"]:
        raise Reject("result links RUNs; research runs are unsupported in channel v1")
    mandatory = {c["id"] for c in task["mandatory_checks"]}
    reported = {c["id"]: c for c in result["checks"]}
    if set(reported) != mandatory:
        raise Reject("reported checks do not match the mandatory checks")
    if any(c["exit_code"] != 0 for c in reported.values()):
        raise Reject("worker reports a failing or skipped mandatory check")
    if result["submitted_commit"] is None:
        raise Reject("submitted_commit required in channel v1 (D-019)")

    base, target = task["base_commit"], result["submitted_commit"]
    git(checkout, "rev-parse", "--verify", "--quiet", f"{target}^{{commit}}")
    anc = subprocess.run([GIT, *GIT_SAFE, "-C", str(checkout), "merge-base", "--is-ancestor", base, target],
                         capture_output=True, env=GIT_ENV, check=False)
    if anc.returncode != 0:
        raise Reject("submitted commit does not descend from base_commit")
    tree = git(checkout, "rev-parse", f"{target}^{{tree}}").decode().strip()
    if tree != result["submitted_tree"]:
        raise Reject("submitted tree does not match the submitted commit")

    t_list = tree_listing(checkout, target)
    b_list = tree_listing(checkout, base)
    if cc.tree_id({p: (m, bytes.fromhex(o)) for p, (m, o) in t_list.items()}) != tree:
        raise Reject("submitted tree listing does not hash to the submitted tree")
    if cc.commit_tree(checkout, target) != tree:
        raise Reject("commit object does not name the submitted tree")
    base_tree = cc.commit_tree(checkout, base)  # verifies the base commit object's own hash
    if cc.tree_id({p: (m, bytes.fromhex(o)) for p, (m, o) in b_list.items()}) != base_tree:
        raise Reject("base tree listing does not hash to the base commit's tree")
    changed = sorted(p for p in set(t_list) | set(b_list) if t_list.get(p) != b_list.get(p))
    for p in changed:
        if not under(p, task["allowed_writes"]) or under(p, task["exclusions"]):
            raise Reject(f"out-of-scope path {p}")
    checkout_matches(checkout, t_list, mailbox_rel)
    head = git(checkout, "rev-parse", "--verify", "HEAD").decode().strip()
    if head != target:
        raise Reject("checkout HEAD is not the submitted commit")
    index_matches(checkout, t_list, mailbox_rel)

    blobs = read_blobs(checkout, [oid for _, oid in t_list.values()])
    evidence = []
    for e in result["evidence"]:
        if e["path"] not in t_list:
            raise Reject(f"evidence not in the submitted commit: {e['path']}")
        if sha256(blobs[t_list[e["path"]][1]]) != e["sha256"]:
            raise Reject(f"evidence hash mismatch: {e['path']}")
        evidence.append(e)

    sandbox_preflight(codex, st.reruns)
    codes = run_checks(codex, st.reruns, task_id, t_list, blobs, task["mandatory_checks"])
    reruns, failures = [], []
    for c in task["mandatory_checks"]:  # task order, whatever order they finished in
        code = codes[c["id"]]
        reruns.append({"id": c["id"], "exit_code": code, "context": "codex-sandbox-workspace-write"})
        if code != 0:
            failures.append(f"mandatory check failed on re-run: {c['id']} (exit {code})")
    if failures:
        raise Reject("; ".join(failures))

    # Inputs must not have changed while we evaluated.
    if read_nofollow(issued_p, "issued task") != issued_raw or \
            read_nofollow(tasks_dir / f"{task_id}.md", "delivered task") != issued_raw or \
            read_nofollow(results_dir / f"{task_id}.md", "result") != res_raw:
        raise Reject("inputs changed during evaluation")
    return {"schema": "acceptance/1", "task_id": task_id, "task_sha256": task_sha,
            "result_sha256": sha256(res_raw), "target_commit": target, "target_tree": tree,
            "contract_sha256": None, "approval_sha256": None, "evidence": evidence, "reruns": reruns,
            "review": None, "tier": task_tier(task), "required_gates": required_gates(task_tier(task)),
            "verdict": "accepted", "reasons": [], "decided_at": now()}


def record_rejection(st: Store, task_id: str, reason: str) -> None:
    rec = {"schema": "rejection/1", "task_id": task_id, "reasons": [reason], "decided_at": now()}
    name = f"{task_id}.{_dt.datetime.now().strftime('%Y%m%dT%H%M%S')}.{os.urandom(4).hex()}.json"
    write_exclusive(st.rejections / name, (json.dumps(rec, indent=2) + "\n").encode(), "rejection")


def cmd_accept(store_p: Path, mailbox: Path, checkout: Path, task_id: str, codex: str) -> int:
    if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
        print(json.dumps({"error": "invalid task ID"}), file=sys.stderr)
        return 2
    st = Store(store_p)
    fd = st.lock()
    try:
        try:
            rec = evaluate(st, mailbox, checkout, task_id, codex)
            write_exclusive(st.acceptance / f"{task_id}.json", (json.dumps(rec, indent=2) + "\n").encode(),
                            "acceptance")
        except (Reject, OSError) as e:
            reason = str(e) if isinstance(e, Reject) else f"I/O error: {e.strerror}"
            record_rejection(st, task_id, reason)
            print(json.dumps({"task_id": task_id, "verdict": "rejected", "reasons": [reason]}))
            return 1
    finally:
        os.close(fd)
    pending = [g for g in rec["required_gates"] if g != "deterministic"]
    print(json.dumps({"task_id": task_id, "verdict": "accepted", "target_commit": rec["target_commit"],
                      "required_gates": rec["required_gates"], "final": not pending, "pending_gates": pending}))
    return 0


ACC_KEYS_V1 = {"schema", "task_id", "task_sha256", "result_sha256", "target_commit", "target_tree",
               "contract_sha256", "approval_sha256", "evidence", "reruns", "review", "verdict", "reasons", "decided_at"}
ACC_KEYS = ACC_KEYS_V1 | {"tier", "required_gates"}  # records written before D-038 lack the two: deterministic only
COMPLETION_KEYS = {"schema", "task_id", "tier", "required_gates", "target_commit", "target_tree", "task_sha256",
                   "result_sha256", "acceptance_sha256", "review_gate", "decided_at"}


def acceptance_fields(acc) -> None:
    if not isinstance(acc, dict) or set(acc) not in (ACC_KEYS, ACC_KEYS_V1):
        raise Reject("acceptance: fields mismatch")
    if "tier" in acc and (acc["tier"] not in TIERS or acc["required_gates"] != required_gates(acc["tier"])):
        raise Reject("acceptance: tier or required_gates invalid")


def acc_gates(acc) -> list:
    return acc.get("required_gates", ["deterministic"])


def stale_reasons(store_p: Path, mailbox: Path, checkout: Path, task_id: str, current_commit: str) -> list[str]:
    """Fail closed: any missing, malformed or changed binding makes the acceptance stale."""
    if not TASK_ID.fullmatch(str(task_id)) or not HEX40.fullmatch(str(current_commit)):
        return ["invalid task ID or current commit"]
    try:
        st = StorePaths(Path(store_p))  # read-only: never creates store directories
        acc = strict_json(read_nofollow(st.acceptance / f"{task_id}.json", "acceptance").decode("utf-8"))
        acceptance_fields(acc)
        if acc["schema"] != "acceptance/1" or acc["verdict"] != "accepted" or acc["task_id"] != task_id:
            return ["acceptance record is not a positive acceptance/1 for this task"]
        reasons = []
        if (st.superseded / task_id).exists():
            reasons.append("task superseded")
        issued_raw = read_nofollow(st.issued / f"{task_id}.md", "issued task")
        if sha256(issued_raw) != acc["task_sha256"]:
            reasons.append("issued task changed")
        else:
            task, _ = read_record(issued_raw, "issued task")
            validate_task(task)
            if acc_gates(acc) != required_gates(task_tier(task)):
                reasons.append("the acceptance does not carry the gates the issued task's tier requires")
        if sha256(read_nofollow(Path(mailbox) / "results" / f"{task_id}.md", "result")) != acc["result_sha256"]:
            reasons.append("result changed")
        if current_commit != acc["target_commit"]:
            reasons.append("current commit differs from the accepted target")
        checkout = real_dir(checkout, "checkout")
        if git(checkout, "rev-parse", f"{acc['target_commit']}^{{tree}}").decode().strip() != acc["target_tree"]:
            reasons.append("target tree changed")
        listing = tree_listing(checkout, acc["target_commit"])
        blobs = read_blobs(checkout, [listing[e["path"]][1] for e in acc["evidence"] if e["path"] in listing])
        for e in acc["evidence"]:
            if e["path"] not in listing or sha256(blobs[listing[e["path"]][1]]) != e["sha256"]:
                reasons.append(f"evidence changed: {e['path']}")
        return reasons
    except (Reject, OSError, UnicodeDecodeError, KeyError, TypeError) as e:
        return [f"cannot verify acceptance: {e}"]


GATE_REF_KEYS = {"record", "record_sha256", "rounds", "relation", "author_family", "reviewer_family", "reviews"}
GATE_RECORD = re.compile(r"reviews/[A-Za-z0-9][A-Za-z0-9._-]*\.json")


def completion_problems(st, task_id: str, acc: dict, acc_raw: bytes, gates: list) -> list:
    """completion/<task>.json, the only record that makes a Critical task final, must bind this task (id
    and the digest of the issued task as it is now), this acceptance, its commit and tree, and a stored
    review-gate record that passed for this same task, task digest, acceptance, commit and tree with a
    different-family reviewer. A decision for another task is never used, whatever commit it names."""
    c = strict_json(read_nofollow(st.completion / f"{task_id}.json", "completion").decode("utf-8"))
    fields(c, COMPLETION_KEYS, "completion")
    try:
        issued_sha = sha256(read_nofollow(st.issued / f"{task_id}.md", "issued task"))
    except Reject:
        return ["the issued task is missing: a Critical task is final only with its issued task"]
    if issued_sha != acc["task_sha256"]:
        return ["the issued task changed since its acceptance"]
    if c["schema"] != "completion/1" or c["task_id"] != task_id or c["acceptance_sha256"] != sha256(acc_raw) \
            or (c["task_sha256"], c["result_sha256"]) != (acc["task_sha256"], acc["result_sha256"]) \
            or (c["target_commit"], c["target_tree"]) != (acc["target_commit"], acc["target_tree"]) \
            or c["required_gates"] != gates:
        return ["the completion record does not bind this task, acceptance, commit and tree"]
    g = c["review_gate"]
    if not isinstance(g, dict) or set(g) != GATE_REF_KEYS or not isinstance(g["record"], str) \
            or not GATE_RECORD.fullmatch(g["record"]):
        return ["the completion record does not name a stored review-gate decision"]
    try:
        raw = read_nofollow(st.root / g["record"], "review gate record")
    except Reject:
        return [f"the review-gate decision {g['record']} is missing"]
    if sha256(raw) != g["record_sha256"]:
        return [f"the review-gate decision {g['record']} changed"]
    d = strict_json(raw.decode("utf-8"))
    digests = [{k: r.get(k) for k in ("review_sha256", "disposition_sha256", "run_sha256", "request_sha256")}
               for r in d.get("reviews", [])] if isinstance(d, dict) and isinstance(d.get("reviews"), list) else None
    if not isinstance(d, dict) or d.get("schema") != "review-gate/1" or d.get("gate") != "pass" \
            or (d.get("target_commit"), d.get("target_tree")) != (acc["target_commit"], acc["target_tree"]) \
            or d.get("required_gates") != gates or d.get("relation") != "different-family" \
            or {k: d.get(k) for k in ("rounds", "relation", "author_family", "reviewer_family")} != \
            {k: g[k] for k in ("rounds", "relation", "author_family", "reviewer_family")} or digests != g["reviews"]:
        return [f"the review-gate decision {g['record']} is not a passing cross-family review of this commit and tree"]
    if (d.get("subject"), d.get("task_id"), d.get("task_sha256"), d.get("acceptance_sha256")) != \
            (task_id, task_id, acc["task_sha256"], sha256(acc_raw)):
        return [f"the review-gate decision {g['record']} was not made for this task and acceptance"]
    return []


def final_state(store_p: Path, task_id: str, stale: list) -> dict:
    """Whether every gate the accepted task requires has passed for its commit and tree (D-038).
    Beyond the acceptance (checked by stale), a Critical task needs completion/<task>.json, written by
    review_check.py when the review gate passed with this very acceptance, and the stored gate decision
    it names."""
    try:
        st = StorePaths(Path(store_p))
        raw = read_nofollow(st.acceptance / f"{task_id}.json", "acceptance")
        acc = strict_json(raw.decode("utf-8"))
        acceptance_fields(acc)
        gates = acc_gates(acc)
        pending, problems = [], []
        issued = st.issued / f"{task_id}.md"
        if os.path.lexists(issued):  # the issued task's tier, not the acceptance alone, fixes the gates
            task, _ = read_record(read_nofollow(issued, "issued task"), "issued task")
            validate_task(task)
            if gates != required_gates(task_tier(task)):
                problems.append("the acceptance does not carry the gates the issued task's tier requires")
        if "cross-family-review" in gates:
            p = st.completion / f"{task_id}.json"
            if not os.path.lexists(p):
                pending.append("cross-family-review")
            else:
                problems += completion_problems(st, task_id, acc, raw, gates)
        return {"required_gates": gates, "pending_gates": pending,
                "final": not stale and not pending and not problems, "problems": problems}
    except (Reject, OSError, UnicodeDecodeError, KeyError, TypeError, AttributeError) as e:
        return {"required_gates": None, "pending_gates": None, "final": False, "problems": [f"{e}"]}


def cmd_stale(store_p, mailbox, checkout, task_id, current_commit) -> int:
    reasons = stale_reasons(store_p, mailbox, checkout, task_id, current_commit)
    print(json.dumps({"task_id": task_id, "stale": bool(reasons), "reasons": reasons,
                      **final_state(store_p, task_id, reasons)}))
    return 1 if reasons else 0


def main(argv=None) -> int:
    if os.geteuid() == 0:
        print("refusing to run as root (D-016)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("issue")
    a.add_argument("--store", required=True)
    a.add_argument("--mailbox", required=True)
    a.add_argument("task")
    b = sub.add_parser("accept")
    c = sub.add_parser("stale")
    for p in (b, c):
        for k in ("--store", "--mailbox", "--checkout", "--task-id"):
            p.add_argument(k, required=True)
    b.add_argument("--codex", default=shutil.which("codex") or "codex")
    c.add_argument("--current-commit", required=True)
    ns = ap.parse_args(argv)
    try:
        if ns.cmd == "issue":
            return cmd_issue(Path(ns.store), Path(ns.mailbox), Path(ns.task))
        if ns.cmd == "accept":
            return cmd_accept(Path(ns.store), Path(ns.mailbox), Path(ns.checkout), ns.task_id, ns.codex)
        return cmd_stale(Path(ns.store), Path(ns.mailbox), Path(ns.checkout), ns.task_id, ns.current_commit)
    except (Reject, OSError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
