#!/usr/bin/python3 -ISB
"""contract-check: verify a run packet against a human approval before launch (D-006, D-016).

Run ONLY as the ordinary user:  /usr/bin/python3 -I -S -B contract_check.py <command> ...
Never run as root. Standard library only; no config files; all inputs are arguments.

  export  --repo GITREPO --commit SHA --dest NEWDIR
          Materialize the commit from verified git blobs (regular files only, no links,
          no export attributes) into a new directory, for the human to seal. A submodule
          (gitlink) is a user-managed dependency: it is not exported; its checkout must be at
          the gitlink and clean (D-027).
  check   --phase {reserve,launch,consume,release} --approval A.json --run RUN.json --budget budget.jsonl
          --snapshot DIR --repo GITREPO --expect-run-sha256 HEX --expect-task T### --expect-commit SHA
          (the packet bytes read must have the reviewed digest and name that task and commit)
          reserve: RUN ID new, fits the budget -> prints exactly one budget/1 line
                   (appended by the human under flock; docs/PROTECTED_OPS.md).
          launch:  RUN reserved exactly once for this exact packet (run_sha256).
          reserve and launch also require every gitlink dependency to be at its gitlink and clean.
          consume / release (+ --gpu-hours for consume): prints the finalizing line.
  verify-ledger --budget budget.jsonl
          replay an existing ledger with this version (run before upgrading the tool).
Exit: 0 pass; 1 rejected (reason on stderr); 2 usage error.

Trusted mode (the CLI; trusted uid 0): approval and ledger live in
/var/lib/research-approvals/<project>/, the sealed snapshot in
/var/lib/research-runs/<project>/<RUN>/src; every file and ancestor must be owned by root and
not writable by group/other. Tests call check() with trusted_uid = their own uid.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import decimal
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
RUN_ID = re.compile(r"R[0-9]{3,}")
TASK_ID = re.compile(r"T[0-9]{3,}")
PROJECT = re.compile(r"[a-z0-9][a-z0-9_-]*")
ENV_KEY = re.compile(r"[A-Z_][A-Z0-9_]*")
SLOT = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
BUILTIN = ("{snapshot}", "{run_dir}")
ENV_DENY_PREFIX = ("LD_", "DYLD_", "PYTHON", "PERL5", "RUBY", "NODE_", "BASH_", "GIT_", "RESEARCH_")
ENV_DENY = {"ENV", "PATH", "HOME", "SHELL", "IFS", "CDPATH"}
ENV_ALLOW = {"PYTHONHASHSEED"}
APPROVAL_ROOT = Path("/var/lib/research-approvals")
RUNS_ROOT = Path("/var/lib/research-runs")
LEDGER_NAME = "budget.jsonl"
GIT = "/usr/bin/git"
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_ATTR_NOSYSTEM": "1",
           "GIT_TERMINAL_PROMPT": "0", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_NO_LAZY_FETCH": "1", "LANG": "C", "PATH": "/usr/bin:/bin"}
GIT_SAFE = ["-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.untrackedCache=false"]
GITLINK = "160000"  # a submodule pin: a user-managed dependency, recorded and checked, never sealed (D-027)
MILLI = 1000  # budget arithmetic in integer milli-GPU-hours
MAX_HOURS = 1_000_000  # bound before scaling (no float overflow)


class Reject(Exception):
    pass


# ------------------------------------------------------------ strict parsing
def _pairs(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise Reject(f"duplicate JSON key: {k}")
        d[k] = v
    return d


def _const(name):
    raise Reject(f"non-finite number not allowed: {name}")


def loads(text: str):
    try:
        # Non-integer numbers are parsed as exact decimals from their original tokens (no binary
        # rounding before the milli-hour grid check).
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const, parse_float=decimal.Decimal)
    except json.JSONDecodeError as e:
        raise Reject(f"invalid JSON: {e}") from None
    except (ArithmeticError, ValueError) as e:  # e.g. out-of-range exponent, over-long integer literal
        raise Reject(f"invalid JSON number: {type(e).__name__}") from None


def keys(obj, need: set, what: str):
    if not isinstance(obj, dict) or set(obj) != need:
        raise Reject(f"{what}: fields mismatch (expected {sorted(need)})")


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


GRID = decimal.Decimal("0.001")


def units(x, what, allow_zero=False) -> int:
    """The single conversion from a gpu_hours number to integer milli-hours, done in exact decimal
    arithmetic. Type and bounds are checked before any scaling; the value must lie exactly on the
    milli-hour grid; it is at least one unit unless allow_zero (actual usage may be zero). Used for
    caps, reservations, finalization and ledger replay. JSON numbers arrive as int or Decimal;
    float is accepted only from in-process callers and converted from its shortest repr."""
    if isinstance(x, bool) or not isinstance(x, (int, float, decimal.Decimal)):
        raise Reject(f"{what}: gpu_hours must be a number")
    if isinstance(x, int):
        if not 0 <= x <= MAX_HOURS:
            raise Reject(f"{what}: gpu_hours must be in [0, {MAX_HOURS}]")
        d = decimal.Decimal(x)
    else:
        if isinstance(x, float):
            if not math.isfinite(x):
                raise Reject(f"{what}: gpu_hours must be finite")
            x = decimal.Decimal(repr(x))
        if not x.is_finite() or not 0 <= x <= MAX_HOURS:
            raise Reject(f"{what}: gpu_hours must be in [0, {MAX_HOURS}]")
        d = x
    q = d.quantize(GRID)  # bounded above, so no context overflow
    if q != d:
        raise Reject(f"{what}: gpu_hours must have at most 3 decimals")
    m = int(q * 1000)
    if m < (0 if allow_zero else 1):
        raise Reject(f"{what}: gpu_hours must be at least 0.001")
    return m


def hours_out(m: int):
    """JSON value for m milli-hours (exact: m/1000 has a short float repr for m <= 1e9)."""
    return m // 1000 if m % 1000 == 0 else m / 1000


def canonical_abs(p: Path, what: str) -> Path:
    """Protected paths must be spelled absolute and normalized, so that the path inspected is the
    path opened (no '..' through a symbolic component)."""
    s = str(p)
    if not os.path.isabs(s) or os.path.normpath(s) != s or s.startswith("//"):
        raise Reject(f"{what}: path must be absolute and normalized: {s!r}")
    return Path(s)


def relpath(s, what="path") -> str:
    if not isinstance(s, str) or not s or s.startswith("/") or "\\" in s or "\0" in s:
        raise Reject(f"{what} must be a relative POSIX path: {s!r}")
    parts = s[:-1].split("/") if s.endswith("/") else s.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise Reject(f"{what} not normalized or escaping: {s!r}")
    return s


def parse_time(s, what):
    try:
        t = _dt.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        raise Reject(f"{what}: not an ISO-8601 time") from None
    if t.tzinfo is None:
        raise Reject(f"{what}: time must carry an offset")
    return t


def under(path, prefixes):
    return any(path == p.rstrip("/") or path.startswith(p.rstrip("/") + "/") for p in prefixes)


def check_env(env, what):
    if not isinstance(env, dict):
        raise Reject(f"{what}: env must be an object")
    for k, v in env.items():
        if not ENV_KEY.fullmatch(k) or not isinstance(v, str) or "\0" in v:
            raise Reject(f"{what}: env entry invalid: {k}")
        if k not in ENV_ALLOW and (k in ENV_DENY or k.startswith(ENV_DENY_PREFIX)):
            raise Reject(f"{what}: env variable not allowed: {k}")


# ------------------------------------------------------------- trusted files
def trusted_chain(p: Path, trusted_uid: int, stop: Path | None, what: str) -> None:
    """No symlink anywhere on p's path; p and its ancestors up to `stop` (inclusive) are
    owned by trusted_uid and not writable by group/other."""
    p = Path(os.path.abspath(p))
    for q in list(reversed(p.parents)) + [p]:
        if stat.S_ISLNK(os.lstat(q).st_mode):
            raise Reject(f"{what}: symlink in path: {q}")
    chain = [p] + list(p.parents)
    if stop is not None:
        stop = Path(os.path.abspath(stop))
        if stop not in chain:
            raise Reject(f"{what}: not under {stop}")
        chain = chain[:chain.index(stop) + 1]
    else:
        chain = chain[:3]
    for q in chain:
        st = os.lstat(q)
        if st.st_uid != trusted_uid or st.st_mode & 0o022:
            raise Reject(f"{what}: not trusted (owner/mode): {q}")


def read_trusted(p: Path, trusted_uid: int, stop: Path | None, what: str) -> bytes:
    trusted_chain(p, trusted_uid, stop, what)
    data = read_plain(p, what)
    return data


def read_plain(p: Path, what: str) -> bytes:
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as e:
        raise Reject(f"{what}: cannot open without following links: {e.strerror}") from None
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise Reject(f"{what}: not a regular file")
        return f.read()


# ---------------------------------------------------------- git object layer
def git(repo: Path, *args, inp: bytes | None = None) -> bytes:
    r = subprocess.run([GIT, *GIT_SAFE, "-C", str(repo), *args], input=inp, capture_output=True,
                       env=GIT_ENV, check=False)
    if r.returncode != 0:
        raise Reject(f"git {args[0]} failed: {r.stderr.decode(errors='replace').strip()[:200]}")
    return r.stdout


def _blob_id(data: bytes) -> bytes:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).digest()


def read_objects(repo: Path, oids: list[str], typ: str) -> dict[str, bytes]:
    """Read objects with cat-file --batch (no filters, no replacements) and verify each hash."""
    uniq = sorted(set(oids))
    if not uniq:
        return {}
    raw = git(repo, "cat-file", "--batch", inp=("\n".join(uniq) + "\n").encode())
    out, i = {}, 0
    for oid in uniq:
        nl = raw.index(b"\n", i)
        head = raw[i:nl].decode("ascii").split(" ")
        if len(head) != 3 or head[0] != oid or head[1] != typ:
            raise Reject(f"{typ} unavailable: {oid}")
        size = int(head[2])
        data = raw[nl + 1:nl + 1 + size]
        if hashlib.sha1(f"{typ} {size}\0".encode() + data).hexdigest() != oid:
            raise Reject(f"{typ} content does not match its id: {oid}")
        out[oid] = data
        i = nl + 1 + size + 1
    return out


def commit_tree(repo: Path, commit: str) -> str:
    """Tree named by a verified commit object."""
    if not HEX40.fullmatch(str(commit)):
        raise Reject("commit must be 40-hex")
    data = read_objects(repo, [commit], "commit")[commit]
    first = data.split(b"\n", 1)[0].decode("ascii", errors="replace")
    if not first.startswith("tree ") or not HEX40.fullmatch(first[5:]):
        raise Reject("malformed commit object")
    return first[5:]


def tree_id(files: dict[str, tuple[str, bytes]]) -> str:
    """Git tree hash from {relpath: (mode, raw 20-byte object id)}; modes 100644/100755 and 160000 (gitlink)."""
    root: dict = {}
    for path, (mode, oid) in files.items():
        node = root
        parts = path.split("/")
        for d in parts[:-1]:
            node = node.setdefault(d, {})
            if not isinstance(node, dict):
                raise Reject(f"path conflicts with a file: {path}")
        if parts[-1] in node:
            raise Reject(f"duplicate path: {path}")
        node[parts[-1]] = (mode, oid)

    def write(node: dict) -> bytes:
        entries = []
        for name, v in node.items():
            try:
                nb = name.encode("utf-8")
            except UnicodeEncodeError:
                raise Reject("non-UTF-8 file name") from None
            if isinstance(v, dict):
                entries.append((nb + b"/", b"40000 " + nb + b"\0" + write(v)))
            else:
                entries.append((nb, v[0].encode() + b" " + nb + b"\0" + v[1]))
        body = b"".join(e for _, e in sorted(entries))
        return hashlib.sha1(b"tree %d\0" % len(body) + body).digest()

    return write(root).hex()


def tree_files(repo: Path, tree: str, gitlinks: bool = False) -> dict[str, tuple[str, bytes]]:
    """List a tree with plumbing and re-derive its hash, so a tampered object database or
    listing cannot lie about it. With gitlinks=True, submodule pins (160000 commit) are listed
    as entries of their own; their content is not part of the tree (D-027)."""
    out = {}
    for rec in git(repo, "ls-tree", "-r", "-z", "--full-tree", tree).split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, typ, oid = meta.decode().split(" ")
        try:
            p = path.decode("utf-8")
        except UnicodeDecodeError:
            raise Reject("non-UTF-8 path in tree") from None
        if not ((typ == "blob" and mode in ("100644", "100755")) or (gitlinks and typ == "commit" and mode == GITLINK)):
            raise Reject(f"tree has unsupported entry ({mode} {typ}): {p}")
        out[p] = (mode, bytes.fromhex(oid))
    if tree_id(out) != tree:
        raise Reject("tree listing does not hash to the tree id")
    return out


def check_dependency(repo: Path, path: str, gitlink: str) -> dict:
    """A user-managed dependency at a gitlink (D-027). It is trusted, not sealed: its checkout
    under the research repo must be its own repository, at exactly the gitlink commit, with no
    staged, modified, deleted, or untracked (non-ignored) files. Plumbing only; bytes are
    compared in Python, so no git filter, textconv, or status machinery runs."""
    repo = Path(os.path.abspath(repo))
    sub = repo / path
    for q in list(reversed(sub.parents)) + [sub]:  # the whole path, from /, has no symlink
        if stat.S_ISLNK(os.lstat(q).st_mode):
            raise Reject(f"dependency {path}: symlink in path: {q}")
    if not stat.S_ISDIR(os.lstat(sub).st_mode):
        raise Reject(f"dependency {path}: checkout is not a directory")
    try:
        if stat.S_ISLNK(os.lstat(sub / ".git").st_mode):
            raise Reject(f"dependency {path}: .git is a symlink")
    except FileNotFoundError:
        raise Reject(f"dependency {path}: not checked out (no .git)") from None
    top = git(sub, "rev-parse", "--show-toplevel").decode().strip()
    if os.path.realpath(top) != os.path.realpath(sub):
        raise Reject(f"dependency {path}: not its own repository")
    head = git(sub, "rev-parse", "--verify", "--end-of-options", "HEAD^{commit}").decode().strip()
    if head != gitlink:
        raise Reject(f"dependency {path}: HEAD {head} differs from the recorded gitlink {gitlink}")
    tracked = {}
    for rec in git(sub, "ls-tree", "-r", "-z", "--full-tree", gitlink).split(b"\0"):
        if rec:
            meta, p = rec.split(b"\t", 1)
            mode, typ, oid = meta.decode().split(" ")
            if mode == GITLINK:
                raise Reject(f"dependency {path}: nested submodule unsupported: {p.decode(errors='replace')}")
            tracked[p] = (mode, oid)
    index = {}
    for rec in git(sub, "ls-files", "--stage", "-z").split(b"\0"):
        if rec:
            meta, p = rec.split(b"\t", 1)
            mode, oid, stage = meta.decode().split(" ")
            if stage != "0":
                raise Reject(f"dependency {path}: unmerged index entry")
            index[p] = (mode, oid)
    if index != tracked:
        raise Reject(f"dependency {path}: staged changes")
    real_sub = os.path.realpath(sub)
    for p, (mode, oid) in sorted(tracked.items()):
        full = os.path.join(os.fsencode(sub), p)
        shown = p.decode(errors="replace")
        try:
            st = os.lstat(full)
            if os.path.realpath(os.path.dirname(full)) != os.path.join(os.fsencode(real_sub), os.path.dirname(p)).rstrip(b"/"):
                raise Reject(f"dependency {path}: path escapes the checkout: {shown}")
            if mode == "120000":
                if not stat.S_ISLNK(st.st_mode):
                    raise Reject(f"dependency {path}: modified tracked file: {shown}")
                data = os.readlink(full)
            else:
                if not stat.S_ISREG(st.st_mode) or bool(st.st_mode & 0o100) != (mode == "100755"):
                    raise Reject(f"dependency {path}: modified tracked file: {shown}")
                data = read_plain(Path(os.fsdecode(full)), shown)
        except FileNotFoundError:
            raise Reject(f"dependency {path}: deleted tracked file: {shown}") from None
        if _blob_id(data).hex() != oid:
            raise Reject(f"dependency {path}: modified tracked file: {shown}")
    others = git(sub, "ls-files", "--others", "--exclude-standard", "-z")
    if others.strip(b"\0"):
        first = others.split(b"\0", 1)[0].decode(errors="replace")
        raise Reject(f"dependency {path}: untracked file: {first}")
    # Point-in-time check of a trusted, user-managed checkout: it is not held open, so a change
    # made while or after it runs is outside this check (D-027 limits).
    return {"path": path, "checkout": str(sub), "gitlink": gitlink, "head": head, "clean": True}


def export_commit(repo: Path, commit: str, dest: Path) -> str:
    """Write the commit's tree into a NEW directory from verified blobs. Returns the tree id."""
    tree = commit_tree(repo, commit)
    files = tree_files(repo, tree, gitlinks=True)
    for path, (mode, oid) in sorted(files.items()):
        if mode == GITLINK:
            check_dependency(repo, path, oid.hex())
    files = {p: v for p, v in files.items() if v[0] != GITLINK}  # dependencies are not exported
    blobs = read_objects(repo, [o.hex() for _, o in files.values()], "blob")
    os.mkdir(dest, 0o755)  # must not exist
    for path, (mode, oid) in sorted(files.items()):
        target = Path(dest) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o755 if mode == "100755" else 0o644)
        with os.fdopen(fd, "wb") as f:
            f.write(blobs[oid.hex()])
    return tree


