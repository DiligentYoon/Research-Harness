"""review_run.py: one review round = one fresh reviewer process on a fresh copy of the candidate (D-037).

Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import channel_accept as ca  # noqa: E402
import review_check as rc  # noqa: E402
import review_run as rr  # noqa: E402

from test_channel_accept import TEST_ROOT, sh  # noqa: E402

# A stand-in for the codex CLI. It records its argv, its working directory, every file it can see
# there (except .git), the input copies beside the workspace with whether they are writable, the
# workspace's git refs and the session-linking variables it inherited; prints a session event with a
# new session id; writes the session's rollout to $CODEX_HOME as codex does (session_meta, turn
# context, usage, last agent message); then ends as FAKE_MODE says:
# ok (exit 0 with a review/1 message), fail (exit 1 with a message), sleep (hangs), missing (exit 0,
# no message), malformed (exit 0, a message that is not review/1), badutf8 (exit 0, a review/1 block
# followed by bytes that are not UTF-8); and, all exiting 0 with a review/1 message, the provenance
# failures norollout (no rollout), resumed (the session started a day earlier), elsewhere (another
# working directory), lastmsg (the rollout's last message is not the result), wrongmodel (a model of
# another family), twometa (two session_meta records), userturn (another user turn after the prompt),
# otherturn (the completed turn is not the one the prompt opened). FAKE_REVIEW names a file whose text is the message.
FAKE_CODEX = """#!/usr/bin/python3 -IS
import datetime, json, os, subprocess, sys, time, uuid
a = sys.argv[1:]
files = sorted(os.path.relpath(os.path.join(d, n)) for d, ds, ns in os.walk(".") for n in ns
               if not os.path.relpath(d).startswith(".git"))
inp = os.path.join(os.path.dirname(os.getcwd()), "inputs")
inputs = {n: [open(os.path.join(inp, n)).read(), os.access(os.path.join(inp, n), os.W_OK)] for n in os.listdir(inp)}
refs = subprocess.run(["git", "for-each-ref", "--format=%(refname)"], capture_output=True, text=True).stdout.split()
env = sorted(k for k in os.environ if k.startswith("CLAUDE"))
gitenv = {k: v for k, v in os.environ.items() if k.startswith("GIT_")}
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps({"argv": a, "cwd": os.getcwd(), "files": files, "inputs": inputs, "refs": refs, "env": env,
                        "git": gitenv}) + "\\n")
session = str(uuid.uuid4())
print(json.dumps({"type": "thread.started", "thread_id": session}), flush=True)
mode, out = os.environ.get("FAKE_MODE", "ok"), a[a.index("-o") + 1]
review = open(os.environ["FAKE_REVIEW"]).read() if os.environ.get("FAKE_REVIEW") else '```json\\n{"schema": "review/1"}\\n```\\nfree text\\n'
msg = None
if mode == "sleep":
    time.sleep(60)
if mode == "hold":  # keep publishing to --out open until the test releases it
    deadline = time.monotonic() + 30
    while not os.path.exists(os.environ["FAKE_RELEASE"]) and time.monotonic() < deadline:
        time.sleep(0.02)
if mode not in ("sleep", "missing", "malformed", "badutf8"):
    open(out, "w").write(review)
    msg = review
if mode == "malformed":
    open(out, "w").write("I looked and it is fine.\\n")
if mode == "badutf8":
    open(out, "wb").write(b'```json\\n{"schema": "review/1"}\\n```\\n\\xff\\xfe\\n')
if mode != "norollout":
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1 if mode == "resumed" else 0)
    stamp = t.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    model = "llama-3-70b" if mode == "wrongmodel" else "gpt-6.2-sol"
    meta = {"timestamp": stamp, "type": "session_meta", "payload": {"id": session, "timestamp": stamp,
            "cwd": "/elsewhere" if mode == "elsewhere" else os.getcwd(), "originator": "codex_exec",
            "model_provider": "openai"}}
    user = lambda text: {"timestamp": stamp, "type": "response_item", "payload": {"type": "message", "role": "user",
                         "content": [{"type": "input_text", "text": text}]}}
    given = {"otherprompt": a[-1].replace("sha256 ", "sha256 0", 1)[:-1], "twoprompts": a[-1]}.get(mode)
    turn = "01a00000-0000-7000-8000-000000000001"
    recs = [meta, {"timestamp": stamp, "type": "event_msg", "payload": {"type": "task_started", "turn_id": turn}},
            user("# AGENTS.md instructions for " + os.getcwd() + "\\n\\n<INSTRUCTIONS>\\ntracked instructions\\n</INSTRUCTIONS>"), user(given if mode == "otherprompt" else a[-1]),
            *([user(given)] if mode == "twoprompts" else []), *([user("and also this")] if mode == "userturn" else []),
            {"timestamp": stamp, "type": "turn_context", "payload": {"model": model}},
            {"timestamp": stamp, "type": "token_usage_record", "payload": {"response_id": "resp_1", "model": model,
             "usage": {"input_tokens": 10, "cached_input_tokens": 4, "output_tokens": 3, "total_tokens": 13}}},
            {"timestamp": stamp, "type": "event_msg", "payload": {"type": "task_complete",
             "turn_id": turn[:-1] + "2" if mode == "otherturn" else turn,
             "last_agent_message": "a different message" if mode == "lastmsg" else msg}}]
    if mode == "twometa":
        recs.append(meta)
    if mode == "laterturn":
        recs.append({"timestamp": stamp, "type": "response_item", "payload": {"type": "message", "role": "assistant",
                     "content": [{"type": "output_text", "text": "one more thing"}]}})
    d = os.path.join(os.environ["CODEX_HOME"], "sessions", t.strftime("%Y"), t.strftime("%m"), t.strftime("%d"))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "rollout-" + t.strftime("%Y-%m-%dT%H-%M-%S") + "-" + session + ".jsonl"), "w") as f:
        f.write("".join(json.dumps(r) + "\\n" for r in recs))
sys.exit(1 if mode == "fail" else 0)
"""

# A stand-in for `claude -p --output-format json`: records argv, working directory, the files it can
# see, the inputs, the prompt read from stdin and the variables it inherited; writes its transcript
# under $CLAUDE_CONFIG_DIR/projects as claude does; prints one result object for the session id it was
# given, ending as FAKE_MODE says: ok, fail (exit 1), othersession (reports another session id),
# wrongmodel (a model of another family), error (is_error), nojson (output that is not JSON), sleep
# (hangs), notranscript (writes none), lastmsg (the transcript's last text is not the result),
# resumed (the transcript starts a day earlier), elsewhere (another working directory), userturn (another
# user turn between the prompt and the result), before (a user turn before the prompt), toolturn (a tool
# use and its result between them, as a real review has).
FAKE_CLAUDE = """#!/usr/bin/python3 -IS
import datetime, json, os, sys, time
a = sys.argv[1:]
prompt = sys.stdin.read()
files = sorted(os.path.relpath(os.path.join(d, n)) for d, ds, ns in os.walk(".") for n in ns
               if not os.path.relpath(d).startswith(".git"))
inp = a[a.index("--add-dir") + 1]
inputs = {n: [open(os.path.join(inp, n)).read(), os.access(os.path.join(inp, n), os.W_OK)] for n in os.listdir(inp)}
env = sorted(k for k in os.environ if k.startswith("CLAUDE"))
gitenv = {k: v for k, v in os.environ.items() if k.startswith("GIT_")}
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps({"argv": a, "cwd": os.getcwd(), "files": files, "inputs": inputs, "prompt": prompt, "env": env,
                        "git": gitenv}) + "\\n")
mode = os.environ.get("FAKE_MODE", "ok")
if mode == "sleep":
    time.sleep(60)
if mode == "nojson":
    print("not json")
    sys.exit(0)
