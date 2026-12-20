#!/usr/bin/python3 -IS
"""Run one review round: a fresh reviewer process on a fresh copy of the exact candidate (D-037).

  review_run.py run --repo DIR --commit OID --tree OID --request FILE --out FILE [--round N]
                    [--previous-review FILE SHA256] [--previous-disposition FILE SHA256]
                    [--evidence FILE SHA256]... [--codex PATH] [--timeout S]

Identity comes only from --commit and --tree, full 40-hex object ids: --commit must be a commit of
--repo whose tree is --tree. The request is content for the reviewer; nothing in it is parsed.

Each run makes a new temporary directory (mkdtemp), so nothing a stopped run left behind can block
a later one. In it:
- workspace/: an empty repository that fetches the candidate commit with its history from --repo
  and checks it out detached, verified against --commit and --tree. Untracked, ignored or modified
  files, other refs, hooks and config of --repo do not come along. Submodules are not initialized;
  their gitlinks are part of the tree.
- inputs/: read-only copies of the request, the review format and procedure, and of each file given
  with a sha256 (previous review and disposition, evidence), made from the bytes whose digest was
  checked. Whether those files belong to this review chain is decided by review_check.py, not here.
The reviewer is a new `codex exec` process rooted at the workspace with a read-only sandbox, never a
resumed session: earlier rounds reach it only as these files. The workspace and the repository
instructions the reviewer loads from it come from the candidate. The sandbox is not a jail: the
reviewer can still read other files on the host.

Tracked symlinks are judged from the candidate tree alone: a target that is absolute, or that
resolves (through other tracked links) outside the workspace root, refuses the run.

Only when the reviewer exits 0 within --timeout (elapsed time) and its final message is UTF-8 and
starts with a ```json block holding a review/1 object is that message published at --out, by one
create-only link; --out must not exist. Every other ending (non-zero exit, timeout, a missing or malformed message, an error of
this tool, an interrupt before the link) publishes nothing. A reviewer still running at --timeout is
killed (processes it started may outlive it); one whose exit is seen only after --timeout of elapsed
time is also a timeout, though nothing was killed. The temporary directory is removed on the way out, best
effort. Prints a JSON summary with the session id, its rollout and the usage the rollout reports;
exits 0 when --out was published, 2 when the run was refused before its temporary directory was made
(options, identity, symlinks, input files, the reviewer executable), 1 for every other ending. A
relative --codex is resolved against the caller's directory and a bare name on PATH, and must be an
executable regular file (a symlink to one counts), before the run.
"""
import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import channel_accept as ca  # noqa: E402
import usage_record as ur  # noqa: E402

OID = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
MAX_LINK_HOPS = 40  # as Linux's path lookup
MAX_TIMEOUT_S = 86400
HARNESS = Path(__file__).resolve().parent.parent
Refused = ca.Reject


def git(repo: Path, *args) -> str:
    return ca.git(repo, *args).decode("utf-8", "surrogateescape").strip()


def check_identity(repo: Path, commit: str, tree: str) -> None:
    for name, oid in (("--commit", commit), ("--tree", tree)):
        if not OID.fullmatch(oid):
            raise Refused(f"{name} must be a full 40-hex object id")
    try:
        kind = git(repo, "cat-file", "-t", commit)
    except Refused:
        raise Refused(f"--commit {commit} is not an object of {repo}") from None
    if kind != "commit":
        raise Refused(f"--commit {commit} is a {kind}, not a commit")
    if git(repo, "rev-parse", "--verify", "--end-of-options", f"{commit}^{{tree}}") != tree:
        raise Refused("--tree is not the tree of --commit")


def tracked_links(repo: Path, commit: str) -> dict:
    """{path: target} for every symlink (mode 120000) in the candidate tree."""
    links = {}
    for rec in ca.git(repo, "ls-tree", "-r", "-z", "--full-tree", commit).split(b"\0"):
        if rec.startswith(b"120000 "):
            meta, path = rec.split(b"\t", 1)
            target = ca.git(repo, "cat-file", "blob", meta.split()[2].decode("ascii"))
            if b"\0" in target:
                raise Refused(f"tracked symlink {path.decode('utf-8', 'replace')} has a NUL in its target")
            links[path.decode("utf-8", "surrogateescape")] = target.decode("utf-8", "surrogateescape")
    return links


