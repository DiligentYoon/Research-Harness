#!/usr/bin/python3 -ISB
"""contract-check: verify a run packet against a human approval before launch (D-006, D-016).

Run ONLY as the ordinary user:  /usr/bin/python3 -I -S -B contract_check.py ...
Never run as root. Standard library only; no config files; all inputs are arguments.

  contract_check.py --phase {reserve,launch} --approval A.json --run RUN.json
                    --budget budget.jsonl --snapshot DIR --repo GITREPO

phase reserve: the RUN ID must be new and the reservation must fit the remaining budget.
               On success prints exactly one budget/1 JSON line (to be appended by the human
               with `sudo tee -a` while holding `flock` on the ledger).
phase launch:  the RUN ID must have exactly one matching reservation and no consume/release.
Exit: 0 pass; 1 rejected (reason on stderr); 2 usage error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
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
PROJECT = re.compile(r"[a-z0-9][a-z0-9_-]*")
ENV_KEY = re.compile(r"[A-Z_][A-Z0-9_]*")
SLOT = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
BUILTIN = ("{snapshot}", "{run_dir}")
ENV_DENY_PREFIX = ("LD_", "DYLD_", "PYTHON", "PERL5", "RUBY", "NODE_", "BASH_", "GIT_")
ENV_DENY = {"ENV", "PATH", "HOME", "SHELL", "IFS", "CDPATH"}
ENV_ALLOW = {"PYTHONHASHSEED"}
APPROVAL_ROOT = Path("/var/lib/research-approvals")
GIT = "/usr/bin/git"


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
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const)
    except json.JSONDecodeError as e:
        raise Reject(f"invalid JSON: {e}") from None


def keys(obj, need: set, what: str):
    if not isinstance(obj, dict) or set(obj) != need:
        got = set(obj) if isinstance(obj, dict) else type(obj).__name__
        raise Reject(f"{what}: fields mismatch (expected {sorted(need)}, got {sorted(got) if isinstance(got, set) else got})")


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def is_num(x):
    return (is_int(x) or isinstance(x, float)) and math.isfinite(x)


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


# ------------------------------------------------------------- trusted files
def read_trusted(p: Path, trusted_uid: int, what: str) -> bytes:
    """Read a file that must be owned by trusted_uid and not writable by anyone else,
    with no symlink anywhere on its path and trusted, non-writable parents."""
    p = Path(os.path.abspath(p))
    for parent in reversed(p.parents):
        st = os.lstat(parent)
        if stat.S_ISLNK(st.st_mode):
            raise Reject(f"{what}: symlink in path: {parent}")
    for parent in (p.parent, p.parent.parent):
        st = os.lstat(parent)
        if st.st_uid != trusted_uid or st.st_mode & 0o022:
            raise Reject(f"{what}: parent directory not trusted (owner/mode): {parent}")
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as e:
        raise Reject(f"{what}: cannot open without following links: {e.strerror}") from None
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode):
            raise Reject(f"{what}: not a regular file")
        if st.st_uid != trusted_uid or st.st_mode & 0o022:
            raise Reject(f"{what}: not owned by the trusted user or writable by others")
        return f.read()


def read_plain(p: Path, what: str) -> bytes:
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as e:
        raise Reject(f"{what}: cannot open without following links: {e.strerror}") from None
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise Reject(f"{what}: not a regular file")
        return f.read()


# --------------------------------------------------------- git tree hashing
def _blob_id(data: bytes) -> bytes:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).digest()


def tree_id(files: dict[str, tuple[str, bytes]]) -> str:
    """Git tree hash from {relpath: (mode, raw 20-byte blob id)}; modes 100644/100755 only."""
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
            if isinstance(v, dict):
                entries.append((name.encode() + b"/", b"40000 " + name.encode() + b"\0" + write(v)))
            else:
                entries.append((name.encode(), v[0].encode() + b" " + name.encode() + b"\0" + v[1]))
        body = b"".join(e for _, e in sorted(entries))
        return hashlib.sha1(b"tree %d\0" % len(body) + body).digest()

    return write(root).hex()


def snapshot_files(root: Path) -> dict[str, tuple[str, bytes]]:
    """Walk the sealed snapshot without following links. Reject anything but regular files
    and directories. Empty directories are ignored (git does not track them)."""
    out = {}
    root = Path(os.path.abspath(root))
    if os.path.islink(root) or not root.is_dir():
        raise Reject("snapshot is not a real directory")
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames + filenames:
            full = os.path.join(dirpath, name)
            st = os.lstat(full)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if stat.S_ISLNK(st.st_mode):
                raise Reject(f"symlink in snapshot: {rel}")
            if stat.S_ISDIR(st.st_mode):
                if rel.split("/")[0] == ".git":
                    raise Reject("snapshot contains .git")
                continue
            if not stat.S_ISREG(st.st_mode):
                raise Reject(f"non-regular file in snapshot: {rel}")
            mode = "100755" if st.st_mode & 0o100 else "100644"
            out[rel] = (mode, _blob_id(read_plain(Path(full), rel)))
    return out


def base_files(repo: Path, base_tree: str) -> dict[str, tuple[str, bytes]]:
    """List base_tree with git plumbing, then re-derive its hash so a tampered object
    database cannot lie about the baseline (the listing must hash to base_tree)."""
    env = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_ATTR_NOSYSTEM": "1",
           "GIT_TERMINAL_PROMPT": "0", "LANG": "C", "PATH": "/usr/bin:/bin"}
    r = subprocess.run([GIT, "-C", str(repo), "ls-tree", "-r", "-z", "--full-tree", base_tree],
                       capture_output=True, env=env, check=False)
    if r.returncode != 0:
        raise Reject(f"base_tree not readable in repo: {r.stderr.decode(errors='replace').strip()}")
    out = {}
    for rec in r.stdout.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, typ, oid = meta.decode().split(" ")
        p = path.decode("utf-8", errors="strict")
        if typ != "blob" or mode not in ("100644", "100755"):
            raise Reject(f"base tree has unsupported entry ({mode} {typ}): {p}")
        out[p] = (mode, bytes.fromhex(oid))
    if tree_id(out) != base_tree:
        raise Reject("base tree listing does not hash to base_tree")
    return out


# ------------------------------------------------------------------ schemas
APPROVAL_KEYS = {"schema", "project", "contract_path", "contract_sha256", "base_tree", "frozen", "editable",
                 "command", "environment", "seeds", "budget", "expires", "approved_by", "approved_at"}
RUN_KEYS = {"schema", "run_id", "task_id", "project", "approval_sha256", "snapshot_commit", "snapshot_tree",
            "argv", "env", "environment", "seeds", "reservation", "launch", "outcome"}
LEDGER_KEYS = {"schema", "kind", "run_id", "approval_sha256", "runs", "gpu_hours", "at"}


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
    keys(a["command"], {"argv_template", "slots"}, "approval command")
    tpl, slots = a["command"]["argv_template"], a["command"]["slots"]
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
        if not m and "{" in el and not any(el.startswith(b) for b in BUILTIN):
            raise Reject(f"approval: placeholders must be whole elements or a leading builtin: {el}")
    if not isinstance(a["environment"], dict) or not all(isinstance(v, str) for v in a["environment"].values()):
        raise Reject("approval: environment must map names to strings")
    keys(a["seeds"], {"train", "eval"}, "approval seeds")
    for k in ("train", "eval"):
        if not isinstance(a["seeds"][k], list) or not all(is_int(s) for s in a["seeds"][k]):
            raise Reject("approval: seeds must be integer lists")
    keys(a["budget"], {"runs", "gpu_hours"}, "approval budget")
    if not is_int(a["budget"]["runs"]) or a["budget"]["runs"] < 1 or not is_num(a["budget"]["gpu_hours"]) \
            or a["budget"]["gpu_hours"] <= 0:
        raise Reject("approval: budget invalid")
    parse_time(a["expires"], "approval expires")
    parse_time(a["approved_at"], "approval approved_at")


def validate_run(r):
    keys(r, RUN_KEYS, "run")
    if r["schema"] != "run/1" or not isinstance(r["run_id"], str) or not RUN_ID.fullmatch(r["run_id"]):
        raise Reject("run: schema/run_id invalid")
    for k, rx in (("approval_sha256", HEX64), ("snapshot_commit", HEX40), ("snapshot_tree", HEX40)):
        if not isinstance(r[k], str) or not rx.fullmatch(r[k]):
            raise Reject(f"run: {k} invalid")
    if not isinstance(r["argv"], list) or not all(isinstance(x, str) and "\0" not in x for x in r["argv"]):
        raise Reject("run: argv must be a list of strings")
    if not isinstance(r["env"], dict):
        raise Reject("run: env must be an object")
    for k, v in r["env"].items():
        if not ENV_KEY.fullmatch(k) or not isinstance(v, str) or "\0" in v:
            raise Reject(f"run: env entry invalid: {k}")
        if k not in ENV_ALLOW and (k in ENV_DENY or k.startswith(ENV_DENY_PREFIX)):
            raise Reject(f"run: env variable not allowed: {k}")
    if not isinstance(r["seeds"], list) or not r["seeds"] or not all(is_int(s) for s in r["seeds"]):
        raise Reject("run: seeds must be a non-empty integer list")
    keys(r["reservation"], {"runs", "gpu_hours"}, "run reservation")
    if r["reservation"]["runs"] != 1 or not is_num(r["reservation"]["gpu_hours"]) or r["reservation"]["gpu_hours"] <= 0:
        raise Reject("run: reservation must be runs=1 and positive gpu_hours")
    if r["launch"] is not None or r["outcome"] is not None:
        raise Reject("run: packet already has launch/outcome (reuse)")


def parse_ledger(text: str):
    out = []
    for i, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        e = loads(line)
        keys(e, LEDGER_KEYS, f"ledger line {i}")
        if e["schema"] != "budget/1" or e["kind"] not in ("reserve", "consume", "release") \
                or not RUN_ID.fullmatch(str(e["run_id"])) or not is_int(e["runs"]) or not is_num(e["gpu_hours"]):
            raise Reject(f"ledger line {i} invalid")
        out.append(e)
    return out


# ------------------------------------------------------------------- checks
def under(path, prefixes):
    return any(path == p.rstrip("/") or path.startswith(p.rstrip("/") + "/") for p in prefixes)


def check_argv(a, r):
    tpl, slots = a["command"]["argv_template"], a["command"]["slots"]
    argv = r["argv"]
    if len(argv) != len(tpl):
        raise Reject(f"argv length {len(argv)} differs from the approved template ({len(tpl)})")
    for i, (t, v) in enumerate(zip(tpl, argv)):
        m = SLOT.fullmatch(t)
        if m and t not in BUILTIN:
            name = m.group(1)
            if not re.fullmatch(slots[name], v, flags=re.ASCII):
                raise Reject(f"argv[{i}] value {v!r} does not match slot {name}")
            if name == "run_id" and v != r["run_id"]:
                raise Reject("argv run_id slot differs from the packet RUN ID")
            if name == "seed" and (not v.isdigit() or int(v) not in r["seeds"]):
                raise Reject("argv seed slot not in the packet seeds")
        elif v != t:
            raise Reject(f"argv[{i}] {v!r} differs from the approved template element {t!r}")


def check(phase: str, approval_p: Path, run_p: Path, budget_p: Path, snapshot: Path, repo: Path,
          trusted_uid: int = 0, now: _dt.datetime | None = None) -> dict:
    now = now or _dt.datetime.now().astimezone()
    abytes = read_trusted(approval_p, trusted_uid, "approval")
    approval = loads(abytes.decode("utf-8"))
    validate_approval(approval)
    run = loads(read_plain(run_p, "run packet").decode("utf-8"))
    validate_run(run)
    a_sha = hashlib.sha256(abytes).hexdigest()
    if run["approval_sha256"] != a_sha:
        raise Reject("approval digest mismatch")
    store_dir = Path(os.path.abspath(approval_p)).parent
    if trusted_uid == 0 and store_dir != APPROVAL_ROOT / approval["project"]:
        raise Reject("approval is not in the protected approval store for its project")
    if Path(os.path.abspath(budget_p)).parent != store_dir:
        raise Reject("budget ledger must live beside the approval in the protected store")
    if run["project"] != approval["project"]:
        raise Reject("project mismatch")
    if parse_time(approval["expires"], "expires") <= now:
        raise Reject("approval expired")

    # environment and seeds
    if run["environment"] != approval["environment"]:
        raise Reject("environment mismatch")
    allowed_seeds = set(approval["seeds"]["train"]) | set(approval["seeds"]["eval"])
    if not set(run["seeds"]) <= allowed_seeds:
        raise Reject("seeds not in the approved lists")
    check_argv(approval, run)

    # snapshot identity, frozen surface, editable surface
    snap = snapshot_files(snapshot)
    if tree_id(snap) != run["snapshot_tree"]:
        raise Reject("sealed snapshot tree hash differs from the packet snapshot_tree")
    base = base_files(repo, approval["base_tree"])
    for f in approval["frozen"]:
        p = Path(os.path.abspath(snapshot)) / f["path"]
        if f["path"] not in snap:
            raise Reject(f"frozen file missing: {f['path']}")
        if hashlib.sha256(read_plain(p, f["path"])).hexdigest() != f["sha256"]:
            raise Reject(f"frozen file changed: {f['path']}")
    changed = sorted(p for p in set(snap) | set(base) if snap.get(p) != base.get(p))
    for p in changed:
        if not under(p, approval["editable"]):
            raise Reject(f"change outside editable surface: {p}")
        if any(p == f["path"] for f in approval["frozen"]):
            raise Reject(f"frozen file changed: {p}")
    cp = approval["contract_path"]
    if cp not in snap:
        raise Reject("contract file missing from snapshot")
    if hashlib.sha256(read_plain(Path(os.path.abspath(snapshot)) / cp, cp)).hexdigest() != approval["contract_sha256"]:
        raise Reject("contract digest mismatch")

    # budget
    ledger = parse_ledger(read_trusted(budget_p, trusted_uid, "budget ledger").decode("utf-8"))
    mine = [e for e in ledger if e["approval_sha256"] == a_sha]
    reserved = sum(e["runs"] for e in mine if e["kind"] == "reserve") - sum(e["runs"] for e in mine if e["kind"] == "release")
    hours = sum(e["gpu_hours"] for e in mine if e["kind"] == "reserve") - sum(e["gpu_hours"] for e in mine if e["kind"] == "release")
    entries = [e for e in ledger if e["run_id"] == run["run_id"]]
    res = run["reservation"]
    if phase == "reserve":
        if entries:
            raise Reject("reused RUN ID")
        if reserved + res["runs"] > approval["budget"]["runs"] or hours + res["gpu_hours"] > approval["budget"]["gpu_hours"] + 1e-9:
            raise Reject("budget exhausted")
        line = {"schema": "budget/1", "kind": "reserve", "run_id": run["run_id"], "approval_sha256": a_sha,
                "runs": res["runs"], "gpu_hours": res["gpu_hours"], "at": now.isoformat(timespec="seconds")}
        return {"ok": True, "phase": phase, "ledger_line": json.dumps(line, separators=(",", ":"))}
    if phase == "launch":
        if [e["kind"] for e in entries] != ["reserve"] or entries[0]["approval_sha256"] != a_sha \
                or entries[0]["runs"] != res["runs"] or entries[0]["gpu_hours"] != res["gpu_hours"]:
            raise Reject("RUN ID is not reserved exactly once for this approval (or was already consumed/released)")
        if reserved > approval["budget"]["runs"] or hours > approval["budget"]["gpu_hours"] + 1e-9:
            raise Reject("ledger over budget")
        return {"ok": True, "phase": phase, "approval_sha256": a_sha, "snapshot_tree": run["snapshot_tree"]}
    raise Reject(f"unknown phase {phase}")


def main(argv=None, trusted_uid: int = 0) -> int:
    if os.geteuid() == 0:
        print("refusing to run as root (D-016)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--phase", required=True, choices=("reserve", "launch"))
    for k in ("--approval", "--run", "--budget", "--snapshot", "--repo"):
        ap.add_argument(k, required=True)
    ns = ap.parse_args(argv)
    try:
        out = check(ns.phase, Path(ns.approval), Path(ns.run), Path(ns.budget), Path(ns.snapshot),
                    Path(ns.repo), trusted_uid=trusted_uid)
    except (Reject, OSError, UnicodeDecodeError) as e:
        print(f"contract-check: REJECT: {e}", file=sys.stderr)
        return 1
    if ns.phase == "reserve":
        print(out["ledger_line"])
    else:
        print(json.dumps(out), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
