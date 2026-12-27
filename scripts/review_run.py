#!/usr/bin/python3 -IS
"""Run one review round: a fresh reviewer process on a fresh copy of the exact candidate (D-037, D-038, D-039).

  review_run.py run --repo DIR --commit OID --tree OID --request FILE --out FILE --author-family LABEL
                    (--codex PATH | --claude PATH | [--backend B] --exe PATH) [--model NAME] [--round N]
                    [--previous-review FILE SHA256] [--previous-disposition FILE SHA256]
                    [--evidence FILE SHA256]... [--evidence-dir DIR] [--timeout S]
                    [--kind review|discussion] [--review-id ID] [--diff-base OID] [--extra-round-reason TEXT]

A code review (the default kind) also gets review-prefill.json: the review/1 fields the runner
determines (round, target, families, previous digests, diff_base, project_rules path and digest, and
the id and extra_round_reason when given) to copy verbatim, and exactly the BLOCKING/MAJOR findings
still open after the previous review for the reviewer to give a status. After publication the
summary's record_check reports, apart from code findings, whether the record meets the review/1 rules
and the prefill; it never decides publication, and review_check.py stays the gate. Before a later
round starts, the previous review and disposition must pass the gate's own record validators
(validate_review, validate_disposition, the disposition bound to that review with an entry per
finding); otherwise the run is refused, so a formatting error is fixed in its own round.

--kind discussion (D-042) runs a research discussion instead of a code review, with the same runner
guarantees: the partner gets the discussion procedure (skills/research-discussion/PARTNER.md) and
format (schemas/README.md), must answer with a discussion/1 record for exactly --commit and --tree,
and the manifest carries "kind": "discussion". The subject is free (a result, an algorithm design, a
derivation, a research direction); the request says what it is. Image evidence (.png, .jpg, .jpeg, .webp) is
also attached to the codex prompt with -i; the claude backend reads images from inputs/ itself.
review_check.py never consumes a discussion: it is advisory (D-039 Level B/C).
--evidence-dir DIR adds every regular file under DIR (no symlinks; at most 300 files, 512 MiB) as
evidence, named by its relative path; the runner reads each file once and binds its sha256 in the
prompt and the manifest.

Identity comes only from --commit and --tree, full 40-hex object ids: --commit must be a commit of
--repo whose tree is --tree. The request is content for the reviewer; nothing in it is parsed.

Backends (one interface, review-run/1 + review/1; the reviewer's family comes from the backend,
never from what the review says about itself):
- codex  (provider openai, family gpt): a new `codex exec` process with a read-only sandbox.
- claude (provider anthropic, family claude): a new `claude -p` process with a session id the
  runner generates (never --resume or --continue), --restricted (no user or project settings files,
  so no hooks from the candidate), the tools Read, Grep and Glob, and Bash limited to
  review_git.py: an allowlist of read-only git subcommands and options, run on the workspace's own
  repository with no global, system or caller configuration, that starts no process but git (no
  pager, diff or text-conversion helper, filter, fsmonitor, hook, signature verifier, credential
  helper or transport). Raw git is denied (Bash(git *)); permission mode dontAsk refuses every
  other command except the read-only file commands Claude Code itself allows (cat, head, ...; it
  refuses their helper-starting forms). No OS sandbox: these rules keep candidate-controlled code
  and configured git helpers from running; they are not a filesystem confinement (D-039 DC-R1/R2).
The codex reviewer's commands are bounded by its OS sandbox (read-only, no network) instead. Every
reviewer process starts without global or system git config and without optional git locks.
--author-family names the author's family; a backend of the same family refuses the run.
The backend executable is named explicitly, once, by an absolute path: --codex PATH (the native
codex binary, not its node launcher), --claude PATH, or --backend B --exe PATH. There is no command
search: its realpath, which must be an executable regular file, is what runs (exec'd directly) and
what the manifest records; the lead is trusted to name a trusted executable. The reviewer's PATH is
/usr/bin:/bin, so no candidate or relative entry takes part in its command search.

Each run makes a new temporary directory (mkdtemp), so nothing a stopped run left behind can block
a later one. In it:
- workspace/: an empty repository that fetches the candidate commit with its history from --repo
  and checks it out detached, verified against --commit and --tree. Untracked, ignored or modified
  files, other refs, hooks and config of --repo do not come along. Submodules are not initialized;
  their gitlinks are part of the tree.
- inputs/: read-only copies of the request, the review format and procedure, and of each file given
  with a sha256 (previous review and disposition, evidence), made from the bytes whose digest was
  checked. Whether those files belong to this review chain is decided by review_check.py, not here.
The reviewer is never a resumed session: earlier rounds reach it only as these files. Variables
that tie a process to the calling agent's session are removed from its environment. The workspace
and the repository instructions the reviewer loads from it come from the candidate. The sandbox
is not a jail: the reviewer can still read other files on the host.

Tracked symlinks are judged from the candidate tree alone: a target that is absolute, or that
resolves (through other tracked links) outside the workspace root, refuses the run.

Trust model (D-039): the reviewer is an epistemic quality gate, not an execution-security boundary.
The runner guarantees (Level B, artifact binding): the exact --commit/--tree, checked against the
repository; a clean temporary workspace of that commit; a fresh reviewer process that resumes no
conversation; the backend executable the lead named; the request, format, procedure, previous review
and disposition and evidence bound by sha256 in the prompt it supplies to the invocation; the
invocation's own output artifact (codex: the message it writes to -o; claude: the result of its one
JSON output object, whose session id must be the one the runner chose) as the authoritative review,
bound by sha256; create-only publication of review and manifest. Only when the reviewer exits 0
within --timeout (elapsed time), a session id was observed, and that output artifact is UTF-8 and
starts with a ```json block holding a review/1 object is anything published: first the review-run/1
manifest at --out.run.json, then the review at --out, each by one create-only link; --out must not
exist. The manifest binds the target commit and tree, the backend, provider, family, workspace,
session id, the sha256 of every input and of the published review. It also notes, as observational
metadata (Level C), the models and provider the CLI reports and the session log the CLI keeps (path
and sha256, when one is found): never compared, never a reason to publish or not, and review_check.py
does not re-read or re-interpret it. Intentionally not guaranteed (outside the V2 reviewer authority,
delegated to the underlying CLI/runtime): reviewer filesystem visibility, provider-internal context
turns and event order, provider and model identity, and the helper processes a trusted CLI starts.
Every other ending (non-zero exit, timeout, a missing or malformed output artifact, another session
than the runner's, an error of this tool, an interrupt before the link) publishes no review. One run publishes to an --out at a time: the run holds an exclusive kernel
advisory lock (flock) on --out.lock from before it checks --out until it exits, and a second run
on the same --out is refused. The kernel releases the lock when the process ends, however it ends,
so a stopped run never blocks a later one; a review-run/1 manifest such a run left without its
review (stopped between the two links) is moved aside to --out.run.json.orphan-<random> by the
next run, and anything else there refuses the run. No --out may end in .run.json or .lock (the
names of another --out's manifest and lock); a FIFO, device or directory at either name refuses the
run at once (opened non-blocking, judged by fstat). The reviewer runs with PATH=/usr/bin:/bin, never
the caller's PATH, so no empty, relative, caller or candidate entry takes part in its command search.
A reviewer still running at
--timeout is killed (processes it started may outlive it); one whose exit is seen only after
--timeout of elapsed time is also a timeout, though nothing was killed. The temporary directory
is removed on the way out, best effort. Prints a JSON summary with the session id, its log and the
usage the backend reports; exits 0 when --out was published, 2 when the run was refused before its
temporary directory was made (options, identity, symlinks, input files, the reviewer executable,
a same-family reviewer, another run publishing to --out), 1 for every other ending.
"""
import argparse
import contextlib
import fcntl
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import channel_accept as ca  # noqa: E402
import review_check as rc  # noqa: E402  (record rules only: the gate itself stays review_check.py's)
import usage_record as ur  # noqa: E402