def resolves_inside(links: dict, path: str) -> bool:
    """Walk path from the workspace root, following tracked links lexically; False if it leaves the root."""
    todo, done, hops = path.split("/"), [], 0
    while todo:
        part = todo.pop(0)
        if part in ("", "."):
            continue
        if part == "..":
            if not done:
                return False
            done.pop()
            continue
        done.append(part)
        target = links.get("/".join(done))
        if target is not None:
            hops += 1
            if target.startswith("/") or hops > MAX_LINK_HOPS:
                return False
            done.pop()
            todo = target.split("/") + todo
    return True


def check_links(repo: Path, commit: str) -> None:
    links = tracked_links(repo, commit)
    for path in sorted(links):
        if not resolves_inside(links, path):
            raise Refused(f"tracked symlink {path} -> {links[path]} leads outside the workspace")


def read(path, what: str) -> bytes:
    return ca.read_nofollow(Path(os.path.abspath(path)), what)


def given(name: str, pair, what: str) -> dict:
    """{name: bytes} for a FILE SHA256 pair, after checking the digest of the bytes read."""
    path, digest = pair
    if not SHA256.fullmatch(digest):
        raise Refused(f"{what}: the sha256 must be 64 lowercase hex digits")
    data = read(path, what)
    if ca.sha256(data) != digest:
        raise Refused(f"{what}: {path} does not have sha256 {digest}")
    return {name: data}


def materialize(repo: Path, commit: str, tree: str, ws: Path) -> None:
    ca.git(ws.parent, "init", "-q", "--template=", str(ws))  # no hooks or templates
    ca.git(ws, "fetch", "-q", "--no-tags", "--no-recurse-submodules", str(repo), commit)
    ca.git(ws, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", commit)
    if git(ws, "rev-parse", "HEAD") != commit or git(ws, "rev-parse", "HEAD^{tree}") != tree:
        raise Refused("the workspace is not at the candidate commit and tree")


def prompt(commit: str, tree: str, rnd: int, listed: list) -> str:
    return "\n".join([
        f"You are the independent reviewer of review round {rnd}. Your working directory is a fresh checkout of "
        f"commit {commit} (tree {tree}); check it with git rev-parse.",
        "Your inputs are read-only files outside the checkout, each checked against the sha256 shown:",
        *(f"- {path} sha256 {digest}" for path, digest in listed),
        "request.md says what to review. review-format.md (review/1) and review-procedure.md (the five passes) say how.",
        "Do not modify any file. Do not request approval for any command.",
        "Your final message is the result: a review/1 record as the first ```json block, then free text.",
    ])


def is_review(data: bytes) -> bool:
    """Framing only, as review_check.py reads it: UTF-8, a first ```json block holding a review/1 object."""
    try:
        rec, _ = ca.read_record(data, "review")
    except (Refused, ValueError):
        return False
    return isinstance(rec, dict) and rec.get("schema") == "review/1"


def publish(data: bytes, out: Path) -> None:
    """Write beside --out, then link: --out appears complete or not at all, and only if it did not exist."""
    fd, tmp = tempfile.mkstemp(prefix=f".{out.name}.", dir=out.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o444)
        os.link(tmp, out)
    finally:
        with contextlib.suppress(OSError):  # a staging name left behind is harmless; --out is what counts
            os.unlink(tmp)


def session_of(events: Path):
    """The session id from the thread.started event of `codex exec --json`, or None."""
    try:
        lines = events.read_text(errors="replace").splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict) and ev.get("type") == "thread.started" and isinstance(ev.get("thread_id"), str):
            return ev["thread_id"]
    return None


def rollout_of(session):
    if not session or not re.fullmatch(r"[0-9a-f-]{36}", session):
        return None
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    found = sorted(home.glob(f"sessions/*/*/*/rollout-*{session}.jsonl"))
    return found[-1] if found else None


def usage_of(rollout):
    """The usage the rollout reports (usage/1 fields), as usage_record.py reads it; never estimated."""
    if rollout is None:
        return ur.build("codex-rollout", None, None, None, "no rollout found for the session")
    try:
        return ur.build("codex-rollout", read(rollout, "rollout"), None, None, None)
    except (Refused, OSError) as e:
        return ur.build("codex-rollout", None, None, None, f"rollout unreadable: {e}")


def remove(root: Path):
    """Best effort; returns the path if anything is left."""
    for d, _, _ in os.walk(root):
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
    shutil.rmtree(root, ignore_errors=True)
    return str(root) if os.path.lexists(root) else None