def snapshot_files(root: Path, trusted_uid: int | None) -> dict[str, tuple[str, bytes]]:
    """Walk the sealed snapshot without following links. Only regular files and directories;
    with trusted_uid, every entry must be owned by it and not group/other writable."""
    out = {}
    root = Path(os.path.abspath(root))
    if os.path.islink(root) or not root.is_dir():
        raise Reject("snapshot is not a real directory")
    rst = os.lstat(root)
    if rst.st_mode & 0o7000 or (trusted_uid is not None and (rst.st_uid != trusted_uid or rst.st_mode & 0o022)):
        raise Reject("snapshot root not sealed (owner/mode/special bits)")

    def onerror(e):
        raise Reject(f"snapshot unreadable: {e}")

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=onerror):
        for name in dirnames + filenames:
            full = os.path.join(dirpath, name)
            st = os.lstat(full)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if stat.S_ISLNK(st.st_mode):
                raise Reject(f"symlink in snapshot: {rel}")
            if trusted_uid is not None and (st.st_uid != trusted_uid or st.st_mode & 0o022):
                raise Reject(f"snapshot entry not sealed (owner/mode): {rel}")
            if st.st_mode & 0o7000:
                raise Reject(f"setuid/setgid/sticky bit in snapshot: {rel}")
            if ".git" in rel.split("/"):
                raise Reject(f"snapshot contains a .git entry: {rel}")
            if stat.S_ISDIR(st.st_mode):
                continue
            if not stat.S_ISREG(st.st_mode):
                raise Reject(f"non-regular file in snapshot: {rel}")
            mode = "100755" if st.st_mode & 0o100 else "100644"
            out[rel] = (mode, _blob_id(read_plain(Path(full), rel)))
    return out