OID = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
FAMILY = re.compile(r"[a-z0-9][a-z0-9._-]*")
SESSION = re.compile(r"[0-9a-f-]{36}")
MAX_LINK_HOPS = 40  # as Linux's path lookup
MAX_TIMEOUT_S = 86400
HARNESS = Path(__file__).resolve().parent.parent
Refused = ca.Reject

# The backend the lead selects fixes the reviewer's provider and family (D-039 DC-R4); the provider
# and model strings a CLI reports are observational metadata only.
BACKENDS = {"codex": {"provider": "openai", "family": "gpt"},
            "claude": {"provider": "anthropic", "family": "claude"}}
# The claude reviewer has no OS sandbox: besides Read, Grep and Glob it may run review_git.py, a fixed
# read-only git subset that starts no process but git. Raw git is denied outright; permission mode dontAsk
# refuses every other command except the read-only ones claude code itself allows (cat, head, ...).
REVIEW_GIT = (sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve().parent / "review_git.py"))
# Variables that tie a child process to the calling agent's session.
SESSION_LINK = re.compile(r"CLAUDECODE|CLAUDE_PID|CLAUDE_CODE_(SESSION|CHILD|MESSAGING)[A-Z_]*")


def manifest_path(out: Path) -> Path:
    return out.with_name(out.name + ".run.json")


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


IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
EVIDENCE_DIR_MAX_FILES = 300
EVIDENCE_DIR_MAX_BYTES = 512 << 20
DISCUSSION_KEYS = {"schema", "id", "iteration", "round", "target_commit", "target_tree", "reviewer_family",
                   "interpretation", "hypothesis_assessment", "expected_vs_actual", "alternative_explanations",
                   "proposals", "next_hypotheses", "disagreements", "evidence_used"}
ASSESSMENTS = ("supported", "refuted", "inconclusive", "cannot-tell", "not-applicable")
PROPOSAL_KINDS = ("reward", "algorithm", "analysis", "experiment", "math", "direction")