review = open(os.environ["FAKE_REVIEW"]).read() if os.environ.get("FAKE_REVIEW") else '```json\\n{"schema": "review/1"}\\n```\\nfree text\\n'
sid = a[a.index("--session-id") + 1]
model = "gpt-5" if mode == "wrongmodel" else "claude-opus-5-5"
if mode != "notranscript":
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1 if mode == "resumed" else 0)
    stamp = t.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    cwd = "/elsewhere" if mode == "elsewhere" else os.getcwd()
    d = os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "projects", "".join(c if c.isalnum() else "-" for c in os.getcwd()))
    os.makedirs(d, exist_ok=True)
    rec = lambda kind, content: {"type": kind, "sessionId": sid, "cwd": cwd, "timestamp": stamp, "message": {"content": content}}
    recs = [*([rec("user", "hello")] if mode == "before" else []), rec("user", prompt),
            *([rec("assistant", [{"type": "tool_use", "id": "t1", "name": "Read", "input": {}}]),
               rec("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "x"}])] if mode == "toolturn" else []),
            *([rec("user", [{"type": "text", "text": "now answer this instead"}])] if mode == "userturn" else []),
            {"type": "assistant", "sessionId": sid, "cwd": cwd, "timestamp": stamp,
             "message": {"id": "msg_1", "model": model,
                         "content": [{"type": "text", "text": "a different message" if mode == "lastmsg" else review}]}}]
    with open(os.path.join(d, sid + ".jsonl"), "w") as f:
        f.write("".join(json.dumps(r) + "\\n" for r in recs))
out = {"type": "result", "subtype": "success", "is_error": False,
       "session_id": "11111111-1111-4111-8111-111111111111" if mode == "othersession" else sid, "result": review,
       "usage": {"input_tokens": 3, "cache_read_input_tokens": 10, "cache_creation_input_tokens": 5, "output_tokens": 7},
       "modelUsage": {model: {"provider": "firstParty"}}}
if mode == "error":
    out.update(subtype="error_during_execution", is_error=True)
print(json.dumps(out))
sys.exit(1 if mode == "fail" else 0)
"""


def commit_all(repo, msg):
    sh(repo, "add", "-A")
    sh(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", msg)
    return sh(repo, "rev-parse", "HEAD"), sh(repo, "rev-parse", "HEAD^{tree}")


FINDING = {"location": "src/a.py:1", "rule": None, "invariant": "x stays small", "scenario": "x = 3 is too big",
           "evidence": "read src/a.py:1"}


def review_rec(rnd, target, tree, diff_base, previous=None, findings=(), prior=(), reason=None):
    return {"schema": "review/1", "id": f"RV-{rnd}", "round": rnd, "previous": previous,
            "extra_round_reason": reason, "target_commit": target, "target_tree": tree, "diff_base": diff_base,
            "bindings": {"task_sha256": None, "result_sha256": None, "acceptance_sha256": None,
                         "contract_sha256": None, "approval_sha256": None, "evidence": []},
            "author_family": "claude", "reviewer_family": "gpt", "reviewer_model": "as reported",
            "dimensions": ["implementation"],
            "scope": {"files_inspected": ["src/a.py"], "commands_run": [], "not_inspected": []},
            "intent": {"intended_change": "x", "must_preserve": []},
            "project_rules": {"path": None, "sha256": None, "considered": []}, "risk_surfaces": [],
            "findings": [{"id": f, "severity": s, **FINDING} for f, s in findings], "coverage": [],
            "prior_findings": [{"round": r, "id": f, "status": s} for r, f, s in prior],
            "reproduction": None, "verdict": "reject" if findings else "approve"}


def write_record(path, rec):
    path.write_text("```json\n" + json.dumps(rec, indent=2) + "\n```\n")
    return path


def disposition_rec(review_path, rec, entries=None):
    e = [{"id": f["id"], "validation": "CONFIRMED", "evidence": "src/a.py:1", "action": "fixed", "note": None}
         for f in rec["findings"]] if entries is None else entries
    return {"schema": "disposition/1", "review_id": rec["id"], "review_sha256": ca.sha256(review_path.read_bytes()),
            "findings": e, "decided_at": "2026-12-23T10:00:00+09:00"}


class RunnerBase(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.td = Path(self._td.name)
        self.repo = self.td / "repo"
        self.repo.mkdir()
        sh(self.repo, "init", "-q")
        (self.repo / "src").mkdir()
        (self.repo / "src" / "a.py").write_text("x = 1\n")
        (self.repo / "AGENTS.md").write_text("tracked instructions\n")
        (self.repo / ".gitignore").write_text("ignored/\n")
        self.commit, self.tree = commit_all(self.repo, "base")
        self.codex = self.td / "codex"
        self.codex.write_text(FAKE_CODEX)
        self.codex.chmod(0o755)
        self.claude = self.td / "claude"
        self.claude.write_text(FAKE_CLAUDE)
        self.claude.chmod(0o755)
        self.codex_home = self.td / "codex-home"
        self.codex_home.mkdir()
        self.claude_home = self.td / "claude-home"
        self.claude_home.mkdir()
        self.log = self.td / "codex.log"
        self.store = self.td / "store"
        self.store.mkdir()
        self.req = self.store / "request.md"
        self.req.write_text("# Review request\n\nTarget: commit " + "0" * 40 + "\nIntended change: x = 1.\n")
        self.work = self.td / "tmp"  # where review_run makes its temporary directories
        self.work.mkdir()
        self.env = mock.patch.dict(os.environ, {"FAKE_LOG": str(self.log), "FAKE_MODE": "ok",
                                                "CODEX_HOME": str(self.codex_home), "FAKE_REVIEW": "",
                                                "CLAUDE_CONFIG_DIR": str(self.claude_home)})
        self.env.start()
        self.tmp = mock.patch.object(rr.tempfile, "tempdir", str(self.work))
        self.tmp.start()

    def tearDown(self):
        self.tmp.stop()
        self.env.stop()
        self._td.cleanup()

    def run_rr(self, *args, commit=None, tree=None, out="r1.review.md", repo=None, backend=None, author="claude"):
        exe = ["--claude", str(self.claude)] if backend == "claude" else \
            [] if backend == "none" else ["--codex", str(self.codex)]
        argv = ["run", "--repo", str(repo or self.repo), "--commit", commit or self.commit, "--tree", tree or self.tree,
                "--request", str(self.req), "--out", str(self.store / out), "--author-family", author, *exe, *args]
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            code = rr.main(argv)
        return code, (json.loads(o.getvalue()) if o.getvalue() else None), e.getvalue()

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def assertRefused(self, result, why):
        code, summary, err = result
        self.assertEqual((code, summary), (2, None), err)
        self.assertIn(why, err)
        self.assertEqual(self.calls(), [], "no reviewer may start")
        self.assertFalse((self.store / "r1.review.md").exists())
        self.assertFalse((self.store / "r1.review.md.run.json").exists())

    def assertNotPublished(self, result, error):
        code, summary, _ = result
        self.assertEqual((code, summary["result"]), (1, None))
        self.assertIn(error, summary["error"])
        self.assertFalse((self.store / "r1.review.md").exists())
        self.assertFalse((self.store / "r1.review.md.run.json").exists(), "no manifest without its review")
        self.assertEqual(list(self.work.iterdir()), [], "the temporary directory is removed")



class ReviewRun(RunnerBase):
    # ---------------------------------------------------------------- one fresh reviewer, exact candidate
    def test_a_review_runs_once_in_a_fresh_process_on_the_candidate_and_is_published(self):
        code, summary, err = self.run_rr()
        self.assertEqual(code, 0, err)
        out = self.store / "r1.review.md"
        self.assertTrue(out.read_text().startswith('```json\n{"schema": "review/1"}'))
        (call,) = self.calls()
        argv = call["argv"]
        self.assertEqual(argv[:6], ["exec", "-C", call["cwd"], "-s", "read-only", "--json"])
        self.assertNotIn("resume", argv)
        self.assertIn(self.commit, argv[-1])
        self.assertEqual(sorted(call["inputs"]), ["request.md", "review-format.md", "review-prefill.json",
                                                 "review-procedure.md"])
        self.assertFalse(any(writable for _, writable in call["inputs"].values()), "inputs are read-only")
        self.assertNotEqual(Path(call["cwd"]).resolve(), self.repo.resolve(), "never the developer checkout")
        self.assertRegex(summary["session_id"], r"^[0-9a-f-]{36}$")
        self.assertEqual((summary["error"], summary["left"]), (None, None))
        self.assertEqual((summary["usage"]["usage_available"], summary["usage"]["total_tokens"]), (True, 13))
        self.assertEqual(list(self.work.iterdir()), [])

    def test_local_state_of_the_checkout_never_reaches_the_reviewer(self):
        (self.repo / "AGENTS.md").write_text("locally modified instructions\n")
        (self.repo / "REVIEW.md").write_text("untracked rules\n")
        (self.repo / "CLAUDE.md").write_text("untracked\n")
        (self.repo / "ignored").mkdir()
        (self.repo / "ignored" / "AGENTS.md").write_text("ignored instructions\n")
        sh(self.repo, "stash", "list")
        sh(self.repo, "branch", "other")
        self.assertEqual(self.run_rr()[0], 0)
        (call,) = self.calls()
        self.assertEqual(call["files"], [".gitignore", "AGENTS.md", "src/a.py"])
        self.assertEqual(Path(call["cwd"], "AGENTS.md").exists(), False, "the workspace is gone after the run")
        self.assertEqual(call["refs"], [], "no refs of the developer repository")

    def test_a_commit_that_is_not_checked_out_is_reviewed_exactly(self):
        (self.repo / "src" / "a.py").write_text("x = 2\n")
        second, tree = commit_all(self.repo, "fix")
        sh(self.repo, "checkout", "-q", self.commit)
        self.assertEqual(self.run_rr(commit=second, tree=tree)[0], 0)
        self.assertIn(f"commit {second} (tree {tree})", self.calls()[0]["argv"][-1])

    def test_submodules_are_not_initialized(self):
        sub = self.td / "sub"
        sub.mkdir()
        sh(sub, "init", "-q")
        (sub / "AGENTS.md").write_text("submodule instructions\n")
        commit_all(sub, "sub")
        sh(self.repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub), "vendor/sub")
        commit, tree = commit_all(self.repo, "add submodule")
        self.assertEqual(self.run_rr(commit=commit, tree=tree)[0], 0)
        self.assertNotIn("vendor/sub/AGENTS.md", self.calls()[0]["files"])

    # ---------------------------------------------------------------- identity from --commit and --tree only
    def test_identity_is_checked_against_the_repository(self):
        self.assertRefused(self.run_rr(commit="1" * 40), "is not an object of")
        self.assertRefused(self.run_rr(commit=self.tree), "is a tree, not a commit")
        self.assertRefused(self.run_rr(tree="2" * 40), "--tree is not the tree of --commit")
        self.assertRefused(self.run_rr(commit=self.commit[:12]), "full 40-hex")
        self.assertRefused(self.run_rr(commit="HEAD"), "full 40-hex")
        self.assertRefused(self.run_rr(tree=self.tree.upper()), "full 40-hex")

    def test_the_request_text_never_decides_the_identity(self):
        self.assertEqual(self.run_rr()[0], 0)  # the request names commit 000..., which is ignored
        self.assertIn(self.commit, self.calls()[0]["argv"][-1])

    # ---------------------------------------------------------------- tracked symlinks, judged from the tree
    def link_commit(self, links):
        for path, target in links.items():
            p = self.repo / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.symlink_to(target)
        return commit_all(self.repo, "links")

    def test_symlinks_that_leave_the_workspace_are_refused(self):
        for links in ({"abs": "/etc/passwd"}, {"up": "../outside"}, {"d/up": "../../x"},
                      {"a": "b/..", "b": "../.."}, {"hop1": "hop2", "hop2": "../x"}, {"loop1": "loop2", "loop2": "loop1"}):
            with self.subTest(links=links):
                sh(self.repo, "checkout", "-q", "--detach", self.commit)
                commit, tree = self.link_commit(links)
                self.assertRefused(self.run_rr(commit=commit, tree=tree), "leads outside the workspace")

    def test_a_symlink_target_with_a_nul_is_refused(self):
        blob = subprocess.run(["git", "-C", str(self.repo), "hash-object", "-w", "--stdin"], input=b"..\0/x",
                              capture_output=True, check=True).stdout.decode().strip()
        sh(self.repo, "update-index", "--add", "--cacheinfo", f"120000,{blob},nul")
        sh(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "nul link")
        commit, tree = sh(self.repo, "rev-parse", "HEAD"), sh(self.repo, "rev-parse", "HEAD^{tree}")
        self.assertRefused(self.run_rr(commit=commit, tree=tree), "has a NUL in its target")

    def test_symlinks_inside_the_workspace_are_allowed(self):
        commit, tree = self.link_commit({"cfg": "src/a.py", "d/back": "../src", "d/two": "back/a.py"})
        self.assertEqual(self.run_rr(commit=commit, tree=tree)[0], 0)

    # ---------------------------------------------------------------- earlier rounds arrive only as checked files
    def test_previous_files_are_passed_as_exact_copies_after_their_digest_is_checked(self):
        review, disposition, ev = self.store / "r0.md", self.store / "d0.md", self.store / "log.txt"
        rec = review_rec(1, self.commit, self.tree, self.commit, findings=[("F1", "MAJOR")])
        write_record(review, rec)
        write_record(disposition, disposition_rec(review, rec))
        ev.write_text("evidence\n")
        sha = {p: ca.sha256(p.read_bytes()) for p in (review, disposition, ev)}
        code, _, err = self.run_rr("--round", "2", "--previous-review", str(review), sha[review],
                                   "--previous-disposition", str(disposition), sha[disposition],
                                   "--evidence", str(ev), sha[ev])
        self.assertEqual(code, 0, err)
        inputs = self.calls()[0]["inputs"]
        self.assertEqual(inputs["previous-review.md"][0], review.read_text())
        self.assertEqual(inputs["previous-disposition.md"][0], disposition.read_text())
        self.assertEqual(inputs["evidence-1-log.txt"][0], "evidence\n")
        self.assertIn("review round 2", self.calls()[0]["argv"][-1])

    def test_a_previous_file_that_does_not_match_its_digest_is_refused(self):
        review = self.store / "r0.md"
        review.write_text("previous review\n")
        self.assertRefused(self.run_rr("--previous-review", str(review), "0" * 64), "does not have sha256")
        self.assertRefused(self.run_rr("--previous-review", str(review), "abc"), "64 lowercase hex")

    def test_a_malformed_previous_record_is_refused_before_the_round_starts(self):
        r1 = self.store / "unrelated.review.md"
        d1 = self.store / "unrelated.disposition.md"
        r1.write_text("```json\n{}\n```\n")
        d1.write_text("```json\n{}\n```\n")
        self.assertRefused(self.run_rr("--round", "2", "--previous-review", str(r1), ca.sha256(r1.read_bytes()),
                                       "--previous-disposition", str(d1), ca.sha256(d1.read_bytes())),
                           "the previous review is not a valid review/1 record")

    def test_a_previous_disposition_with_a_record_error_is_refused(self):
        r1, d1 = self.store / "p.review.md", self.store / "p.disposition.md"
        rec = review_rec(1, self.commit, self.tree, self.commit, findings=[("F1", "MAJOR"), ("F2", "MINOR")])
        write_record(r1, rec)
        good = disposition_rec(r1, rec)
        cases = {"no decided_at": ({k: v for k, v in good.items() if k != "decided_at"}, "fields mismatch"),
                 "bad decided_at": (dict(good, decided_at="2026-12-23 10:00"), "decided_at must be ISO-8601"),
                 "foreign id": (dict(good, findings=good["findings"] + [dict(good["findings"][0], id="R1-F6")]),
                                "a finding the review does not have"),
                 "missing entry": (dict(good, findings=good["findings"][:1]), "finding disposition missing: F2"),
                 "other review": (dict(good, review_sha256="0" * 64), "review_sha256 is not")}
        for name, (bad, why) in cases.items():
            with self.subTest(name):
                write_record(d1, bad)
                self.assertRefused(self.run_rr("--round", "2", "--previous-review", str(r1), ca.sha256(r1.read_bytes()),
                                               "--previous-disposition", str(d1), ca.sha256(d1.read_bytes())), why)
        write_record(d1, good)
        self.assertEqual(self.run_rr("--round", "2", "--previous-review", str(r1), ca.sha256(r1.read_bytes()),
                                     "--previous-disposition", str(d1), ca.sha256(d1.read_bytes()))[0], 0)

    # ---------------------------------------------------------------- only a finished review is published
    def test_a_failed_reviewer_publishes_nothing(self):
        os.environ["FAKE_MODE"] = "fail"
        self.assertNotPublished(self.run_rr(), "exited with 1")

    def test_a_reviewer_past_its_timeout_publishes_nothing(self):
        os.environ["FAKE_MODE"] = "sleep"
        self.assertNotPublished(self.run_rr("--timeout", "1"), "timeout")

    def test_a_missing_or_malformed_message_publishes_nothing(self):
        for mode in ("missing", "malformed", "badutf8"):
            with self.subTest(mode=mode):
                os.environ["FAKE_MODE"] = mode
                self.assertNotPublished(self.run_rr(), "does not start with a review/1 record")

    def test_a_reviewer_that_finishes_after_the_timeout_publishes_nothing(self):
        real = rr.subprocess.run

        def finishes_late(*a, **kw):
            done = real(*a, **kw)
            time.sleep(1.2)  # as if the runner had been descheduled past the deadline
            return done
        with mock.patch.object(rr.subprocess, "run", finishes_late):
            self.assertNotPublished(self.run_rr("--timeout", "1"), "timeout")

    def test_the_reviewer_executable_is_named_by_absolute_path_only(self):
        """V2F1 F1: no command search and no working directory: a bare name or a relative path is refused
        before anything runs, whatever the caller's PATH or directory holds."""
        bad = self.repo / "codex"
        bad.write_text("#!/bin/sh\ntouch \"$FAKE_LOG.candidate\"\n")
        bad.chmod(0o755)
        commit, tree = commit_all(self.repo, "a codex in the candidate")
        here = os.getcwd()
        os.chdir(self.repo)
        try:
            with mock.patch.dict(os.environ, {"PATH": f"{self.repo}:.:"}):
                for given in ("./codex", "codex", "no-such-reviewer-xyz"):
                    with self.subTest(given=given):
                        code, summary, err = self.run_rr("--codex", given, commit=commit, tree=tree, backend="none")
                        self.assertEqual((code, summary), (2, None), err)
                        self.assertIn("must be an absolute path", err)
        finally:
            os.chdir(here)
        self.assertFalse(Path(f"{self.log}.candidate").exists(), "the candidate's codex never ran")
        self.assertEqual(self.calls(), [])

    def test_a_staging_name_that_cannot_be_removed_still_counts_as_published(self):
        real = os.unlink

        def stuck(path, *a, **kw):
            if Path(path).name.startswith(".r1.review.md."):
                raise PermissionError("cannot remove")
            return real(path, *a, **kw)
        with mock.patch.object(rr.os, "unlink", stuck):
            code, summary, _ = self.run_rr()
        self.assertEqual((code, summary["result"]), (0, str(self.store / "r1.review.md")))

    def test_the_reviewer_executable_is_checked_before_any_workspace_exists(self):
        plain = self.td / "plain"
        plain.write_text("#!/bin/sh\n")
        plain.chmod(0o644)
        folder = self.td / "folder"
        folder.mkdir(mode=0o755)
        for codex in (self.td / "missing-codex", plain, folder):
            with self.subTest(codex=codex.name):
                code, summary, err = self.run_rr("--codex", str(codex), backend="none")
                self.assertEqual((code, summary), (2, None), err)
                self.assertIn("is not an executable file", err)
                self.assertEqual(list(self.work.iterdir()), [], "no temporary directory was made")
        self.assertEqual(self.calls(), [])

    def test_a_symlink_to_the_reviewer_executable_is_accepted(self):
        link = self.td / "codex-link"
        link.symlink_to(self.codex)
        self.assertEqual(self.run_rr("--codex", str(link), backend="none")[0], 0)

    def test_a_failed_materialization_publishes_nothing(self):
        with mock.patch.object(rr, "materialize", side_effect=ca.Reject("git fetch failed")):
            self.assertNotPublished(self.run_rr(), "git fetch failed")
        self.assertEqual(self.calls(), [])

    def test_an_interrupt_publishes_nothing_and_a_rerun_works(self):
        with mock.patch.object(rr.subprocess, "run", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.run_rr()
        self.assertFalse((self.store / "r1.review.md").exists())
        self.assertEqual(self.run_rr()[0], 0)

    def test_a_temporary_directory_left_behind_does_not_block_a_rerun(self):
        os.environ["FAKE_MODE"] = "fail"
        with mock.patch.object(rr.shutil, "rmtree"):  # as if the run had been killed before cleanup
            code, summary, _ = self.run_rr()
        self.assertEqual(code, 1)
        self.assertIsNotNone(summary["left"])
        os.environ["FAKE_MODE"] = "ok"
        self.assertEqual(self.run_rr()[0], 0)

    def test_a_result_is_written_once(self):
        self.assertEqual(self.run_rr()[0], 0)
        self.assertRefused_after_publish()

    def assertRefused_after_publish(self):
        code, summary, err = self.run_rr()
        self.assertEqual((code, summary), (2, None))
        self.assertIn("written once", err)
        self.assertEqual(len(self.calls()), 1)

    def test_a_result_that_appears_meanwhile_is_not_overwritten(self):
        out = self.store / "r1.review.md"
        real = rr.publish

        def someone_else_first(data, path):
            if path == out:
                out.write_text("another result\n")
            real(data, path)
        with mock.patch.object(rr, "publish", someone_else_first):
            code, summary, _ = self.run_rr()
        self.assertEqual((code, summary["result"]), (1, None))
        self.assertEqual(out.read_text(), "another result\n")
        self.assertEqual(sorted(p.name for p in self.store.iterdir()), ["r1.review.md", "request.md"], "no staging file left")

    def test_out_of_range_options_are_refused(self):
        self.assertRefused(self.run_rr("--timeout", str(10 ** 310)), "--timeout must be")
        self.assertRefused(self.run_rr("--timeout", "0"), "--timeout must be")
        self.assertRefused(self.run_rr("--round", "0"), "--round must be")


class Provenance(RunnerBase):
    """review-run/1: what the runner launched and observed, bound to the published review (D-038)."""

    def manifest(self, out="r1.review.md"):
        return json.loads((self.store / f"{out}.run.json").read_text())

    def test_the_manifest_binds_target_backend_session_inputs_and_review(self):
        code, summary, err = self.run_rr()
        self.assertEqual(code, 0, err)
        m = self.manifest()
        self.assertEqual(summary["manifest"], str(self.store / "r1.review.md.run.json"))
        self.assertEqual((m["schema"], m["round"], m["target_commit"], m["target_tree"], m["author_family"]),
                         ("review-run/1", 1, self.commit, self.tree, "claude"))
        r = m["reviewer"]
        self.assertEqual((r["backend"], r["provider"], r["family"], r["fresh_session"], r["models"]),
                         ("codex", "openai", "gpt", True, ["gpt-6.2-sol"]))
        self.assertEqual((r["session_id"], r["model_provider"]), (summary["session_id"], "openai"))
        log = Path(r["session_log"]["path"])
        self.assertEqual((r["session_log"]["kind"], ca.sha256(log.read_bytes())), ("codex-rollout", r["session_log"]["sha256"]))
        self.assertIn(r["session_id"], log.name)
        i = m["inputs"]
        self.assertEqual(i["request_sha256"], ca.sha256(self.req.read_bytes()))
        self.assertEqual(i["review_format_sha256"], ca.sha256((rr.HARNESS / "schemas" / "README.md").read_bytes()))
        self.assertEqual(i["review_procedure_sha256"],
                         ca.sha256((rr.HARNESS / "skills" / "cross-model-review" / "SKILL.md").read_bytes()))
        self.assertEqual((i["previous_review_sha256"], i["previous_disposition_sha256"]), (None, None))
        self.assertEqual([e["name"] for e in i["evidence"]], ["review-prefill.json"], "the prefill is bound (AF1 F8)")
        self.assertEqual(m["review_sha256"], ca.sha256((self.store / "r1.review.md").read_bytes()))
        rc.validate_run(m)
        self.assertEqual(oct((self.store / "r1.review.md.run.json").stat().st_mode & 0o777), "0o444")

    def test_previous_rounds_and_evidence_are_bound_by_digest(self):
        review, disposition, ev = self.store / "r0.md", self.store / "d0.md", self.store / "log.txt"
        rec = review_rec(1, self.commit, self.tree, self.commit)
        write_record(review, rec)
        write_record(disposition, disposition_rec(review, rec))
        ev.write_text(ev.name + "\n")
        sha = {p: ca.sha256(p.read_bytes()) for p in (review, disposition, ev)}
        code, _, err = self.run_rr("--round", "2", "--previous-review", str(review), sha[review],
                                   "--previous-disposition", str(disposition), sha[disposition],
                                   "--evidence", str(ev), sha[ev])
        self.assertEqual(code, 0, err)
        i = self.manifest()["inputs"]
        self.assertEqual((i["previous_review_sha256"], i["previous_disposition_sha256"]), (sha[review], sha[disposition]))
        self.assertEqual([e for e in i["evidence"] if e["name"] != "review-prefill.json"],
                         [{"name": "evidence-1-log.txt", "sha256": sha[ev]}])
        self.assertEqual(self.manifest()["round"], 2)

    def test_every_round_is_a_new_session(self):
        self.assertEqual(self.run_rr()[0], 0)
        self.assertEqual(self.run_rr(out="r2.review.md")[0], 0)
        self.assertNotEqual(self.manifest()["reviewer"]["session_id"], self.manifest("r2.review.md")["reviewer"]["session_id"])
        for call in self.calls():
            self.assertNotIn("resume", call["argv"])

    def test_an_unreadable_session_log_never_withholds_the_review(self):
        """V2T1 F1, V2T2 F1, D-039 Level C: any exception while locating, reading or parsing the optional
        session log is recorded as an absent log; the invocation's review and manifest are still published."""
        real_read = rr.read

        class Odd(Exception):
            pass

        def eio_on_logs(path, what):
            if what in rr.LOG_KIND.values():
                raise OSError(5, "Input/output error")
            return real_read(path, what)

        def no_home():  # Path.home() with neither HOME nor a passwd entry
            raise RuntimeError("Could not determine home directory.")
        real_build = rr.ur.build

        def odd_rollout(source, data, *rest):  # parsing a log that was found and read fails
            if data is not None:
                raise ValueError("odd rollout")
            return real_build(source, data, *rest)
        cases = (("read EIO", lambda: mock.patch.object(rr, "read", side_effect=eio_on_logs)),
                 ("find EIO", lambda: mock.patch.object(rr, "find_log", side_effect=OSError(5, "Input/output error"))),
                 # the lookup without CODEX_HOME/CLAUDE_CONFIG_DIR falls back to Path.home() (the fake CLIs still
                 # get their own log homes from the environment)
                 ("no home", lambda: mock.patch.object(rr, "log_home", side_effect=lambda b: no_home())),
                 ("parse", lambda: mock.patch.object(rr.ur, "build", side_effect=odd_rollout)),
                 ("any", lambda: mock.patch.object(rr, "log_metadata", side_effect=Odd("anything"))))
        for name, patch in cases:
            for backend, author in (("codex", "claude"), ("claude", "gpt")):
                if name == "parse" and backend == "claude":
                    continue  # only the codex rollout is parsed; claude's usage comes from its CLI output
                with self.subTest(step=name, backend=backend):
                    os.environ["FAKE_MODE"] = "ok"
                    out = f"obs-{name.replace(' ', '-')}-{backend}.review.md"
                    with patch():
                        code, summary, err = self.run_rr(backend=backend if backend == "claude" else None,
                                                         author=author, out=out)
                    self.assertEqual((code, summary["error"]), (0, None), err)
                    self.assertTrue((self.store / out).exists())
                    r = json.loads((self.store / (out + ".run.json")).read_text())["reviewer"]
                    self.assertIsNone(r["session_log"])
                    if backend == "claude":
                        self.assertTrue(r["models"], "the CLI's own report is kept")

    def test_codex_session_log_metadata_is_observational(self):
        """D-039 DC-R3/R4/R5: what the rollout shows (its presence, start time, cwd, model and provider,
        internal turns and event order, last message) is recorded, never a reason to withhold the review:
        the authoritative review is the invocation's -o artifact."""
        for mode in ("norollout", "resumed", "elsewhere", "lastmsg", "wrongmodel", "twometa", "laterturn",
                     "userturn", "otherturn", "otherprompt", "twoprompts"):
            with self.subTest(mode=mode):
                os.environ["FAKE_MODE"] = mode
                out = f"{mode}.review.md"
                code, summary, err = self.run_rr(out=out)
                self.assertEqual(code, 0, err)
                self.assertEqual((self.store / out).read_text(), '```json\n{"schema": "review/1"}\n```\nfree text\n')
                r = self.manifest(out)["reviewer"]
                self.assertEqual((r["backend"], r["family"]), ("codex", "gpt"), "the family is the selected backend's")
                if mode == "norollout":
                    self.assertEqual((r["session_log"], r["models"]), (None, []))
                if mode == "wrongmodel":
                    self.assertEqual(r["models"], ["llama-3-70b"], "recorded as observed, not judged")

    def test_a_same_family_reviewer_is_refused_before_it_starts(self):
        self.assertRefused(self.run_rr(author="gpt"), "of the author's family gpt")
        self.assertRefused(self.run_rr(backend="claude", author="claude"), "of the author's family claude")
        self.assertRefused(self.run_rr(author="unknown"), "known lowercase family label")
        self.assertRefused(self.run_rr(author="Claude"), "known lowercase family label")

    def test_backend_options_must_agree(self):
        self.assertRefused(self.run_rr("--backend", "claude"), "name the reviewer executable once")
        self.assertRefused(self.run_rr("--exe", str(self.codex)), "name the reviewer executable once")
        self.assertRefused(self.run_rr("--claude", str(self.claude)), "name the reviewer executable once")
        self.assertRefused(self.run_rr(backend="none"), "name the reviewer executable once")
        self.assertEqual(self.run_rr("--model", "some-alias")[0], 0, "a requested model is passed on; the observed ones count")
        self.assertEqual(self.calls()[-1]["argv"][self.calls()[-1]["argv"].index("-m") + 1], "some-alias")
        self.assertEqual(json.loads((self.store / "r1.review.md.run.json").read_text())["reviewer"]["requested_model"],
                         "some-alias")

    def test_a_manifest_left_without_its_review_is_set_aside_and_a_rerun_works(self):
        """CL1 F5: a run stopped between the two links leaves only the manifest; the same command reruns."""
        real = rr.publish

        def stop_after_manifest(data, path):
            real(data, path)
            if path.name.endswith(".run.json"):
                raise SystemExit("killed between the links")
        with mock.patch.object(rr, "publish", stop_after_manifest), self.assertRaises(SystemExit):
            self.run_rr()
        self.assertFalse((self.store / "r1.review.md.run.json").exists(), "an exception between the links removes it")
        stub = '{"schema": "review-run/1"}'
        (self.store / "r1.review.md.run.json").write_text(stub)  # as a kill between the links leaves it
        code, summary, err = self.run_rr()
        self.assertEqual(code, 0, err)
        aside = Path(summary["orphan_manifest_set_aside"])
        self.assertEqual((aside.read_text(), aside.name.startswith("r1.review.md.run.json.orphan-")), (stub, True))
        self.assertEqual(self.manifest()["review_sha256"], ca.sha256((self.store / "r1.review.md").read_bytes()))
        code, summary, err = self.run_rr()
        self.assertEqual((code, summary), (2, None))
        self.assertIn("written once", err)

    def test_the_reviewer_runs_without_global_git_config_or_index_writes(self):
        """CL1 F3: no configured git helper, pager or optional index write reaches the reviewer."""
        with mock.patch.dict(os.environ, {"GIT_EXTERNAL_DIFF": "/bin/evil", "GIT_DIR": "/elsewhere"}):
            self.assertEqual(self.run_rr()[0], 0)
            self.assertEqual(self.run_rr(backend="claude", author="gpt", out="c.review.md")[0], 0)
        for call in self.calls():
            self.assertEqual(call["git"], {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                                           "GIT_OPTIONAL_LOCKS": "0", "GIT_PAGER": "cat", "GIT_TERMINAL_PROMPT": "0"})

    def test_the_manifest_binds_the_prompt_inputs_the_runner_gave(self):
        """D-039 Level B: the request, format, procedure and evidence digests in the manifest are those of
        the files the runner gave the invocation, named with their digests in the prompt it supplied."""
        self.assertEqual(self.run_rr()[0], 0)
        (call,) = self.calls()
        prompt, inputs = call["argv"][-1], self.manifest()["inputs"]
        for name, key in (("request.md", "request_sha256"), ("review-format.md", "review_format_sha256"),
                          ("review-procedure.md", "review_procedure_sha256")):
            self.assertIn(f"{name} sha256 {inputs[key]}", prompt)
            self.assertEqual(ca.sha256(call["inputs"][name][0].encode()), inputs[key])

    def start_holding(self):
        """A runner in another process that holds --out until FAKE_RELEASE exists."""
        release = self.td / "release"
        env = dict(os.environ, FAKE_MODE="hold", FAKE_RELEASE=str(release), TMPDIR=str(self.work))
        argv = [sys.executable, "-I", "-S", "-B", str(ROOT / "scripts" / "review_run.py"), "run", "--repo", str(self.repo),
                "--commit", self.commit, "--tree", self.tree, "--request", str(self.req),
                "--out", str(self.store / "r1.review.md"), "--author-family", "claude", "--codex", str(self.codex)]
        proc = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(lambda: (proc.poll() is None and proc.kill(), proc.wait(), proc.stdout.close(), proc.stderr.close()))
        deadline = time.monotonic() + 30
        while not self.calls() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertEqual(len(self.calls()), 1, "the first run's reviewer started")
        return proc, release

    def test_one_publisher_per_out(self):
        """CL2 F3: a second run on the same --out is refused while the first may still publish; the
        first publishes a review and the manifest of that same run."""
        proc, release = self.start_holding()
        code, summary, err = self.run_rr()
        self.assertEqual((code, summary), (2, None))
        self.assertIn("another review_run.py is publishing to", err)
        self.assertEqual(len(self.calls()), 1, "the second run started no reviewer")
        self.assertEqual(self.run_rr(out="other.review.md")[0], 0, "another --out is independent")
        release.write_text("")
        out, err = proc.communicate(timeout=60)
        self.assertEqual(proc.returncode, 0, err)
        summary = json.loads(out)
        self.assertEqual(self.manifest()["review_sha256"], ca.sha256((self.store / "r1.review.md").read_bytes()))
        self.assertEqual(self.manifest()["reviewer"]["session_id"], summary["session_id"], "review and manifest of one run")
        self.assertEqual(summary["orphan_manifest_set_aside"], None)
        self.assertEqual(sorted(p.name for p in self.store.iterdir() if p.name.startswith("r1.")),
                         ["r1.review.md", "r1.review.md.run.json"], "no lock file or orphan is left")

    def test_only_a_manifest_is_set_aside_and_sidecar_names_are_not_outputs(self):
        """V2C1 F5: an --out cannot take another --out's sidecar name, and what is not a manifest stays put."""
        for name in ("r0.review.md.run.json", "r0.review.md.lock", "r0.review.md.run.json.orphan-1a2b3c4d"):
            with self.subTest(name):
                code, summary, err = self.run_rr(out=name)
                self.assertEqual((code, summary), (2, None))
                self.assertIn("belong to another --out's manifest and lock", err)
        (self.store / "r1.review.md.run.json").write_text("a published review, not a manifest\n")
        code, _, err = self.run_rr()
        self.assertEqual(code, 2)
        self.assertIn("is not a review-run/1 manifest; nothing is moved", err)
        self.assertEqual((self.store / "r1.review.md.run.json").read_text(), "a published review, not a manifest\n")
        self.assertEqual(self.calls(), [])

    def test_a_publisher_in_progress_keeps_its_manifest(self):
        """CL2 F3: a manifest beside a held lock belongs to a run still publishing; no other run moves it."""
        lock = rr.hold(self.store / "r1.review.md")
        (self.store / "r1.review.md.run.json").write_text("{}")  # between that run's two links
        try:
            code, _, err = self.run_rr()
        finally:
            rr.let_go(lock)
        self.assertEqual(code, 2)
        self.assertIn("another review_run.py is publishing to", err)
        self.assertEqual((self.store / "r1.review.md.run.json").read_text(), "{}")
        self.assertEqual([p.name for p in self.store.iterdir() if ".orphan-" in p.name], [])

    def test_a_killed_publisher_never_blocks_a_rerun(self):
        """CL2 F3: the kernel releases the lock of a process that died; its lock file does not block."""
        proc, _ = self.start_holding()
        proc.kill()
        proc.wait(timeout=30)
        self.assertTrue((self.store / "r1.review.md.lock").exists(), "a killed run leaves its lock file")
        code, _, err = self.run_rr()
        self.assertEqual(code, 0, err)
        self.assertFalse((self.store / "r1.review.md.lock").exists())

    def test_the_reviewer_path_is_fixed_whatever_the_callers(self):
        """V2C1 F1, V2C2 F1, V2F1 F1: the reviewer's PATH is /usr/bin:/bin whatever the caller's PATH holds:
        all relative, empty, '.', empty segments, or an absolute entry in the source checkout."""
        for caller in ("::.:bin:/usr/bin:./x:/bin", ".:bin", "", ".", ":", f".::{self.codex.parent}", f"{self.repo}:/usr/bin"):
            with self.subTest(caller=caller), mock.patch.dict(os.environ, {"PATH": caller}):
                self.assertEqual(rr.reviewer_env()["PATH"], "/usr/bin:/bin")

    def test_the_backend_is_the_canonical_executable_the_lead_named(self):
        """V2F1 F1, D-039: the backend that runs, and that the manifest records, is the realpath of the
        absolute path the lead named; a caller PATH entry in the source checkout holding a backend of the
        same name changes nothing. (Which executable the lead trusts is the lead's choice.)"""
        cand = self.repo / "bin"
        cand.mkdir()
        (cand / "codex").write_text("#!/bin/sh\ntouch \"$FAKE_LOG.candidate\"\n")
        (cand / "codex").chmod(0o755)
        link = self.td / "links" / "codex"
        link.parent.mkdir()
        link.symlink_to(self.codex)
        with mock.patch.dict(os.environ, {"PATH": f"{cand}:.:"}):
            code, _, err = self.run_rr("--codex", str(link), backend="none")
        self.assertEqual(code, 0, err)
        self.assertFalse(Path(f"{self.log}.candidate").exists(), "the candidate's codex never ran")
        self.assertEqual(self.manifest()["reviewer"]["executable"], os.path.realpath(self.codex))
        self.assertEqual(len(self.calls()), 1)

    def test_no_caller_path_lets_the_reviewer_run_a_candidate_executable(self):
        """V2C2 F1: a reviewer shell resolving a bare command finds the host's, never the candidate's,
        however relative or empty the caller's PATH is."""
        (self.repo / "probe-cmd").write_text("#!/bin/sh\necho candidate >> \"$PROBE\"\n")
        (self.repo / "probe-cmd").chmod(0o755)
        self.commit, self.tree = commit_all(self.repo, "a candidate executable at the root")
        marker = self.td / "probe.log"
        self.codex.write_text(FAKE_CODEX.replace("session = str(uuid.uuid4())",
            "subprocess.run(['/bin/sh', '-c', 'probe-cmd; cat /dev/null'], env=dict(os.environ, PROBE=os.environ['PROBE']))\n"
            "session = str(uuid.uuid4())", 1))
        for n, caller in enumerate((".:bin", "", ".", "::", f".::{self.codex.parent}:/usr/bin:/bin", f"{self.repo}:/usr/bin")):
            with self.subTest(caller=caller), mock.patch.dict(os.environ, {"PATH": caller, "PROBE": str(marker)}):
                code, _, err = self.run_rr(out=f"p{n}.review.md")
                self.assertEqual(code, 0, err)
        self.assertFalse(marker.exists(), "the candidate's probe-cmd never ran")

    def test_special_files_at_the_manifest_or_lock_never_block_a_run(self):
        """V2C2 F3: a FIFO (or a directory) where the manifest or the lock goes is refused at once; the
        run never waits on it, and nothing is moved or published."""
        for side in (".run.json", ".lock"):
            for kind in ("fifo", "dir"):
                with self.subTest(side=side, kind=kind):
                    out = f"s-{kind}{side.replace('.', '-')}.review.md"
                    special = self.store / (out + side)
                    os.mkfifo(special) if kind == "fifo" else special.mkdir()
                    argv = ["run", "--repo", str(self.repo), "--commit", self.commit, "--tree", self.tree, "--request",
                            str(self.req), "--out", str(self.store / out), "--author-family", "claude", "--codex", str(self.codex)]
                    try:  # in a child process with a deadline: a blocking open fails the test, never hangs it
                        r = subprocess.run([sys.executable, "-I", "-S", "-B", str(ROOT / "scripts" / "review_run.py"), *argv],
                                           capture_output=True, text=True, timeout=20)
                    except subprocess.TimeoutExpired:
                        self.fail(f"review_run.py blocked on a {kind} at {side}")
                    self.assertEqual((r.returncode, r.stdout), (2, ""), r.stderr)
                    self.assertIn("refused", r.stderr)
                    self.assertFalse((self.store / out).exists())
                    self.assertTrue(os.path.lexists(special), "left where it was")
                    (os.unlink if kind == "fifo" else os.rmdir)(special)
        self.assertEqual(self.calls(), [], "no reviewer started")

    def test_session_linking_variables_never_reach_the_reviewer(self):
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "lead-session",
                                          "CLAUDE_CODE_MESSAGING_SOCKET": "/x", "CLAUDE_CODE_USE_BEDROCK": "0"}):
            self.assertEqual(self.run_rr()[0], 0)
            self.assertEqual(self.run_rr(backend="claude", author="gpt", out="c.review.md")[0], 0)
        for call in self.calls():
            self.assertIn("CLAUDE_CODE_USE_BEDROCK", call["env"], "configuration passes through")
            for name in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_MESSAGING_SOCKET"):
                self.assertNotIn(name, call["env"])


class ClaudeBackend(RunnerBase):
    """The claude backend: same interface, a new non-persistent session the runner names, read-only tools."""

    def test_a_claude_review_runs_in_a_new_restricted_session_and_is_published(self):
        code, summary, err = self.run_rr(backend="claude", author="gpt")
        self.assertEqual(code, 0, err)
        (call,) = self.calls()
        a = call["argv"]
        sid = a[a.index("--session-id") + 1]
        self.assertRegex(sid, r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
        for flag in ("-p", "--restricted", "--strict-mcp-config", "--disable-slash-commands"):
            self.assertIn(flag, a)
        for flag in ("--resume", "-r", "--continue", "-c", "--fork-session", "--dangerously-skip-permissions"):
            self.assertNotIn(flag, a)
        self.assertEqual(a[a.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(a[a.index("--tools") + 1], "Read,Grep,Glob,Bash")
        allowed = a[a.index("--allowedTools") + 1:a.index("--disallowedTools")]
        self.assertEqual(allowed, [f"Bash({' '.join(rr.REVIEW_GIT)} *)"], "only the reviewer's git subset (CL2 F2)")
        denied = a[a.index("--disallowedTools") + 1:a.index("--permission-mode")]
        self.assertEqual(denied, ["Bash(git *)", "Bash(git)"], "raw git is denied outright, not option by option")
        self.assertNotIn("Edit", " ".join(a))
        self.assertIn(f"commit {self.commit} (tree {self.tree})", call["prompt"], "the prompt goes in on stdin")
        self.assertNotIn(call["prompt"], a)
        self.assertNotEqual(Path(call["cwd"]).resolve(), self.repo.resolve())
        self.assertEqual(sorted(call["inputs"]), ["request.md", "review-format.md", "review-prefill.json",
                                                 "review-procedure.md"])
        self.assertFalse(any(writable for _, writable in call["inputs"].values()), "inputs are read-only")
        m = json.loads((self.store / "r1.review.md.run.json").read_text())
        r = m["reviewer"]
        self.assertEqual((r["backend"], r["provider"], r["family"], r["session_id"], r["models"], r["model_provider"]),
                         ("claude", "anthropic", "claude", sid, ["claude-opus-5-5"], "firstParty"))
        self.assertEqual((m["author_family"], r["session_log"]["kind"]), ("gpt", "claude-transcript"))
        log = Path(r["session_log"]["path"])
        self.assertEqual((log.name, ca.sha256(log.read_bytes())), (f"{sid}.jsonl", r["session_log"]["sha256"]))
        self.assertTrue(str(log).startswith(str(self.claude_home / "projects")))
        self.assertEqual(r["workspace"], call["cwd"])
        self.assertEqual(m["review_sha256"], ca.sha256((self.store / "r1.review.md").read_bytes()))
        self.assertEqual((summary["usage"]["usage_available"], summary["usage"]["total_tokens"]), (True, 25))
        rc.validate_run(m)

    def test_every_claude_round_is_a_new_session(self):
        self.assertEqual(self.run_rr(backend="claude", author="gpt")[0], 0)
        self.assertEqual(self.run_rr(backend="claude", author="gpt", out="r2.review.md")[0], 0)
        ids = [c["argv"][c["argv"].index("--session-id") + 1] for c in self.calls()]
        self.assertEqual(len(set(ids)), 2)

    def test_a_claude_invocation_publishes_only_its_own_fresh_session_result(self):
        """The claude invocation's own output decides: its session id must be the new one the runner chose,
        it must succeed with a review/1 result. The transcript is observational (D-039 Level C)."""
        for mode, why in (("othersession", "not the new session the runner chose"),
                          ("error", "does not start with a review/1 record"),
                          ("nojson", "does not start with a review/1 record"),
                          ("fail", "exited with 1")):
            with self.subTest(mode=mode):
                os.environ["FAKE_MODE"] = mode
                self.assertNotPublished(self.run_rr(backend="claude", author="gpt"), why)

    def test_claude_transcript_metadata_is_observational(self):
        for mode in ("wrongmodel", "notranscript", "lastmsg", "resumed", "elsewhere", "userturn", "before", "toolturn"):
            with self.subTest(mode=mode):
                os.environ["FAKE_MODE"] = mode
                out = f"c-{mode}.review.md"
                code, _, err = self.run_rr(backend="claude", author="gpt", out=out)
                self.assertEqual(code, 0, err)
                r = json.loads((self.store / (out + ".run.json")).read_text())["reviewer"]
                self.assertEqual((r["backend"], r["family"]), ("claude", "claude"))
                if mode == "notranscript":
                    self.assertIsNone(r["session_log"])
                if mode == "wrongmodel":
                    self.assertEqual(r["models"], ["gpt-5"], "recorded as observed, not judged")

    def test_a_claude_reviewer_past_its_timeout_publishes_nothing(self):
        os.environ["FAKE_MODE"] = "sleep"
        self.assertNotPublished(self.run_rr("--timeout", "1", backend="claude", author="gpt"), "timeout")


class RunnerToGate(RunnerBase):
    """Both directions through one interface: the runner's manifest is what the gate checks."""

    def review_and_gate(self, backend, author, reviewer_family, claim=None):
        (self.repo / "src" / "a.py").write_text("x = 2\n")
        target, tree = commit_all(self.repo, "change")
        rec = {"schema": "review/1", "id": "RV-1", "round": 1, "previous": None, "extra_round_reason": None,
               "target_commit": target, "target_tree": tree, "diff_base": self.commit,
               "bindings": {"task_sha256": None, "result_sha256": None, "acceptance_sha256": None,
                            "contract_sha256": None, "approval_sha256": None, "evidence": []},
               "author_family": author, "reviewer_family": claim or reviewer_family, "reviewer_model": "as reported",
               "dimensions": ["implementation"],
               "scope": {"files_inspected": ["src/a.py"], "commands_run": ["git diff"], "not_inspected": []},
               "intent": {"intended_change": "x = 2", "must_preserve": []},
               "project_rules": {"path": None, "sha256": None, "considered": []}, "risk_surfaces": [],
               "findings": [], "coverage": [], "prior_findings": [], "reproduction": None, "verdict": "approve"}
        text = self.td / "review.txt"
        text.write_text("```json\n" + json.dumps(rec, indent=2) + "\n```\nNo findings.\n")
        os.environ["FAKE_REVIEW"] = str(text)
        code, _, err = self.run_rr(backend=backend, author=author, commit=target, tree=tree)
        self.assertEqual(code, 0, err)
        out = self.store / "r1.review.md"
        dp = self.store / "r1.disposition.md"
        dp.write_text("```json\n" + json.dumps({"schema": "disposition/1", "review_id": "RV-1",
                                                 "review_sha256": ca.sha256(out.read_bytes()), "findings": [],
                                                 "decided_at": "2026-12-21T10:00:00+09:00"}) + "\n```\n")
        try:
            return rc.evaluate(self.repo, self.commit, target, [(str(out), str(dp), str(out) + ".run.json")], [], None)
        except ca.Reject as e:
            return {"gate": "refused", "reasons": [str(e)]}

    def test_claude_author_codex_reviewer(self):
        d = self.review_and_gate(None, "claude", "gpt")
        self.assertEqual((d["gate"], d["relation"], d["reviews"][0]["backend"]), ("pass", "different-family", "codex"), d["reasons"])

    def test_codex_author_claude_reviewer(self):
        d = self.review_and_gate("claude", "gpt", "claude")
        self.assertEqual((d["gate"], d["relation"], d["reviews"][0]["backend"]), ("pass", "different-family", "claude"), d["reasons"])

    def test_a_review_that_misstates_its_reviewer_is_refused(self):
        d = self.review_and_gate("claude", "gpt", "claude", claim="gemini")
        self.assertEqual(d["gate"], "refused")
        self.assertIn("the runner recorded author gpt and a claude reviewer of family claude", d["reasons"][0])


class Prefill(RunnerBase):
    """The runner prefills the review/1 fields it can determine and checks the published record at once."""

    FINDING = {"location": "src/a.py:1", "rule": None, "invariant": "x stays small", "scenario": "x = 3 is too big",
               "evidence": "read src/a.py:1"}

    def rec(self, rnd, target, tree, diff_base, previous=None, findings=(), prior=(), reason=None):
        return {"schema": "review/1", "id": f"RV-{rnd}", "round": rnd, "previous": previous,
                "extra_round_reason": reason, "target_commit": target, "target_tree": tree, "diff_base": diff_base,
                "bindings": {"task_sha256": None, "result_sha256": None, "acceptance_sha256": None,
                             "contract_sha256": None, "approval_sha256": None, "evidence": []},
                "author_family": "claude", "reviewer_family": "gpt", "reviewer_model": "as reported",
                "dimensions": ["implementation"],
                "scope": {"files_inspected": ["src/a.py"], "commands_run": [], "not_inspected": []},
                "intent": {"intended_change": "x", "must_preserve": []},
                "project_rules": {"path": None, "sha256": None, "considered": []}, "risk_surfaces": [],
                "findings": [{"id": f, "severity": s, **self.FINDING} for f, s in findings], "coverage": [],
                "prior_findings": [{"round": r, "id": f, "status": s} for r, f, s in prior],
                "reproduction": None, "verdict": "reject" if findings else "approve"}

    def publish(self, rec, out, *args, commit, tree):
        text = self.td / f"{out}.txt"
        text.write_text("```json\n" + json.dumps(rec, indent=2) + "\n```\n")
        os.environ["FAKE_REVIEW"] = str(text)
        code, summary, err = self.run_rr(*args, out=out, commit=commit, tree=tree)
        self.assertEqual(code, 0, err)
        return summary, self.store / out

    def dispose(self, review_p, rec, entries):
        dp = Path(str(review_p).replace(".review.md", ".disposition.md"))
        dp.write_text("```json\n" + json.dumps({"schema": "disposition/1", "review_id": rec["id"],
                                                 "review_sha256": ca.sha256(review_p.read_bytes()),
                                                 "findings": entries, "decided_at": "2026-12-23T10:00:00+09:00"})
                      + "\n```\n")
        return dp

    def two_rounds(self, second_prior):
        (self.repo / "src" / "a.py").write_text("x = 3\n")
        c1, t1 = commit_all(self.repo, "change")
        r1 = self.rec(1, c1, t1, self.commit, findings=[("F1", "MAJOR"), ("F2", "MINOR")])
        s1, p1 = self.publish(r1, "r1.review.md", "--review-id", "RV-1", "--diff-base", self.commit, commit=c1, tree=t1)
        pre1 = json.loads(self.calls()[-1]["inputs"]["review-prefill.json"][0])
        e = lambda f: {"id": f, "validation": "CONFIRMED", "evidence": "src/a.py:1", "action": "fixed", "note": None}
        d1 = self.dispose(p1, r1, [e("F1"), e("F2")])
        (self.repo / "src" / "a.py").write_text("x = 1\n")
        c2, t2 = commit_all(self.repo, "fix")
        r2 = self.rec(2, c2, t2, c1, previous={"review_sha256": ca.sha256(p1.read_bytes()),
                                               "disposition_sha256": ca.sha256(d1.read_bytes())}, prior=second_prior)
        s2, p2 = self.publish(r2, "r2.review.md", "--round", "2", "--review-id", "RV-2",
                              "--previous-review", str(p1), ca.sha256(p1.read_bytes()),
                              "--previous-disposition", str(d1), ca.sha256(d1.read_bytes()), commit=c2, tree=t2)
        pre2 = json.loads(self.calls()[-1]["inputs"]["review-prefill.json"][0])
        d2 = self.dispose(p2, r2, [])
        try:
            gate = rc.evaluate(self.repo, self.commit, c2, [(str(p1), str(d1), str(p1) + ".run.json"),
                                                         (str(p2), str(d2), str(p2) + ".run.json")], [], None)
        except ca.Reject as err:
            gate = {"gate": "refused", "reasons": [str(err)]}
        return (s1, pre1), (s2, pre2), gate, (c1, t1, c2, t2)

    def test_prior_findings_hold_only_the_open_serious_findings_and_the_chain_passes(self):
        (s1, pre1), (s2, pre2), gate, (c1, t1, c2, t2) = self.two_rounds([(1, "F1", "resolved")])
        self.assertEqual(pre1["copy_verbatim"], {"round": 1, "target_commit": c1, "target_tree": t1,
                                                 "author_family": "claude", "reviewer_family": "gpt", "id": "RV-1",
                                                 "extra_round_reason": None, "previous": None, "diff_base": self.commit,
                                                 "project_rules": {"path": None, "sha256": None}})
        self.assertEqual(pre1["prior_findings_to_assess"], [])
        self.assertEqual([(a["round"], a["id"]) for a in pre2["prior_findings_to_assess"]], [(1, "F1")],
                         "the MINOR finding is never listed")
        self.assertEqual(pre2["copy_verbatim"]["diff_base"], c1)
        self.assertEqual((s1["record_check"], s2["record_check"]), ({"ok": True, "record_errors": []},) * 2)
        self.assertEqual(gate["gate"], "pass", gate.get("reasons"))

    def test_a_record_error_is_reported_at_once_and_apart_from_code_findings(self):
        (_, _), (s2, _), gate, _ = self.two_rounds([(1, "F1", "resolved"), (1, "F2", "resolved")])
        self.assertEqual(s2["error"], None, "a record error never stops publication")
        self.assertFalse(s2["record_check"]["ok"])
        self.assertIn("prior_findings lists", s2["record_check"]["record_errors"][0])
        self.assertEqual(gate["gate"], "refused", "the gate stays the authority")

    def test_a_malformed_record_is_a_format_error(self):
        (self.repo / "src" / "a.py").write_text("x = 3\n")
        c1, t1 = commit_all(self.repo, "change")
        bad = self.rec(1, c1, t1, self.commit)
        del bad["coverage"]
        s, _ = self.publish(bad, "r1.review.md", commit=c1, tree=t1)
        self.assertTrue(s["record_check"]["record_errors"][0].startswith("format:"), s["record_check"])

    def test_the_manifest_binds_the_prefill(self):  # AF1 F8
        (s1, pre1), _, _, _ = self.two_rounds([(1, "F1", "resolved")])
        man = json.loads((self.store / "r1.review.md.run.json").read_text())
        sent = self.calls()[0]["inputs"]["review-prefill.json"][0].encode()
        self.assertIn({"name": "review-prefill.json", "sha256": ca.sha256(sent)}, man["inputs"]["evidence"])

    def test_record_check_reports_a_minor_reject_and_a_missing_third_round_reason(self):  # AF1 F9
        (self.repo / "src" / "a.py").write_text("x = 3\n")
        c1, t1 = commit_all(self.repo, "change")
        r = self.rec(1, c1, t1, self.commit, findings=[("F1", "MINOR")])
        self.assertEqual(r["verdict"], "reject")
        s, _ = self.publish(r, "r1.review.md", commit=c1, tree=t1)
        self.assertIn("verdict reject without a BLOCKING or MAJOR finding", " ".join(s["record_check"]["record_errors"]))
        prev = self.store / "r1.review.md"
        dp = self.dispose(prev, r, [{"id": "F1", "validation": "CONFIRMED", "evidence": "src/a.py:1",
                                     "action": "limitation", "note": "minor"}])
        r3 = self.rec(3, c1, t1, c1, previous={"review_sha256": ca.sha256(prev.read_bytes()),
                                               "disposition_sha256": ca.sha256(dp.read_bytes())})
        s, _ = self.publish(r3, "r3.review.md", "--round", "3", "--previous-review", str(prev),
                            ca.sha256(prev.read_bytes()), "--previous-disposition", str(dp), ca.sha256(dp.read_bytes()),
                            commit=c1, tree=t1)
        self.assertIn("needs extra_round_reason", " ".join(s["record_check"]["record_errors"]))

    def test_a_discussion_gets_no_prefill(self):
        ev = self.td / "pack"
        ev.mkdir()
        (ev / "m.json").write_text("{}\n")
        self.run_rr("--kind", "discussion", "--evidence-dir", str(ev))
        self.assertNotIn("review-prefill.json", self.calls()[-1]["inputs"])


class Docs(unittest.TestCase):
    def test_the_runner_takes_on_no_process_supervision(self):
        src = (ROOT / "scripts" / "review_run.py").read_text()
        for word in ("signal", "killpg", "waitid", "WNOWAIT", "SIGCHLD", "pthread_sigmask", "start_new_session", ".run\""):
            self.assertNotIn(word, src.split('"""', 2)[2], word)

    def test_the_runner_states_its_exit_codes_and_timeout_as_implemented(self):
        doc = " ".join(rr.__doc__.split())
        for phrase in ("exits 0 when --out was published, 2 when the run was refused before its temporary directory was made",
                       "1 for every other ending",
                       "A reviewer still running at --timeout is killed",
                       "one whose exit is seen only after --timeout of elapsed time is also a timeout, though nothing was killed"):
            self.assertIn(phrase, doc)

    def test_the_runner_names_its_backends_and_manifest(self):
        doc = " ".join(rr.__doc__.split())
        for phrase in ("codex (provider openai, family gpt)", "claude (provider anthropic, family claude)",
                       "never --resume or --continue", "review-run/1 manifest at --out.run.json",
                       "an epistemic quality gate, not an execution-security boundary", "a same-family reviewer",
                       "review_git.py", "kernel advisory lock (flock) on --out.lock",
                       "as observational metadata (Level C)", "Intentionally not guaranteed"):
            self.assertIn(phrase, doc)

    def test_the_procedure_names_the_runner_and_its_limits(self):
        skill = (ROOT / "skills" / "cross-model-review" / "SKILL.md").read_text()
        for phrase in ("review_run.py", "not a jail", "publishes nothing"):
            self.assertIn(phrase, skill)


if __name__ == "__main__":
    unittest.main()
