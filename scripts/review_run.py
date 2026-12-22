#!/usr/bin/python3 -IS
"""Run one review round: a fresh reviewer process on a fresh copy of the exact candidate (D-037, D-038).

  review_run.py run --repo DIR --commit OID --tree OID --request FILE --out FILE --author-family LABEL
                    (--codex PATH | --claude PATH | [--backend B] --exe PATH) [--model NAME] [--round N]
                    [--previous-review FILE SHA256] [--previous-disposition FILE SHA256]
                    [--evidence FILE SHA256]... [--timeout S]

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
  refuses their helper-starting forms). No OS sandbox: what the reviewer can run is bounded by the
  tool set and these rules, not by the kernel.
The codex reviewer's commands are bounded by its OS sandbox (read-only, no network) instead. Every
reviewer process starts without global or system git config and without optional git locks.
--author-family names the author's family; a backend of the same family refuses the run.
The backend executable is named explicitly, once, by an absolute path: --codex PATH (the native
codex binary, not its node launcher), --claude PATH, or --backend B --exe PATH. There is no command
search: its realpath, which must be an executable regular file outside the source repository, is
what runs (exec'd directly) and what the manifest records. The reviewer's PATH is /usr/bin:/bin.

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

Only when the reviewer exits 0 within --timeout (elapsed time), its final message is UTF-8 and
starts with a ```json block holding a review/1 object, and the session log the backend's CLI wrote
(codex: the rollout under $CODEX_HOME/sessions; claude: the transcript under
$CLAUDE_CONFIG_DIR/projects, for the session id the runner chose; the one log the CLI keeps for
it) shows a new session (only that session, in this run's workspace, started after the launch,
exactly one user turn besides the codex CLI's own context records before it, and that turn is the
runner's prompt exactly: one text unit, no prefix, suffix or second block, only trailing newlines
ignored; the result answers it: one completed turn (codex: the turn the prompt opened), nothing said
after the result) that used models of the backend's family, the prompt naming the commit, tree,
round and every input with its sha256, is anything published: first the review-run/1 manifest
at --out.run.json, then the review at --out, each by one create-only link; --out must not exist.
The manifest binds the target commit and tree, the backend, provider, family, workspace, session
id, models and session log (path and sha256), the sha256 of the request, review format and
procedure, previous review and disposition and evidence, and of the published review;
review_check.py re-reads the session log and rebuilds that prompt from the manifest, so every
input digest the manifest names is one the reviewer was given. Every other ending (non-zero exit, timeout, a missing or
malformed message, an unattested session, an error of this tool, an interrupt before the link)
publishes no review. One run publishes to an --out at a time: the run holds an exclusive kernel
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
import datetime as _dt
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
import usage_record as ur  # noqa: E402

OID = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
FAMILY = re.compile(r"[a-z0-9][a-z0-9._-]*")
SESSION = re.compile(r"[0-9a-f-]{36}")
MAX_LINK_HOPS = 40  # as Linux's path lookup
MAX_TIMEOUT_S = 86400
HARNESS = Path(__file__).resolve().parent.parent
Refused = ca.Reject

# The backend fixes provider and family; a model the backend reports must belong to that family.
BACKENDS = {"codex": {"provider": "openai", "family": "gpt"},
            "claude": {"provider": "anthropic", "family": "claude"}}
MODEL_FAMILY = {"gpt": re.compile(r"(gpt|o[0-9])[a-z0-9._-]*"),
                "claude": re.compile(r"([a-z0-9._-]*[./:])?claude-[a-z0-9._:@\[\]-]+")}
# The claude reviewer has no OS sandbox: besides Read, Grep and Glob it may run review_git.py, a fixed
# read-only git subset that starts no process but git. Raw git is denied outright; permission mode dontAsk
# refuses every other command except the read-only ones claude code itself allows (cat, head, ...).
REVIEW_GIT = (sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve().parent / "review_git.py"))
# Variables that tie a child process to the calling agent's session.
SESSION_LINK = re.compile(r"CLAUDECODE|CLAUDE_PID|CLAUDE_CODE_(SESSION|CHILD|MESSAGING)[A-Z_]*")


def manifest_path(out: Path) -> Path:
    return out.with_name(out.name + ".run.json")


def model_family_ok(family: str, model: str) -> bool:
    rx = MODEL_FAMILY.get(family)
    return bool(rx and isinstance(model, str) and rx.fullmatch(model))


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


def stamp(s):
    try:
        t = _dt.datetime.fromisoformat(s) if isinstance(s, str) else None
    except ValueError:
        return None
    return t if t is not None and t.tzinfo is not None else None


# ---------------------------------------------------------------- session evidence
# Each backend's CLI writes its own session log outside the reviewer's workspace: codex a rollout under
# $CODEX_HOME/sessions, claude a transcript under $CLAUDE_CONFIG_DIR/projects. The runner judges a
# session by it before publishing, and review_check.py judges it again from the same file.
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


def expected_prompt(m: dict) -> str:
    """The prompt review_run.py gave the reviewer whose review-run/1 manifest is m: its commit, tree,
    round, and every input it was given, by path and sha256 (the inputs directory beside the workspace)."""
    i = m["inputs"]
    inputs = Path(m["reviewer"]["workspace"]).parent / "inputs"
    listed = [("request.md", i["request_sha256"]), ("review-format.md", i["review_format_sha256"]),
              ("review-procedure.md", i["review_procedure_sha256"]),
              *([("previous-review.md", i["previous_review_sha256"])] if i["previous_review_sha256"] else []),
              *([("previous-disposition.md", i["previous_disposition_sha256"])] if i["previous_disposition_sha256"] else []),
              *((e["name"], e["sha256"]) for e in i["evidence"])]
    return prompt(m["target_commit"], m["target_tree"], m["round"], [(str(inputs / n), d) for n, d in listed])


def turn_text(backend: str, o: dict):
    """The text of a user turn that is exactly one text unit (codex: one input_text block; claude: a string,
    or one text block), else None: a turn with a second block, an image or anything else is not one text."""
    if backend == "codex":
        c = (o.get("payload") or {}).get("content") if isinstance(o.get("payload"), dict) else None
        ok = isinstance(c, list) and len(c) == 1 and isinstance(c[0], dict) and set(c[0]) == {"type", "text"} \
            and c[0]["type"] == "input_text"
        return c[0]["text"] if ok and isinstance(c[0]["text"], str) else None
    c = o.get("message", {}).get("content") if isinstance(o.get("message"), dict) else None
    if isinstance(c, str):
        return c
    ok = isinstance(c, list) and len(c) == 1 and isinstance(c[0], dict) and set(c[0]) == {"type", "text"} \
        and c[0]["type"] == "text"
    return c[0]["text"] if ok and isinstance(c[0]["text"], str) else None


CODEX_CONTEXT = ("# AGENTS.md instructions for {workspace}\n", "<environment_context>")


def cli_context(backend: str, o: dict, workspace: str) -> bool:
    """A user record the codex CLI writes itself before the prompt: the workspace's AGENTS.md and the
    environment context, each block an input_text with that exact opening. Claude writes none."""
    p = o.get("payload") if isinstance(o.get("payload"), dict) else {}
    c = p.get("content")
    heads = tuple(h.format(workspace=workspace) for h in CODEX_CONTEXT)
    return backend == "codex" and isinstance(c, list) and bool(c) and all(
        isinstance(b, dict) and b.get("type") == "input_text" and isinstance(b.get("text"), str)
        and b["text"].startswith(heads) for b in c)


def user_turn(backend: str, o: dict) -> bool:
    """Whether one session-log record is a user turn of any form (a prompt, not a tool result)."""
    if backend == "codex":
        p = o.get("payload") if isinstance(o.get("payload"), dict) else {}
        return o.get("type") == "response_item" and p.get("type") == "message" and p.get("role") == "user"
    m = o.get("message")
    if o.get("type") != "user" or o.get("isMeta") or not isinstance(m, dict):
        return False
    c = m.get("content")
    return not (isinstance(c, list) and c and all(isinstance(b, dict) and b.get("type") == "tool_result" for b in c))


def session_evidence(backend: str, data: bytes, session: str, workspace: str, review: bytes, since,
                     prompt_text: str) -> dict:
    """What the session log shows: {"problems": [...], "models": [...], "provider": str or None}. A new
    session of this run names only this session, ran in this run's workspace, started at or after
    `since`, and holds exactly one user turn besides the codex CLI's own context records (which come
    before it): one text unit equal to prompt_text (which names every input and its sha256; only trailing
    newlines are ignored), with no prefix, suffix or second block. Its last agent message is the review,
    given in answer to that turn; for codex the one completed turn is the turn the prompt opened."""
    problems, models, last, provider, started = [], set(), None, None, None
    records = list(jsonl(data))
    context = [n for n, o in enumerate(records) if user_turn(backend, o) and cli_context(backend, o, workspace)]
    prompts = [n for n, o in enumerate(records) if user_turn(backend, o) and n not in context]
    if len(prompts) != 1:
        problems.append(f"the session holds {len(prompts)} user turns besides the CLI's own context, not one "
                        "(the reviewer prompt alone)")
    else:
        text = turn_text(backend, records[prompts[0]])
        if text is None:
            problems.append("the reviewer's user turn holds more than the prompt (a second block or non-text content)")
        elif text.rstrip("\n") != prompt_text.rstrip("\n"):
            problems.append("the reviewer's user turn is not exactly the runner's prompt: the session was not given "
                            "the inputs the manifest names")
    asked = prompts[0] if prompts else len(records)
    if any(n > asked for n in context):
        problems.append("a user turn follows the reviewer prompt")
    answered = -1  # the record holding the result; it must come after the prompt, and nothing the agent says after it
    if backend == "codex":
        metas, completed, spoke, opened = [], [], -1, []
        for n, o in enumerate(records):
            p = o.get("payload") if isinstance(o.get("payload"), dict) else {}
            if o.get("type") == "session_meta":
                metas.append(p)
            elif o.get("type") in ("turn_context", "token_usage_record") and isinstance(p.get("model"), str):
                models.add(p["model"])
            elif o.get("type") == "event_msg" and p.get("type") == "task_started":
                opened.append((n, p.get("turn_id")))
            elif o.get("type") == "event_msg" and p.get("type") == "task_complete":
                completed.append((n, p.get("turn_id")))
                last = p.get("last_agent_message")
            elif o.get("type") == "response_item" and p.get("type") == "message" and p.get("role") == "assistant":
                spoke = n
        if len(completed) != 1:
            problems.append(f"the rollout holds {len(completed)} completed turns, not one")
        answered = completed[-1][0] if completed else -1
        if len(opened) != 1 or not completed or not isinstance(opened[0][1], str) \
                or completed[-1][1] != opened[0][1] or not opened[0][0] < asked:
            problems.append("the completed turn is not the one the reviewer prompt opened")
        if spoke > answered:
            problems.append("the agent spoke after the result")
        if len(metas) != 1:
            problems.append(f"the rollout holds {len(metas)} session_meta records, not one")
        else:
            m = metas[0]
            provider = m.get("model_provider") if isinstance(m.get("model_provider"), str) else None
            started = stamp(m.get("timestamp"))
            if m.get("id") != session:
                problems.append("the rollout's session_meta names another session")
            if m.get("cwd") != workspace:
                problems.append("the session did not start in the fresh workspace")
    else:
        ids, cwds, texts = set(), set(), []
        for n, o in enumerate(records):
            if "sessionId" in o:
                ids.add(o["sessionId"])
            if "cwd" in o:
                cwds.add(o["cwd"])
            t = stamp(o.get("timestamp"))
            if t is not None and (started is None or t < started):
                started = t
            m = o.get("message")
            if o.get("type") == "assistant" and isinstance(m, dict):
                if isinstance(m.get("model"), str) and m["model"] != "<synthetic>":
                    models.add(m["model"])
                if isinstance(m.get("content"), list):
                    texts += [(n, b["text"]) for b in m["content"]
                              if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]
        answered, last = texts[-1] if texts else (-1, None)
        if ids != {session}:
            problems.append("the transcript holds records of another session")
        if cwds != {workspace}:
            problems.append("the session did not run in the fresh workspace")
    if prompts and answered < asked:
        problems.append("the result does not answer the reviewer prompt (it comes before it)")
    if started is None or (since is not None and started < since - _dt.timedelta(seconds=1)):
        problems.append("the session started before this run (not a new session)")
    if not isinstance(last, str) or last.encode("utf-8").rstrip(b"\n") != review.rstrip(b"\n"):
        problems.append("the result is not the session's last agent message")
    return {"problems": problems, "models": sorted(models), "provider": provider}


# ---------------------------------------------------------------- backends
# command(exe, ws, inputs, result, prompt, session, model) -> (argv, stdin bytes or None)
# observe(events bytes, result path, ws, launched_at, session) -> observation dict (see run())
def codex_command(exe, ws, inputs, result, text, session, model):
    return [exe, "exec", "-C", str(ws), "-s", "read-only", "--json", "-o", str(result),
            *(["-m", model] if model else []), text], None


def session_of(events: bytes):
    """The session id from the thread.started event of `codex exec --json`, or None."""
    for ev in jsonl(events):
        if ev.get("type") == "thread.started" and isinstance(ev.get("thread_id"), str):
            return ev["thread_id"]
    return None


def observe_log(obs: dict, backend: str, ws: Path, launched_at, text: str) -> dict:
    log = find_log(backend, obs["session_id"])
    if log is None:
        obs["problems"].append(f"no single {LOG_KIND[backend]} for the session")
        return obs
    data = read(log, LOG_KIND[backend])
    obs["session_log"] = {"kind": LOG_KIND[backend], "path": str(log), "sha256": ca.sha256(data)}
    ev = session_evidence(backend, data, obs["session_id"], str(ws), obs["message"] or b"", launched_at, text)
    obs["problems"] += ev["problems"]
    obs["models"] = ev["models"]
    obs["model_provider"] = obs["model_provider"] or ev["provider"]
    if backend == "codex":
        obs["usage"] = ur.build("codex-rollout", data, None, None, None)
    return obs


def codex_observe(events: bytes, result: Path, ws: Path, launched_at, session_hint, text):
    obs = {"session_id": session_of(events), "message": read(result, "the reviewer's final message")
           if result.exists() else None, "models": [], "model_provider": None, "session_log": None, "problems": [],
           "usage": ur.build("codex-rollout", None, None, None, "no rollout found for the session")}
    return observe_log(obs, "codex", ws, launched_at, text)


def claude_command(exe, ws, inputs, result, text, session, model):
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


def claude_observe(events: bytes, result: Path, ws: Path, launched_at, session_hint, text):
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
               model_provider=",".join(providers) or None)
    if o.get("type") == "result" and o.get("subtype") == "success" and o.get("is_error") is False \
            and isinstance(o.get("result"), str):
        obs["message"] = o["result"].encode("utf-8")
    if obs["session_id"] != session_hint:
        obs["problems"].append("the claude session is not the new session the runner chose")
        return obs
    return observe_log(obs, "claude", ws, launched_at, text)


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


def resolve_exe(given: str, repo: Path) -> str:
    """The backend executable's canonical identity: the caller names it by an absolute path (never a
    command search, never the caller's working directory); its realpath, which must be an executable
    regular file outside the source repository, is what runs and what the manifest records."""
    if not os.path.isabs(given):
        raise Refused(f"the reviewer executable must be an absolute path, not {given}")
    exe = os.path.realpath(given)
    if not (os.path.isfile(exe) and os.access(exe, os.X_OK)):
        raise Refused(f"the reviewer executable {exe} is not an executable file")
    r = os.path.realpath(repo)
    if exe.startswith(r + os.sep):
        raise Refused(f"the reviewer executable {exe} is inside the source repository {r}")
    return exe


def manifest(ns, backend, exe, files, obs, ws: Path, review: bytes, code, started) -> dict:
    sha = {name: ca.sha256(data) for name, data in files.items()}
    return {"schema": "review-run/1", "round": ns.round, "target_commit": ns.commit, "target_tree": ns.tree,
            "author_family": ns.author_family,
            "reviewer": {"backend": backend, **BACKENDS[backend], "executable": exe, "requested_model": ns.model,
                         "session_id": obs["session_id"], "fresh_session": True, "workspace": str(ws),
                         "models": obs["models"],
                         "model_provider": obs["model_provider"], "session_log": obs["session_log"]},
            "inputs": {"request_sha256": sha["request.md"], "review_format_sha256": sha["review-format.md"],
                       "review_procedure_sha256": sha["review-procedure.md"],
                       "previous_review_sha256": sha.get("previous-review.md"),
                       "previous_disposition_sha256": sha.get("previous-disposition.md"),
                       "evidence": [{"name": n, "sha256": s} for n, s in sha.items() if n.startswith("evidence-")]},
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
        files = {"request.md": read(ns.request, "--request"),
                 "review-format.md": read(HARNESS / "schemas" / "README.md", "review format"),
                 "review-procedure.md": read(HARNESS / "skills" / "cross-model-review" / "SKILL.md", "review procedure")}
        if ns.previous_review:
            files.update(given("previous-review.md", ns.previous_review, "--previous-review"))
        if ns.previous_disposition:
            files.update(given("previous-disposition.md", ns.previous_disposition, "--previous-disposition"))
        for n, pair in enumerate(ns.evidence or [], 1):
            files.update(given(f"evidence-{n}-{Path(pair[0]).name}", pair, f"--evidence {n}"))
        exe = resolve_exe(given_exe, repo)
        orphan = set_aside(man) if os.path.lexists(man) else None  # a stopped run's: no publisher holds the lock
        root = Path(tempfile.mkdtemp(prefix="review-run-"))
    except (Refused, OSError) as e:
        print(json.dumps({"refused": str(e)}), file=sys.stderr)
        return 2

    command, observe = COMMANDS[backend]
    ws, inputs, events, result = root / "workspace", root / "inputs", root / "events.jsonl", root / "result.md"
    code = error = None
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
        text = prompt(ns.commit, ns.tree, ns.round, listed)
        cmd, stdin = command(exe, ws, inputs, result, text, session, ns.model)
        launched_at = _dt.datetime.now(_dt.timezone.utc)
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
        obs = observe(events.read_bytes(), result, ws, launched_at, session, text)
        usage = obs["usage"]
        bad = [m for m in obs["models"] if not model_family_ok(BACKENDS[backend]["family"], m)]
        if not obs["models"]:
            obs["problems"].append("the session reports no model")
        if bad:
            obs["problems"].append(f"the session used models outside the {BACKENDS[backend]['family']} family: "
                                   + ", ".join(bad))
        if not obs["session_id"]:
            obs["problems"].append("no session id was observed")
        if code == 0 and error is None:
            data = obs["message"] or b""
            if not is_review(data):
                error = "the reviewer's final message is missing or does not start with a review/1 record"
            elif obs["problems"]:
                error = "the reviewer session is not attested: " + "; ".join(obs["problems"])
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
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