def evidence_dir(root, start: int) -> dict:
    """{name: bytes} for every regular file under root (relative path, '/' as '__'), read without
    following links; the digest bound is the digest of the bytes read here."""
    root = Path(os.path.abspath(root))
    ca.real_dir(root, "--evidence-dir")
    out, total = {}, 0

    def unreadable(e):
        raise Refused(f"--evidence-dir: cannot read {e.filename}: {e.strerror}")

    for d, dirs, names in os.walk(root, followlinks=False, onerror=unreadable):
        dirs.sort()
        for n in sorted(names):
            rel = os.path.relpath(os.path.join(d, n), root)
            data = read(os.path.join(d, n), f"--evidence-dir file {rel}")
            total += len(data)
            if len(out) >= EVIDENCE_DIR_MAX_FILES or total > EVIDENCE_DIR_MAX_BYTES:
                raise Refused(f"--evidence-dir holds more than {EVIDENCE_DIR_MAX_FILES} files or "
                              f"{EVIDENCE_DIR_MAX_BYTES >> 20} MiB")
            out[f"evidence-{start + len(out)}-{rel.replace('/', '__')}"] = data
        for sub in dirs:
            if os.path.islink(os.path.join(d, sub)):
                raise Refused(f"--evidence-dir has a symlinked directory: {os.path.relpath(os.path.join(d, sub), root)}")
    return out


SUBJECT_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")  # discussion/1 "iteration": a free label


def is_discussion(data: bytes, commit: str, tree: str, rnd: int) -> bool:
    """A first ```json block holding a discussion/1 record for exactly this commit, tree and round."""
    try:
        rec, _ = ca.read_record(data, "discussion")
    except (Refused, ValueError):
        return False
    if not isinstance(rec, dict) or set(rec) != DISCUSSION_KEYS or rec["schema"] != "discussion/1":
        return False
    lists = ("alternative_explanations", "next_hypotheses", "disagreements", "evidence_used")
    return (rec["target_commit"] == commit and rec["target_tree"] == tree
            and type(rec["round"]) is int and rec["round"] == rnd and rec["hypothesis_assessment"] in ASSESSMENTS
            and isinstance(rec["iteration"], str) and SUBJECT_LABEL.fullmatch(rec["iteration"]) is not None
            and all(isinstance(rec[k], str) for k in ("id", "iteration", "reviewer_family", "interpretation",
                                                      "expected_vs_actual"))
            and all(isinstance(rec[k], list) and all(isinstance(x, str) for x in rec[k]) for k in lists)
            and isinstance(rec["proposals"], list)
            and all(isinstance(x, dict) and set(x) == {"kind", "text"} and x["kind"] in PROPOSAL_KINDS
                    and isinstance(x["text"], str) for x in rec["proposals"]))


def discussion_prompt(commit: str, tree: str, rnd: int, listed: list) -> str:
    return "\n".join([
        f"You are an independent research colleague from another model family, in research discussion round {rnd}. "
        f"This is not a code review. Your working directory is a fresh checkout of the candidate commit {commit} "
        f"(tree {tree}); check it with git rev-parse.",
        "Your inputs are read-only files outside the checkout, each checked against the sha256 shown:",
        *(f"- {path} sha256 {digest}" for path, digest in listed),
        "discussion-procedure.md says how to work, discussion-format.md (section discussion/1) what to return, "
        "request.md what this discussion is about. Image inputs are attached to this prompt as well.",
        "Form your own reading of the raw evidence (metrics, curves, time series, frames, derivations, code) before "
        "you read the lead's draft analysis.",
        "Do not modify any file. Do not request approval for any command.",
        "Your final message is the result: a discussion/1 record as the first ```json block, then free text.",
    ])


def prefill(ns, repo: Path, backend: str, files: dict) -> dict:
    """The review/1 fields the runner can determine from its own arguments and the previous round, so the
    reviewer copies them instead of composing them. prior_findings lists exactly the BLOCKING/MAJOR
    findings still open after the previous round (its unresolved prior findings plus its own serious
    findings), each for the reviewer to give a status. Values the runner cannot know stay out."""
    fixed = {"round": ns.round, "target_commit": ns.commit, "target_tree": ns.tree,
             "author_family": ns.author_family, "reviewer_family": BACKENDS[backend]["family"]}
    if ns.review_id:
        fixed["id"] = ns.review_id
    if ns.extra_round_reason:
        fixed["extra_round_reason"] = ns.extra_round_reason
    elif ns.round <= 2:
        fixed["extra_round_reason"] = None
    rules_sha, _ = rc.review_rules_at(repo, ns.commit)
    fixed["project_rules"] = {"path": "REVIEW.md" if rules_sha else None, "sha256": rules_sha}
    assess = []
    if "previous-review.md" in files:
        try:  # the runner checks bytes, not meaning: an unreadable previous review just prefills less
            prev, _ = ca.read_record(files["previous-review.md"], "previous review")
        except (Refused, ValueError):
            prev = None
        prev = prev if isinstance(prev, dict) else {}
        fixed["previous"] = {"review_sha256": ca.sha256(files["previous-review.md"]),
                             "disposition_sha256": ca.sha256(files["previous-disposition.md"])
                             if "previous-disposition.md" in files else None}
        if prev.get("target_commit"):
            fixed["diff_base"] = prev["target_commit"]
        for q in prev.get("prior_findings") or []:
            if isinstance(q, dict) and q.get("status") == "unresolved":
                assess.append({"round": q.get("round"), "id": q.get("id")})
        for f in prev.get("findings") or []:
            if isinstance(f, dict) and f.get("severity") in rc.SERIOUS:
                assess.append({"round": prev.get("round"), "id": f.get("id"), "severity": f.get("severity"),
                               "summary": f.get("scenario")})
    else:
        fixed["previous"] = None
        if ns.diff_base:
            fixed["diff_base"] = ns.diff_base
    return {"schema": "review-prefill/1", "copy_verbatim": fixed, "prior_findings_to_assess": assess,
            "note": "Copy every copy_verbatim field as given. prior_findings must hold exactly one entry "
                    "{round, id, status} per prior_findings_to_assess item (status resolved | unresolved | "
                    "withdrawn) and nothing else; MINOR and NIT findings are never listed."}


