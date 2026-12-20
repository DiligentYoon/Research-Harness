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
# there (except .git), the input copies beside the workspace with whether they are writable, and
# the workspace's git refs; prints a session event; then ends as FAKE_MODE says:
# ok (exit 0 with a review/1 message), fail (exit 1 with a message), sleep (hangs), missing (exit 0,
# no message), malformed (exit 0, a message that is not review/1), badutf8 (exit 0, a review/1 block
# followed by bytes that are not UTF-8).
FAKE_CODEX = """#!/usr/bin/python3 -IS
import json, os, subprocess, sys, time
a = sys.argv[1:]
files = sorted(os.path.relpath(os.path.join(d, n)) for d, ds, ns in os.walk(".") for n in ns
               if not os.path.relpath(d).startswith(".git"))
inp = os.path.join(os.path.dirname(os.getcwd()), "inputs")
inputs = {n: [open(os.path.join(inp, n)).read(), os.access(os.path.join(inp, n), os.W_OK)] for n in os.listdir(inp)}
refs = subprocess.run(["git", "for-each-ref", "--format=%(refname)"], capture_output=True, text=True).stdout.split()
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps({"argv": a, "cwd": os.getcwd(), "files": files, "inputs": inputs, "refs": refs}) + "\\n")
print(json.dumps({"type": "thread.started", "thread_id": "00000000-0000-0000-0000-000000000001"}), flush=True)
mode, out = os.environ.get("FAKE_MODE", "ok"), a[a.index("-o") + 1]
if mode == "sleep":
    time.sleep(60)
if mode in ("ok", "fail"):
    open(out, "w").write('```json\\n{"schema": "review/1"}\\n```\\nfree text\\n')
if mode == "malformed":
    open(out, "w").write("I looked and it is fine.\\n")
if mode == "badutf8":
    open(out, "wb").write(b'```json\\n{"schema": "review/1"}\\n```\\n\\xff\\xfe\\n')
sys.exit(1 if mode == "fail" else 0)
"""