# ------------------------------------------------------------------ schemas
APPROVAL_KEYS = {"schema", "project", "contract_path", "contract_sha256", "base_tree", "frozen", "editable",
                 "command", "environment", "seeds", "budget", "expires", "approved_by", "approved_at"}
RUN_KEYS = {"schema", "run_id", "task_id", "project", "kind", "approval_sha256", "snapshot_commit",
            "snapshot_tree", "argv", "env", "environment", "seeds", "reservation", "launch", "outcome"}
LEDGER_KEYS = {"schema", "kind", "run_id", "approval_sha256", "run_sha256", "runs", "gpu_hours", "at"}


def validate_approval(a):
    keys(a, APPROVAL_KEYS, "approval")
    if a["schema"] != "approval/1" or not isinstance(a["project"], str) or not PROJECT.fullmatch(a["project"]):
        raise Reject("approval: schema/project invalid")
    relpath(a["contract_path"], "contract_path")
    if not isinstance(a["contract_sha256"], str) or not HEX64.fullmatch(a["contract_sha256"]):
        raise Reject("approval: contract_sha256 invalid")
    if not isinstance(a["base_tree"], str) or not HEX40.fullmatch(a["base_tree"]):
        raise Reject("approval: base_tree invalid")
    if not isinstance(a["frozen"], list) or not a["frozen"]:
        raise Reject("approval: frozen must be a non-empty list")
    seen = set()
    for f in a["frozen"]:
        keys(f, {"path", "sha256"}, "frozen entry")
        relpath(f["path"], "frozen path")
        if f["path"].endswith("/") or f["path"] in seen or not HEX64.fullmatch(str(f["sha256"])):
            raise Reject(f"frozen entry invalid or duplicate: {f['path']}")
        seen.add(f["path"])
    if not isinstance(a["editable"], list) or not a["editable"]:
        raise Reject("approval: editable must be a non-empty list")
    for e in a["editable"]:
        relpath(e, "editable path")
    keys(a["command"], {"argv_template", "slots", "env"}, "approval command")
    tpl, slots = a["command"]["argv_template"], a["command"]["slots"]
    check_env(a["command"]["env"], "approval command")
    if not isinstance(tpl, list) or not tpl or not all(isinstance(x, str) for x in tpl):
        raise Reject("approval: argv_template must be a non-empty list of strings")
    if not tpl[0].startswith("/"):
        raise Reject("approval: argv_template[0] must be an absolute path")
    if not isinstance(slots, dict):
        raise Reject("approval: slots must be an object")
    for name, rx in slots.items():
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", name) or name in ("snapshot", "run_dir"):
            raise Reject(f"approval: bad slot name {name!r}")
        try:
            re.compile(rx)
        except (re.error, TypeError):
            raise Reject(f"approval: slot {name} regex invalid") from None
    for el in tpl:
        m = SLOT.fullmatch(el)
        if m and m.group(1) not in slots and el not in BUILTIN:
            raise Reject(f"approval: template uses undeclared slot {el}")
        if not m and "{" in el and not any(el.startswith(b) and "{" not in el[len(b):] for b in BUILTIN):
            raise Reject(f"approval: placeholders must be whole elements or one leading builtin: {el}")
    if not isinstance(a["environment"], dict) or not all(isinstance(v, str) for v in a["environment"].values()):
        raise Reject("approval: environment must map names to strings")
    keys(a["seeds"], {"train", "eval"}, "approval seeds")
    for k in ("train", "eval"):
        if not isinstance(a["seeds"][k], list) or not all(is_int(s) for s in a["seeds"][k]):
            raise Reject("approval: seeds must be integer lists")
    if set(a["seeds"]["train"]) & set(a["seeds"]["eval"]):
        raise Reject("approval: train and eval seed lists must be disjoint")
    keys(a["budget"], {"runs", "gpu_hours"}, "approval budget")
    if not is_int(a["budget"]["runs"]) or a["budget"]["runs"] < 1:
        raise Reject("approval: budget invalid")
    units(a["budget"]["gpu_hours"], "approval budget")
    if not isinstance(a["approved_by"], str):
        raise Reject("approval: approved_by must be a string")
    parse_time(a["expires"], "approval expires")
    parse_time(a["approved_at"], "approval approved_at")