def check_previous(files: dict) -> None:
    """Before a later round starts, the records it builds on must already meet the gate's own record rules
    (review_check.validate_review / validate_disposition): a formatting error is fixed in its round, never
    discovered at the final gate. Meaning (chain, targets, findings carried) stays the gate's to decide."""
    if "previous-disposition.md" in files and "previous-review.md" not in files:
        raise Refused("--previous-disposition needs the --previous-review it disposes of")
    if "previous-review.md" not in files:
        return
    try:
        prev, _ = ca.read_record(files["previous-review.md"], "previous review")
        rc.validate_review(prev)
    except (Refused, ValueError, rc.Reject) as e:
        raise Refused(f"the previous review is not a valid review/1 record ({e}); rerun that round "
                      "before building on it") from None
    if "previous-disposition.md" not in files:
        return
    try:
        disp, _ = ca.read_record(files["previous-disposition.md"], "previous disposition")
        rc.validate_disposition(disp, prev)
    except (Refused, ValueError, rc.Reject) as e:
        raise Refused(f"the previous disposition is not valid ({e}); fix it before the next round") from None
    if disp["review_sha256"] != ca.sha256(files["previous-review.md"]):
        raise Refused("the previous disposition's review_sha256 is not the previous review's sha256")


def record_check(data: bytes, pre: dict) -> list:
    """Problems of the published review/1 record against the record rules and the prefill: reported at once
    as record errors, separate from code findings. Never a reason to publish or not; the gate decides."""
    try:
        rec, _ = ca.read_record(data, "review")
        rc.validate_review(rec)
    except (Refused, ValueError, rc.Reject) as e:
        return [f"format: {e}"]
    def differs(k, v):
        got = rec.get(k)
        if isinstance(v, dict) and isinstance(got, dict) and k == "project_rules":  # considered is the reviewer's
            got = {x: got.get(x) for x in v}
        return got != v
    problems = [f"{k}: {rec.get(k)!r} differs from the runner's {v!r}"
                for k, v in pre["copy_verbatim"].items() if differs(k, v)]
    want = sorted((a["round"], a["id"]) for a in pre["prior_findings_to_assess"])
    got = sorted((q["round"], q["id"]) for q in rec["prior_findings"])
    if got != want:
        problems.append(f"prior_findings lists {got}, the open BLOCKING/MAJOR findings are {want}")
    serious = any(f["severity"] in rc.SERIOUS for f in rec["findings"]) or \
        any(q["status"] == "unresolved" for q in rec["prior_findings"])
    if rec["verdict"] == "reject" and not serious:
        problems.append("verdict reject without a BLOCKING or MAJOR finding (new or unresolved): MINOR alone is approve")
    if rec["round"] >= 3 and rec["extra_round_reason"] is None:
        problems.append("a round after the second needs extra_round_reason")
    return problems