def commit_all(repo, msg):
    sh(repo, "add", "-A")
    sh(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", msg)
    return sh(repo, "rev-parse", "HEAD"), sh(repo, "rev-parse", "HEAD^{tree}")


class ReviewRun(unittest.TestCase):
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
        self.log = self.td / "codex.log"
        self.store = self.td / "store"
        self.store.mkdir()
        self.req = self.store / "request.md"
        self.req.write_text("# Review request\n\nTarget: commit " + "0" * 40 + "\nIntended change: x = 1.\n")
        self.work = self.td / "tmp"  # where review_run makes its temporary directories
        self.work.mkdir()
        self.env = mock.patch.dict(os.environ, {"FAKE_LOG": str(self.log), "FAKE_MODE": "ok"})
        self.env.start()
        self.tmp = mock.patch.object(rr.tempfile, "tempdir", str(self.work))
        self.tmp.start()

    def tearDown(self):
        self.tmp.stop()
        self.env.stop()
        self._td.cleanup()

    def run_rr(self, *args, commit=None, tree=None, out="r1.review.md", repo=None):
        argv = ["run", "--repo", str(repo or self.repo), "--commit", commit or self.commit, "--tree", tree or self.tree,
                "--request", str(self.req), "--out", str(self.store / out), "--codex", str(self.codex), *args]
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

    def assertNotPublished(self, result, error):
        code, summary, _ = result
        self.assertEqual((code, summary["result"]), (1, None))
        self.assertIn(error, summary["error"])
        self.assertFalse((self.store / "r1.review.md").exists())
        self.assertEqual(list(self.work.iterdir()), [], "the temporary directory is removed")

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
        self.assertEqual(sorted(call["inputs"]), ["request.md", "review-format.md", "review-procedure.md"])
        self.assertFalse(any(writable for _, writable in call["inputs"].values()), "inputs are read-only")
        self.assertNotEqual(Path(call["cwd"]).resolve(), self.repo.resolve(), "never the developer checkout")
        self.assertEqual(summary["session_id"], "00000000-0000-0000-0000-000000000001")
        self.assertEqual((summary["error"], summary["left"]), (None, None))
        self.assertIn("usage_available", summary["usage"])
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
        review.write_text("previous review\n")
        disposition.write_text("previous disposition\n")
        ev.write_text("evidence\n")
        sha = {p: ca.sha256(p.read_bytes()) for p in (review, disposition, ev)}
        code, _, err = self.run_rr("--round", "2", "--previous-review", str(review), sha[review],
                                   "--previous-disposition", str(disposition), sha[disposition],
                                   "--evidence", str(ev), sha[ev])
        self.assertEqual(code, 0, err)
        inputs = self.calls()[0]["inputs"]
        self.assertEqual(inputs["previous-review.md"][0], "previous review\n")
        self.assertEqual(inputs["previous-disposition.md"][0], "previous disposition\n")
        self.assertEqual(inputs["evidence-1-log.txt"][0], "evidence\n")
        self.assertIn("review round 2", self.calls()[0]["argv"][-1])

    def test_a_previous_file_that_does_not_match_its_digest_is_refused(self):
        review = self.store / "r0.md"
        review.write_text("previous review\n")
        self.assertRefused(self.run_rr("--previous-review", str(review), "0" * 64), "does not have sha256")
        self.assertRefused(self.run_rr("--previous-review", str(review), "abc"), "64 lowercase hex")

    def test_the_runner_passes_unrelated_previous_files_and_the_gate_rejects_the_chain(self):
        r1 = self.store / "unrelated.review.md"
        d1 = self.store / "unrelated.disposition.md"
        r1.write_text("```json\n{}\n```\n")
        d1.write_text("```json\n{}\n```\n")
        code, _, _ = self.run_rr("--round", "2", "--previous-review", str(r1), ca.sha256(r1.read_bytes()),
                                 "--previous-disposition", str(d1), ca.sha256(d1.read_bytes()))
        self.assertEqual(code, 0, "the runner checks bytes, not meaning")
        with self.assertRaises(ca.Reject):  # the gate owns the chain
            rc.evaluate(self.repo, self.commit, self.commit, [(str(r1), str(d1)), (str(self.store / "r1.review.md"), str(d1))],
                        [], None)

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

    def test_a_relative_codex_never_resolves_inside_the_candidate(self):
        bad = self.repo / "codex"
        bad.write_text("#!/bin/sh\ntouch \"$FAKE_LOG.candidate\"\n")
        bad.chmod(0o755)
        commit, tree = commit_all(self.repo, "a codex in the candidate")
        here = os.getcwd()
        os.chdir(self.td)  # ./codex here is the fake reviewer
        try:
            code, _, err = self.run_rr("--codex", "./codex", commit=commit, tree=tree)
        finally:
            os.chdir(here)
        self.assertEqual(code, 0, err)
        self.assertFalse(Path(f"{self.log}.candidate").exists(), "the candidate's codex never ran")
        self.assertEqual(self.calls()[0]["argv"][0], "exec")
        code, summary, err = self.run_rr("--codex", "no-such-reviewer-xyz", out="r2.review.md")
        self.assertEqual((code, summary), (2, None))
        self.assertIn("is not on PATH", err)
        self.assertEqual(len(self.calls()), 1)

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
                code, summary, err = self.run_rr("--codex", str(codex))
                self.assertEqual((code, summary), (2, None), err)
                self.assertIn("is not an executable file", err)
                self.assertEqual(list(self.work.iterdir()), [], "no temporary directory was made")
        self.assertEqual(self.calls(), [])

    def test_a_symlink_to_the_reviewer_executable_is_accepted(self):
        link = self.td / "codex-link"
        link.symlink_to(self.codex)
        self.assertEqual(self.run_rr("--codex", str(link))[0], 0)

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

    def test_the_procedure_names_the_runner_and_its_limits(self):
        skill = (ROOT / "skills" / "cross-model-review" / "SKILL.md").read_text()
        for phrase in ("review_run.py", "not a jail", "publishes nothing"):
            self.assertIn(phrase, skill)


if __name__ == "__main__":
    unittest.main()