def validate_run(r):
    keys(r, RUN_KEYS, "run")
    if r["schema"] != "run/1" or not isinstance(r["run_id"], str) or not RUN_ID.fullmatch(r["run_id"]):
        raise Reject("run: schema/run_id invalid")
    if not isinstance(r["task_id"], str) or not TASK_ID.fullmatch(r["task_id"]):
        raise Reject("run: task_id invalid")
    if r["kind"] not in ("train", "eval"):
        raise Reject("run: kind must be train or eval")
    for k, rx in (("approval_sha256", HEX64), ("snapshot_commit", HEX40), ("snapshot_tree", HEX40)):
        if not isinstance(r[k], str) or not rx.fullmatch(r[k]):
            raise Reject(f"run: {k} invalid")
    if not isinstance(r["argv"], list) or not all(isinstance(x, str) and "\0" not in x for x in r["argv"]):
        raise Reject("run: argv must be a list of strings")
    check_env(r["env"], "run")
    if not isinstance(r["seeds"], list) or not r["seeds"] or not all(is_int(s) for s in r["seeds"]):
        raise Reject("run: seeds must be a non-empty integer list")
    keys(r["reservation"], {"runs", "gpu_hours"}, "run reservation")
    if not is_int(r["reservation"]["runs"]) or r["reservation"]["runs"] != 1:
        raise Reject("run: reservation must be runs=1 and positive gpu_hours")
    units(r["reservation"]["gpu_hours"], "run reservation")
    if r["launch"] is not None or r["outcome"] is not None:
        raise Reject("run: packet already has launch/outcome (reuse)")