def run(ns) -> int:
    started = ca.now()
    repo, out = Path(os.path.abspath(ns.repo)), Path(os.path.abspath(ns.out))
    try:
        if ns.round < 1:
            raise Refused("--round must be 1 or more")
        if not 1 <= ns.timeout <= MAX_TIMEOUT_S:
            raise Refused(f"--timeout must be 1..{MAX_TIMEOUT_S} seconds")
        if os.path.lexists(out):
            raise Refused(f"{out} exists; a review result is written once")
        ca.real_dir(out.parent, "--out directory")
        check_identity(repo, ns.commit, ns.tree)
        check_links(repo, ns.commit)
        files = {"request.md": read(ns.request, "--request"),
                 "review-format.md": read(HARNESS / "schemas" / "README.md", "review format"),
                 "review-procedure.md": read(HARNESS / "skills" / "cross-model-review" / "SKILL.md", "review procedure")}
        if ns.previous_review:
            files.update(given("previous-review.md", ns.previous_review, "--previous-review"))
        if ns.previous_disposition:
            files.update(given("previous-disposition.md", ns.previous_disposition, "--previous-disposition"))
        for n, pair in enumerate(ns.evidence or [], 1):
            files.update(given(f"evidence-{n}-{Path(pair[0]).name}", pair, f"--evidence {n}"))
        codex = ns.codex if "/" in ns.codex else shutil.which(ns.codex)
        if not codex:
            raise Refused(f"--codex {ns.codex} is not on PATH")
        codex = os.path.abspath(codex)  # resolved here, never inside the candidate's workspace
        if not (os.path.isfile(codex) and os.access(codex, os.X_OK)):  # isfile follows a symlink to its target
            raise Refused(f"--codex {codex} is not an executable file")
        root = Path(tempfile.mkdtemp(prefix="review-run-"))
    except (Refused, OSError) as e:
        print(json.dumps({"refused": str(e)}), file=sys.stderr)
        return 2

    ws, inputs, events, result = root / "workspace", root / "inputs", root / "events.jsonl", root / "result.md"
    code = error = session = None
    published = False
    try:
        materialize(repo, ns.commit, ns.tree, ws)
        inputs.mkdir(mode=0o700)
        for name, data in files.items():
            (inputs / name).write_bytes(data)
            (inputs / name).chmod(0o400)
        inputs.chmod(0o500)
        listed = [(str(inputs / name), ca.sha256(data)) for name, data in files.items()]
        cmd = [codex, "exec", "-C", str(ws), "-s", "read-only", "--json", "-o", str(result),
               prompt(ns.commit, ns.tree, ns.round, listed)]
        launched = time.monotonic()
        with open(events, "xb") as ev:
            try:
                code = subprocess.run(cmd, cwd=ws, stdin=subprocess.DEVNULL, stdout=ev, stderr=subprocess.DEVNULL,
                                      timeout=ns.timeout, check=False).returncode
            except subprocess.TimeoutExpired:
                error = "timeout"
        if error is None and time.monotonic() - launched > ns.timeout:
            error = "timeout"  # its exit was seen only after the deadline; nothing was killed
        session = session_of(events)
        if code == 0 and error is None:
            data = read(result, "the reviewer's final message") if result.exists() else b""
            if is_review(data):
                publish(data, out)
                published = True
            else:
                error = "the reviewer's final message is missing or does not start with a review/1 record"
        elif error is None:
            error = f"the reviewer exited with {code}"
    except (Refused, OSError) as e:
        error = str(e)
    finally:
        left = remove(root)
    rollout = rollout_of(session)
    usage = usage_of(rollout)
    print(json.dumps({"commit": ns.commit, "tree": ns.tree, "round": ns.round, "exit_code": code, "error": error,
                      "result": str(out) if published else None,
                      "inputs": {name: ca.sha256(data) for name, data in files.items()},
                      "session_id": session, "rollout": str(rollout) if rollout else None,
                      "usage": {k: usage[k] for k in ("usage_available", "reason", *ur.FIELDS)},
                      "started_at": started, "finished_at": ca.now(), "left": left}, indent=2))
    return 0 if published else 1


def main(argv=None) -> int:
    if os.geteuid() == 0:
        print("refusing to run as root (D-016)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--repo", required=True)
    r.add_argument("--commit", required=True)
    r.add_argument("--tree", required=True)
    r.add_argument("--request", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--round", type=int, default=1)
    r.add_argument("--previous-review", nargs=2, metavar=("FILE", "SHA256"))
    r.add_argument("--previous-disposition", nargs=2, metavar=("FILE", "SHA256"))
    r.add_argument("--evidence", nargs=2, action="append", metavar=("FILE", "SHA256"))
    r.add_argument("--codex", default="codex")
    r.add_argument("--timeout", type=int, default=1800)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