def prompt(commit: str, tree: str, rnd: int, listed: list) -> str:
    return "\n".join([
        f"You are the independent reviewer of review round {rnd}. Your working directory is a fresh checkout of "
        f"commit {commit} (tree {tree}); check it with git rev-parse.",
        "Your inputs are read-only files outside the checkout, each checked against the sha256 shown:",
        *(f"- {path} sha256 {digest}" for path, digest in listed),
        "request.md says what to review. review-format.md (review/1) and review-procedure.md (the five passes) say how.",
        "review-prefill.json holds the review/1 fields the runner already determined: copy them verbatim, and give "
        "each listed prior finding a status. Spend your effort on the findings and the verdict.",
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


def set_aside(man: Path) -> str:
    """Move a manifest left without its review (a run stopped between the two links) to a new name; never
    overwrite or delete it. Only a review-run/1 manifest is moved: anything else there is refused."""
    try:
        rec = ca.strict_json(read(man, "the existing manifest").decode("utf-8"))
    except (Refused, UnicodeDecodeError):
        rec = None
    if not isinstance(rec, dict) or rec.get("schema") != "review-run/1":
        raise Refused(f"{man} exists and is not a review-run/1 manifest; nothing is moved")
    while True:
        aside = man.with_name(f"{man.name}.orphan-{os.urandom(4).hex()}")
        try:
            os.link(man, aside)
            break
        except FileExistsError:
            continue
    os.unlink(man)
    return str(aside)


SAFE_PATH = ca.GIT_ENV["PATH"]  # /usr/bin:/bin: the reviewer's whole command search path


def reviewer_env() -> dict:
    """The caller's environment without session links, with PATH fixed to /usr/bin:/bin (the caller's PATH
    never reaches the reviewer, so no empty, relative, caller or candidate entry takes part in its command
    search), and with git neutralized: no global or system config (so no aliases, pagers, diff drivers or
    text-conversion helpers) and no optional index writes."""
    env = {k: v for k, v in os.environ.items() if not SESSION_LINK.fullmatch(k) and not k.startswith("GIT_")}
    env["PATH"] = SAFE_PATH
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0", GIT_PAGER="cat",
               GIT_TERMINAL_PROMPT="0")
    return env


def jsonl(data: bytes):
    for line in data.decode("utf-8", "replace").splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if isinstance(o, dict):
            yield o


# ---------------------------------------------------------------- session log (observational)
# Each backend's CLI keeps its own session log: codex a rollout under $CODEX_HOME/sessions, claude a
# transcript under $CLAUDE_CONFIG_DIR/projects. The runner records where it is, its sha256, the models
# and provider it names and the usage it reports, as observational metadata (D-039 Level C). Nothing
# in it decides publication or the gate: the authoritative review is the invocation's own output
# artifact (DC-R5), and provider-internal context and event order are delegated to the CLI (DC-R3).
LOG_KIND = {"codex": "codex-rollout", "claude": "claude-transcript"}
WORKSPACE = re.compile(r"/.+/review-run-[^/]+/workspace")


def log_home(backend: str) -> Path:
    if backend == "codex":
        return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def find_log(backend: str, session):
    if not session or not SESSION.fullmatch(session):
        return None
    pattern = f"*/*/*/rollout-*{session}.jsonl" if backend == "codex" else f"*/{session}.jsonl"
    found = sorted(log_home(backend).glob(pattern))
    return found[0] if len(found) == 1 else None


# ---------------------------------------------------------------- backends
# command(exe, ws, inputs, result, prompt, session, model) -> (argv, stdin bytes or None)
# observe(events bytes, result path, session) -> observation dict (see run_held())
def codex_command(exe, ws, inputs, result, text, session, model, images=()):
    attach = [a for img in images for a in ("-i", str(img))]
    return [exe, "exec", "-C", str(ws), "-s", "read-only", "--json", "-o", str(result),
            *(["-m", model] if model else []), *attach, *(["--"] if attach else []), text], None


def session_of(events: bytes):
    """The session id from the thread.started event of `codex exec --json`, or None."""
    for ev in jsonl(events):
        if ev.get("type") == "thread.started" and isinstance(ev.get("thread_id"), str):
            return ev["thread_id"]
    return None


def observe_log(obs: dict, backend: str) -> dict:
    """Observational metadata from the session log the CLI keeps for the session, when one is found:
    its path and sha256, the models and provider it names, and (codex) the usage it reports. This whole
    path is Level C (D-039): any exception while locating, reading or parsing the log (no home
    directory, I/O error, odd content, ...) leaves the observation as it was (session_log null) and is
    never a reason to withhold the review. Publication is decided only by the invocation's own output."""
    try:
        found = log_metadata(backend, obs["session_id"], obs["model_provider"])
    except Exception:  # noqa: BLE001 - observational metadata must never be fatal
        found = None
    if found is not None:
        obs.update(found)
    return obs


def log_metadata(backend: str, session, provider):
    """The observational fields from the session's log, or None when there is no single log for it."""
    log = find_log(backend, session)
    if log is None:
        return None
    data = read(log, LOG_KIND[backend])
    found = {"session_log": {"kind": LOG_KIND[backend], "path": str(log), "sha256": ca.sha256(data)}}
    if backend == "codex":
        models = set()
        for o in jsonl(data):
            p = o.get("payload") if isinstance(o.get("payload"), dict) else {}
            if o.get("type") == "session_meta" and isinstance(p.get("model_provider"), str):
                provider = provider or p["model_provider"]
            elif o.get("type") in ("turn_context", "token_usage_record") and isinstance(p.get("model"), str):
                models.add(p["model"])
        found.update(models=sorted(models), model_provider=provider,
                     usage=ur.build("codex-rollout", data, None, None, None))
    return found


def codex_observe(events: bytes, result: Path, session_hint):
    """The codex invocation's own output: the session id from its event stream and the final message it
    wrote to -o (the authoritative review artifact)."""
    obs = {"session_id": session_of(events), "message": read(result, "the reviewer's final message")
           if result.exists() else None, "models": [], "model_provider": None, "session_log": None, "problems": [],
           "usage": ur.build("codex-rollout", None, None, None, "no rollout found for the session")}
    return observe_log(obs, "codex")


def claude_command(exe, ws, inputs, result, text, session, model, images=()):
    git = " ".join(REVIEW_GIT)
    return [exe, "-p", "--output-format", "json", "--session-id", session,
            "--restricted", "--tools", "Read,Grep,Glob,Bash", "--allowedTools", f"Bash({git} *)",
            "--disallowedTools", "Bash(git *)", "Bash(git)",  # raw git, even the forms claude itself deems read-only
            "--permission-mode", "dontAsk", "--strict-mcp-config", "--disable-slash-commands",
            "--append-system-prompt", f"Bash runs only `{git} SUBCOMMAND ...` from the working directory: a "
            "read-only git subset (status, rev-parse, log, show, diff, ls-files, ls-tree, cat-file, blame, "
            "merge-base, rev-list with common read-only options); plain git and other commands are refused. "
            "Use Read, Grep and Glob for files.",
            "--add-dir", str(inputs), *(["--model", model] if model else [])], text.encode("utf-8")  # prompt on stdin


def claude_observe(events: bytes, result: Path, session_hint):
    """The claude invocation's own output (one JSON result object): its session id, which must be the new
    one the runner chose, its result text (the authoritative review artifact) and the models it reports."""
    obs = {"session_id": None, "message": None, "models": [], "model_provider": None, "session_log": None,
           "problems": [], "usage": ur.build("claude-print-json", events, None, None, None)}
    try:
        o = ca.strict_json(events.decode("utf-8"))
    except (Refused, UnicodeDecodeError):
        o = None
    if not isinstance(o, dict):
        obs["problems"].append("the claude output is not one JSON object")
        return obs
    mu = o.get("modelUsage") if isinstance(o.get("modelUsage"), dict) else {}
    providers = sorted({v["provider"] for v in mu.values() if isinstance(v, dict) and isinstance(v.get("provider"), str)})
    obs.update(session_id=o.get("session_id") if isinstance(o.get("session_id"), str) else None,
               model_provider=",".join(providers) or None, models=sorted(k for k in mu if isinstance(k, str)))
    if o.get("type") == "result" and o.get("subtype") == "success" and o.get("is_error") is False \
            and isinstance(o.get("result"), str):
        obs["message"] = o["result"].encode("utf-8")
    if obs["session_id"] != session_hint:
        obs["problems"].append("the claude session is not the new session the runner chose")
        return obs
    return observe_log(obs, "claude")


COMMANDS = {"codex": (codex_command, codex_observe), "claude": (claude_command, claude_observe)}


def remove(root: Path):
    """Best effort; returns the path if anything is left."""
    for d, _, _ in os.walk(root):
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
    shutil.rmtree(root, ignore_errors=True)
    return str(root) if os.path.lexists(root) else None


def resolve_exe(given: str) -> str:
    """The backend executable the lead selected: named by an absolute path (never a command search, never
    the caller's working directory); its realpath, which must be an executable regular file, is what
    runs and what the manifest records. The lead is trusted to name a trusted executable (D-039: the
    runner proves no filesystem relation between it and any repository)."""
    if not os.path.isabs(given):
        raise Refused(f"the reviewer executable must be an absolute path, not {given}")
    exe = os.path.realpath(given)
    if not (os.path.isfile(exe) and os.access(exe, os.X_OK)):
        raise Refused(f"the reviewer executable {exe} is not an executable file")
    return exe


def manifest(ns, backend, exe, files, obs, ws: Path, review: bytes, code, started) -> dict:
    sha = {name: ca.sha256(data) for name, data in files.items()}
    if ns.kind == "discussion":
        inputs = {"request_sha256": sha["request.md"], "format_sha256": sha["discussion-format.md"],
                  "procedure_sha256": sha["discussion-procedure.md"],
                  "previous_round_sha256": sha.get("previous-review.md"),
                  "evidence": [{"name": n, "sha256": s} for n, s in sha.items() if n.startswith("evidence-")]}
    else:
        inputs = {"request_sha256": sha["request.md"], "review_format_sha256": sha["review-format.md"],
                  "review_procedure_sha256": sha["review-procedure.md"],
                  "previous_review_sha256": sha.get("previous-review.md"),
                  "previous_disposition_sha256": sha.get("previous-disposition.md"),
                  "evidence": [{"name": n, "sha256": s} for n, s in sha.items()
                               if n.startswith("evidence-") or n == "review-prefill.json"]}
    head = {"schema": "review-run/1", **({"kind": "discussion"} if ns.kind == "discussion" else {})}
    return {**head, "round": ns.round, "target_commit": ns.commit, "target_tree": ns.tree,
            "author_family": ns.author_family,
            "reviewer": {"backend": backend, **BACKENDS[backend], "executable": exe, "requested_model": ns.model,
                         "session_id": obs["session_id"], "fresh_session": True, "workspace": str(ws),
                         "models": obs["models"],
                         "model_provider": obs["model_provider"], "session_log": obs["session_log"]},
            "inputs": inputs,
            "review_sha256": ca.sha256(review), "exit_code": code, "started_at": started, "finished_at": ca.now()}


def hold(out: Path):
    """An exclusive kernel advisory lock (flock) on <out>.lock: one publisher per --out at a time. The
    kernel drops it when the process exits however it ends, so a stopped run never blocks a later one;
    the file is removed while still held, and a lock on a file that is no longer <out>.lock is retried."""
    path = out.with_name(out.name + ".lock")
    while True:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, 0o600)
        if not stat.S_ISREG(os.fstat(fd).st_mode):  # never waits on, nor locks, a FIFO or device there
            os.close(fd)
            raise Refused(f"{path} is not a regular file")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            raise Refused(f"another review_run.py is publishing to {out}") from None
        try:
            st = os.stat(path, follow_symlinks=False)
            current = (st.st_dev, st.st_ino) == (os.fstat(fd).st_dev, os.fstat(fd).st_ino)
        except FileNotFoundError:
            current = False
        if current:
            return fd, path
        os.close(fd)