def parse_ledger(text: str) -> dict[str, list[dict]]:
    """Per-RUN entry lists with legal transitions: reserve, then at most one consume or release."""
    per: dict[str, list[dict]] = {}
    for i, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        e = loads(line)
        keys(e, LEDGER_KEYS, f"ledger line {i}")
        ok = (e["schema"] == "budget/1" and e["kind"] in ("reserve", "consume", "release")
              and isinstance(e["run_id"], str) and RUN_ID.fullmatch(e["run_id"])
              and isinstance(e["approval_sha256"], str) and HEX64.fullmatch(e["approval_sha256"])
              and isinstance(e["run_sha256"], str) and HEX64.fullmatch(e["run_sha256"])
              and is_int(e["runs"]) and e["runs"] == 1)
        if not ok:
            raise Reject(f"ledger line {i} invalid")
        e["units"] = units(e["gpu_hours"], f"ledger line {i}", allow_zero=e["kind"] == "consume")
        parse_time(e["at"], f"ledger line {i}")
        seq = per.setdefault(e["run_id"], [])
        if (e["kind"] == "reserve") != (not seq) or len(seq) >= 2:
            raise Reject(f"ledger line {i}: illegal transition for {e['run_id']}")
        if seq and (e["approval_sha256"] != seq[0]["approval_sha256"] or e["run_sha256"] != seq[0]["run_sha256"]):
            raise Reject(f"ledger line {i}: binding differs from the reservation")
        if e["kind"] == "release" and e["units"] != seq[0]["units"]:
            raise Reject(f"ledger line {i}: release must equal the reservation")
        seq.append(e)
    return per


# ------------------------------------------------------------------- checks
def check_argv(a, r):
    tpl, slots = a["command"]["argv_template"], a["command"]["slots"]
    argv = r["argv"]
    if len(argv) != len(tpl):
        raise Reject(f"argv length {len(argv)} differs from the approved template ({len(tpl)})")
    values: dict[str, str] = {}
    for i, (t, v) in enumerate(zip(tpl, argv)):
        m = SLOT.fullmatch(t)
        if m and t not in BUILTIN:
            name = m.group(1)
            if not re.fullmatch(slots[name], v, flags=re.ASCII):
                raise Reject(f"argv[{i}] value {v!r} does not match slot {name}")
            if values.setdefault(name, v) != v:
                raise Reject(f"slot {name} used with inconsistent values")
        elif v != t:
            raise Reject(f"argv[{i}] {v!r} differs from the approved template element {t!r}")
    if "run_id" in values and values["run_id"] != r["run_id"]:
        raise Reject("argv run_id slot differs from the packet RUN ID")
    if "seed" in values:
        if not values["seed"].isdigit() or [int(values["seed"])] != r["seeds"]:
            raise Reject("argv seed slot must equal the packet's single seed")


def check(phase: str, approval_p: Path, run_p: Path, budget_p: Path, snapshot: Path, repo: Path,
          trusted_uid: int = 0, now: _dt.datetime | None = None, actual_hours=None,
          expect_run_sha256: str | None = None, expect_task: str | None = None,
          expect_commit: str | None = None) -> dict:
    """Validate once from captured bytes and return the validated, immutable run spec."""
    now = now or _dt.datetime.now().astimezone()
    production = trusted_uid == 0
    if production:
        approval_p = canonical_abs(approval_p, "approval")
        budget_p = canonical_abs(budget_p, "budget ledger")
        snapshot = canonical_abs(snapshot, "snapshot")
    abytes = read_trusted(approval_p, trusted_uid, APPROVAL_ROOT if production else None, "approval")
    approval = loads(abytes.decode("utf-8"))
    validate_approval(approval)
    rbytes = read_plain(run_p, "run packet")
    a_sha, r_sha = hashlib.sha256(abytes).hexdigest(), hashlib.sha256(rbytes).hexdigest()
    if expect_run_sha256 is not None and r_sha != expect_run_sha256:  # before decoding the bytes
        raise Reject("run packet bytes differ from the expected (reviewed) packet digest")
    run = loads(rbytes.decode("utf-8"))
    validate_run(run)
    # task and commit come from the same captured bytes as the digest (two commits can share a tree)
    if expect_task is not None and run["task_id"] != expect_task:
        raise Reject("packet task_id differs from the expected (reported) task")
    if expect_commit is not None and run["snapshot_commit"] != expect_commit:
        raise Reject("packet snapshot_commit differs from the expected (reported) commit")
    store_dir = Path(os.path.abspath(approval_p)).parent
    if production and store_dir != APPROVAL_ROOT / approval["project"]:
        raise Reject("approval is not in the protected approval store for its project")
    if Path(os.path.abspath(budget_p)) != store_dir / LEDGER_NAME:
        raise Reject(f"budget ledger must be {LEDGER_NAME} beside the approval")
    if approval["approved_by"].strip() in ("", "PENDING-HUMAN"):
        raise Reject("approval not signed off by the human (approved_by)")
    if run["approval_sha256"] != a_sha:
        raise Reject("approval digest mismatch")
    if run["project"] != approval["project"]:
        raise Reject("project mismatch")
    # Expiry limits new reservations and launches. Finalizing (consume/release) only records
    # what already happened, so it must stay possible after expiry.
    if phase in ("reserve", "launch") and parse_time(approval["expires"], "expires") <= now:
        raise Reject("approval expired")

    if run["environment"] != approval["environment"]:
        raise Reject("environment mismatch")
    if run["env"] != approval["command"]["env"]:
        raise Reject("run env differs from the approved command env")
    if not set(run["seeds"]) <= set(approval["seeds"][run["kind"]]):
        raise Reject(f"seeds not in the approved {run['kind']} list")
    check_argv(approval, run)

    # sealed snapshot identity: location, ownership, content, and commit binding
    snap_abs = Path(os.path.abspath(snapshot))
    if production:
        if snap_abs != RUNS_ROOT / approval["project"] / run["run_id"] / "src":
            raise Reject("snapshot is not the protected sealed copy for this project and RUN")
        trusted_chain(snap_abs, trusted_uid, RUNS_ROOT, "sealed snapshot")
    snap = snapshot_files(snapshot, trusted_uid if production else None)
    if not HEX40.fullmatch(run["snapshot_tree"]):
        raise Reject("snapshot_tree must be 40-hex")
    try:  # the listing must re-hash to the packet's tree id (gitlinks kept as entries)
        files = tree_files(repo, run["snapshot_tree"], gitlinks=True)
    except Reject:
        raise Reject("sealed snapshot tree hash differs from the packet snapshot_tree") from None
    if snap != {p: v for p, v in files.items() if v[0] != GITLINK}:
        raise Reject("sealed snapshot tree hash differs from the packet snapshot_tree")
    if commit_tree(repo, run["snapshot_commit"]) != run["snapshot_tree"]:
        raise Reject("snapshot_commit does not name snapshot_tree")
    base = tree_files(repo, approval["base_tree"], gitlinks=True)
    frozen = {f["path"]: f["sha256"] for f in approval["frozen"]}
    for path, digest in frozen.items():
        if path not in snap:
            raise Reject(f"frozen file missing: {path}")
        if hashlib.sha256(read_plain(snap_abs / path, path)).hexdigest() != digest:
            raise Reject(f"frozen file changed: {path}")
    for p in sorted(p for p in set(files) | set(base) if files.get(p) != base.get(p)):
        if GITLINK in (files.get(p, ("",))[0], base.get(p, ("",))[0]):  # editable prefixes never cover a pin
            raise Reject(f"dependency gitlink added, removed or changed versus the approved base: {p}")
        if not under(p, approval["editable"]):
            raise Reject(f"change outside editable surface: {p}")
        if p in frozen:
            raise Reject(f"frozen file changed: {p}")
    deps = []  # user-managed dependencies: at the gitlink and clean when a run is reserved or launched
    if phase in ("reserve", "launch"):
        deps = [check_dependency(repo, p, v[1].hex()) for p, v in sorted(files.items()) if v[0] == GITLINK]
    cp = approval["contract_path"]
    if cp not in snap or hashlib.sha256(read_plain(snap_abs / cp, cp)).hexdigest() != approval["contract_sha256"]:
        raise Reject("contract digest mismatch")

    # budget (integer milli-hours; releases only free what they reserved; overages block)
    ledger_text = read_trusted(budget_p, trusted_uid, APPROVAL_ROOT if production else None,
                               "budget ledger").decode("utf-8")
    if ledger_text and not ledger_text.endswith("\n"):
        raise Reject("budget ledger does not end with a newline (interrupted append?); reconcile first")
    per = parse_ledger(ledger_text)
    used_runs = used_mh = 0
    for seq in per.values():
        if seq[0]["approval_sha256"] != a_sha or (len(seq) == 2 and seq[1]["kind"] == "release"):
            continue
        used_runs += 1
        used_mh += max(seq[0]["units"], seq[1]["units"] if len(seq) == 2 else 0)
    mine = per.get(run["run_id"], [])
    res = run["reservation"]
    res_units = units(res["gpu_hours"], "run reservation")
    cap_runs, cap_mh = approval["budget"]["runs"], units(approval["budget"]["gpu_hours"], "approval budget")
    # the one open-reservation test shared by launch, consume and release
    open_for_packet = ([e["kind"] for e in mine] == ["reserve"] and mine[0]["approval_sha256"] == a_sha
                       and mine[0]["run_sha256"] == r_sha and mine[0]["units"] == res_units)
    spec = {"approval_sha256": a_sha, "run_sha256": r_sha, "run": run, "snapshot": str(snap_abs),
            "argv_template": list(approval["command"]["argv_template"]), "dependencies": deps}
    if phase == "reserve":
        if mine:
            raise Reject("reused RUN ID")
        if used_runs + 1 > cap_runs or used_mh + res_units > cap_mh:
            raise Reject("budget exhausted")
        line = {"schema": "budget/1", "kind": "reserve", "run_id": run["run_id"], "approval_sha256": a_sha,
                "run_sha256": r_sha, "runs": 1, "gpu_hours": hours_out(res_units),
                "at": now.isoformat(timespec="seconds")}
        out = json.dumps(line, separators=(",", ":"))
        parse_ledger(ledger_text + out + "\n")
        return dict(spec, ok=True, phase=phase, ledger_line=out)
    if phase == "launch":
        if not open_for_packet:
            raise Reject("RUN is not reserved exactly once for this exact packet (or already consumed/released)")
        if used_runs > cap_runs or used_mh > cap_mh:
            raise Reject("ledger over budget (unresolved overage)")
        return dict(spec, ok=True, phase=phase)
    if phase in ("consume", "release"):
        if not open_for_packet:
            raise Reject("RUN is not reserved exactly once for this exact packet (or already finalized)")
        if phase == "release":
            if actual_hours is not None:
                raise Reject("release takes no --gpu-hours (it frees exactly the reservation)")
            hours = hours_out(mine[0]["units"])
        else:
            if actual_hours is None:
                raise Reject("consume needs --gpu-hours")
            hours = hours_out(units(actual_hours, "consume", allow_zero=True))
        line = {"schema": "budget/1", "kind": phase, "run_id": run["run_id"], "approval_sha256": a_sha,
                "run_sha256": r_sha, "runs": 1, "gpu_hours": hours, "at": now.isoformat(timespec="seconds")}
        out = json.dumps(line, separators=(",", ":"))
        parse_ledger(ledger_text + out + "\n")  # the prospective transition must replay cleanly
        return dict(spec, ok=True, phase=phase, ledger_line=out)
    raise Reject(f"unknown phase {phase}")