def let_go(lock) -> None:
    fd, path = lock
    with contextlib.suppress(OSError):
        os.unlink(path)
    os.close(fd)


SIDECARS = (".run.json", ".lock")  # <--out>.run.json, <--out>.lock: names no --out may take


def run(ns) -> int:
    out = Path(os.path.abspath(ns.out))
    try:
        if out.name.endswith(SIDECARS) or ".run.json.orphan-" in out.name:
            raise Refused(f"--out may not end in {' or '.join(SIDECARS)} or name a set-aside manifest: "
                          "those names belong to another --out's manifest and lock")
        ca.real_dir(out.parent, "--out directory")
        lock = hold(out)
    except (Refused, OSError) as e:
        print(json.dumps({"refused": str(e)}), file=sys.stderr)
        return 2
    try:
        return run_held(ns)
    finally:
        let_go(lock)


def run_held(ns) -> int:
    """run() while holding the --out lock: nothing else publishes to --out or its manifest meanwhile."""
    started = ca.now()
    repo, out = Path(os.path.abspath(ns.repo)), Path(os.path.abspath(ns.out))
    man = manifest_path(out)
    backend = ns.backend or "codex"
    try:
        named = [(b, v) for b, v in (("codex", ns.codex), ("claude", ns.claude), (backend, ns.exe)) if v is not None]
        if len(named) != 1 or (ns.backend is not None and named[0][0] != ns.backend):
            raise Refused("name the reviewer executable once, by absolute path: --codex PATH, --claude PATH, "
                          "or --backend B --exe PATH (and --backend must agree with it)")
        backend, given_exe = named[0]
        if ns.round < 1:
            raise Refused("--round must be 1 or more")
        if not 1 <= ns.timeout <= MAX_TIMEOUT_S:
            raise Refused(f"--timeout must be 1..{MAX_TIMEOUT_S} seconds")
        if not FAMILY.fullmatch(ns.author_family) or ns.author_family == "unknown":
            raise Refused("--author-family must be a known lowercase family label (claude, gpt, ...)")
        if ns.author_family == BACKENDS[backend]["family"]:
            raise Refused(f"--backend {backend} is of the author's family {ns.author_family}; "
                          "the reviewer must be of a different family")
        if os.path.lexists(out):
            raise Refused(f"{out} exists; a review result is written once")
        ca.real_dir(out.parent, "--out directory")
        check_identity(repo, ns.commit, ns.tree)
        check_links(repo, ns.commit)
        if ns.kind == "discussion":
            if ns.round not in (1, 2):
                raise Refused("a discussion has round 1 or 2 (D-042)")
            if ns.previous_disposition:
                raise Refused("a discussion has no disposition; give the earlier round with --previous-review")
            files = {"request.md": read(ns.request, "--request"),
                     "discussion-format.md": read(HARNESS / "schemas" / "README.md", "discussion format"),
                     "discussion-procedure.md": read(HARNESS / "skills" / "research-discussion" / "PARTNER.md",
                                                     "discussion procedure")}
        else:
            files = {"request.md": read(ns.request, "--request"),
                     "review-format.md": read(HARNESS / "schemas" / "README.md", "review format"),
                     "review-procedure.md": read(HARNESS / "skills" / "cross-model-review" / "SKILL.md",
                                                 "review procedure")}
        if ns.previous_review:
            files.update(given("previous-review.md", ns.previous_review, "--previous-review"))
        if ns.previous_disposition:
            files.update(given("previous-disposition.md", ns.previous_disposition, "--previous-disposition"))
        for n, pair in enumerate(ns.evidence or [], 1):
            files.update(given(f"evidence-{n}-{Path(pair[0]).name}", pair, f"--evidence {n}"))
        if ns.evidence_dir:
            files.update(evidence_dir(ns.evidence_dir, len(ns.evidence or []) + 1))
        pre = None
        if ns.kind == "review":
            check_previous(files)
            pre = prefill(ns, repo, backend, files)
            files["review-prefill.json"] = (json.dumps(pre, indent=2) + "\n").encode()
        exe = resolve_exe(given_exe)
        orphan = set_aside(man) if os.path.lexists(man) else None  # a stopped run's: no publisher holds the lock
        root = Path(tempfile.mkdtemp(prefix="review-run-"))
    except (Refused, OSError) as e:
        print(json.dumps({"refused": str(e)}), file=sys.stderr)
        return 2

    command, observe = COMMANDS[backend]
    ws, inputs, events, result = root / "workspace", root / "inputs", root / "events.jsonl", root / "result.md"
    code = error = None
    checked = None
    obs = {"session_id": None, "session_log": None, "models": [], "problems": []}
    usage = ur.build("none", None, None, None, None)
    published = False
    try:
        materialize(repo, ns.commit, ns.tree, ws)
        inputs.mkdir(mode=0o700)
        for name, data in files.items():
            (inputs / name).write_bytes(data)
            (inputs / name).chmod(0o400)
        inputs.chmod(0o500)
        listed = [(str(inputs / name), ca.sha256(data)) for name, data in files.items()]
        session = str(uuid.uuid4())  # the claude backend's new session; codex reports its own
        discussion = ns.kind == "discussion"
        text = (discussion_prompt if discussion else prompt)(ns.commit, ns.tree, ns.round, listed)
        images = [inputs / n for n in files if discussion and n.startswith("evidence-")
                  and n.lower().endswith(IMAGE_SUFFIXES)]
        cmd, stdin = command(exe, ws, inputs, result, text, session, ns.model, images)
        launched = time.monotonic()
        with open(events, "xb") as ev:
            try:
                code = subprocess.run(cmd, cwd=ws, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL,
                                      stdout=ev, stderr=subprocess.DEVNULL, env=reviewer_env(),
                                      timeout=ns.timeout, check=False).returncode
            except subprocess.TimeoutExpired:
                error = "timeout"
        if error is None and time.monotonic() - launched > ns.timeout:
            error = "timeout"  # its exit was seen only after the deadline; nothing was killed
        obs = observe(events.read_bytes(), result, session)
        usage = obs["usage"]
        if not obs["session_id"]:
            obs["problems"].append("no session id was observed")
        if code == 0 and error is None:
            data = obs["message"] or b""
            if discussion and not is_discussion(data, ns.commit, ns.tree, ns.round):
                error = ("the final message is missing or does not start with a discussion/1 record for this "
                         "commit and tree")
            elif not discussion and not is_review(data):
                error = "the reviewer's final message is missing or does not start with a review/1 record"
            elif obs["problems"]:
                error = "the reviewer invocation is not the fresh session the runner started: " + "; ".join(obs["problems"])
            else:
                rec = (json.dumps(manifest(ns, backend, exe, files, obs, ws, data, code, started), indent=2) + "\n").encode()
                try:
                    publish(rec, man)
                    publish(data, out)
                except BaseException:
                    with contextlib.suppress(OSError, Refused):  # a manifest holding our bytes (session id, times)
                        ours = read(man, "manifest") == rec    # is ours; keep it only beside our own review
                        if ours and not (os.path.lexists(out) and read(out, "--out") == data):
                            os.unlink(man)
                    raise
                published = True
                if pre is not None:
                    checked = record_check(data, pre)
        elif error is None:
            error = f"the reviewer exited with {code}"
    except (Refused, OSError) as e:
        error = str(e)
    finally:
        left = remove(root)
    print(json.dumps({"commit": ns.commit, "tree": ns.tree, "round": ns.round, "backend": backend,
                      "exit_code": code, "error": error,
                      "result": str(out) if published else None, "manifest": str(man) if published else None,
                      "inputs": {name: ca.sha256(data) for name, data in files.items()},
                      "session_id": obs["session_id"], "session_log": obs["session_log"], "models": obs["models"],
                      "problems": obs["problems"], "orphan_manifest_set_aside": orphan,
                      "record_check": None if checked is None else {"ok": not checked, "record_errors": checked},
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
    r.add_argument("--author-family", required=True)
    r.add_argument("--backend", choices=sorted(BACKENDS))
    r.add_argument("--exe")
    r.add_argument("--codex", help="absolute path of the codex executable (the native binary)")
    r.add_argument("--claude", help="absolute path of the claude executable")
    r.add_argument("--model")
    r.add_argument("--round", type=int, default=1)
    r.add_argument("--previous-review", nargs=2, metavar=("FILE", "SHA256"))
    r.add_argument("--previous-disposition", nargs=2, metavar=("FILE", "SHA256"))
    r.add_argument("--evidence", nargs=2, action="append", metavar=("FILE", "SHA256"))
    r.add_argument("--timeout", type=int, default=1800)
    r.add_argument("--kind", choices=["review", "discussion"], default="review")
    r.add_argument("--evidence-dir")
    r.add_argument("--review-id", help="the review/1 id (prefilled for the reviewer)")
    r.add_argument("--diff-base", help="round 1: the change base (prefilled); later rounds use the previous target")
    r.add_argument("--extra-round-reason", help="round 3 and later: the recorded reason (prefilled)")
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