def hours_arg(s: str) -> decimal.Decimal:
    if not re.fullmatch(r"[0-9]{1,7}(\.[0-9]{1,3})?", s):
        raise argparse.ArgumentTypeError("GPU-hours: digits with at most 3 decimals, e.g. 0.42")
    return decimal.Decimal(s)


def sha_arg(s: str) -> str:
    if not HEX64.fullmatch(s):
        raise argparse.ArgumentTypeError("expected 64 lowercase hex digits")
    return s


def task_arg(s: str) -> str:
    if not TASK_ID.fullmatch(s):
        raise argparse.ArgumentTypeError("expected a task id like T201")
    return s


def commit_arg(s: str) -> str:
    if not HEX40.fullmatch(s):
        raise argparse.ArgumentTypeError("expected 40 lowercase hex digits")
    return s


def main(argv=None, trusted_uid: int = 0) -> int:
    if os.geteuid() == 0:
        print("refusing to run as root (D-016)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    for k in ("--repo", "--commit", "--dest"):
        e.add_argument(k, required=True)
    c = sub.add_parser("check")
    c.add_argument("--phase", required=True, choices=("reserve", "launch", "consume", "release"))
    c.add_argument("--gpu-hours", type=hours_arg, help="actual GPU-hours (phase consume), e.g. 0.42")
    c.add_argument("--expect-run-sha256", required=True, type=sha_arg,
                   help="sha256 of the run packet as reviewed (from the lead's report)")
    c.add_argument("--expect-task", required=True, type=task_arg, help="accepted task id from the lead's report")
    c.add_argument("--expect-commit", required=True, type=commit_arg, help="snapshot commit from the lead's report")
    for k in ("--approval", "--run", "--budget", "--snapshot", "--repo"):
        c.add_argument(k, required=True)
    v = sub.add_parser("verify-ledger", help="replay a ledger with this version (preflight before upgrades)")
    v.add_argument("--budget", required=True)
    ns = ap.parse_args(argv)
    try:
        if ns.cmd == "export":
            tree = export_commit(Path(ns.repo), ns.commit, Path(ns.dest))
            print(json.dumps({"commit": ns.commit, "tree": tree, "dest": os.path.abspath(ns.dest)}))
            return 0
        if ns.cmd == "verify-ledger":
            text = read_plain(Path(ns.budget), "budget ledger").decode("utf-8")
            if text and not text.endswith("\n"):
                raise Reject("budget ledger does not end with a newline")
            per = parse_ledger(text)
            print(json.dumps({"ok": True, "runs": len(per),
                              "open": sorted(r for r, s in per.items() if len(s) == 1)}))
            return 0
        out = check(ns.phase, Path(ns.approval), Path(ns.run), Path(ns.budget), Path(ns.snapshot),
                    Path(ns.repo), trusted_uid=trusted_uid, actual_hours=ns.gpu_hours,
                    expect_run_sha256=ns.expect_run_sha256, expect_task=ns.expect_task,
                    expect_commit=ns.expect_commit)
    except (Reject, OSError, UnicodeDecodeError, ArithmeticError) as e:
        print(f"contract-check: REJECT: {e}", file=sys.stderr)
        return 1
    if ns.phase != "launch":
        print(out["ledger_line"])
    else:
        print(json.dumps({"ok": True, "run_sha256": out["run_sha256"]}), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
