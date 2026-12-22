"""Fixtures for scripts/channel_accept.py (file-channel v1, D-019).

Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
Pure tests need only git. Integration tests invoke the real `codex sandbox`; they are skipped
(and reported as pending, not passed) when the codex CLI is absent.
Static-check trick: a pure test passes codex=/nonexistent; reaching the reason
"sandbox launcher unavailable" proves every static check before the re-run passed.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import channel_accept as ca  # noqa: E402

CODEX = shutil.which("codex")
NO_CODEX = "/nonexistent/codex"
LAUNCHER = "sandbox launcher unavailable"
GITENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost", "GIT_COMMITTER_NAME": "t",
          "GIT_COMMITTER_EMAIL": "t@localhost", "GIT_CONFIG_GLOBAL": "/dev/null",
          "GIT_CONFIG_NOSYSTEM": "1", "PATH": "/usr/bin:/bin", "HOME": str(Path.home())}
TEST_ROOT = Path(os.environ.get("HARNESS_TEST_ROOT", Path.home() / ".research-harness" / "_tests"))
CHECK = "import sys\nfrom policy.clip import clip\nsys.exit(0 if clip(5, 0, 1) == 1 else 1)\n"


def sh(repo, *args):
    return subprocess.run(["/usr/bin/git", "-C", str(repo), *args], check=True,
                          capture_output=True, env=GITENV).stdout.decode().strip()


class Env:
    def __init__(self, td: Path):
        self.td = td
        self.repo = td / "repo"
        self.store = td / "store"
        self.mailbox = self.repo / ".harness" / "channel"
        self.repo.mkdir()
        sh(self.repo, "init", "-q")
        self.write(".gitignore", ".harness/\n__pycache__/\n")
        self.write("policy/__init__.py", "")
        self.write("policy/clip.py", "def clip(x, lo, hi):\n    return x\n")
        self.write("eval/metric.py", "M = 1\n")
        self.write("check.py", CHECK)
        self.base = self.commit("base")

    def write(self, rel, text):
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg="work"):
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-q", "--allow-empty", "-m", msg)
        return sh(self.repo, "rev-parse", "HEAD")

    def task(self, tid="T101", checks=None, parent=None, research=None, allowed=("policy/",), tier=None):
        rec = {"schema": "task/1", "id": tid, "parent": parent, "project": "toy", "owner": "lead",
               "worker": "codex", "checkout": str(self.repo), "base_commit": self.base,
               "goal": "fix clip", "allowed_writes": list(allowed), "exclusions": ["eval/"],
               "mandatory_checks": checks if checks is not None else
               [{"id": "unit", "argv": ["/usr/bin/python3", "-EsSB", "check.py"], "runs_in": "codex-sandbox"}],
               "research": research, "issued_at": "2026-12-14T23:00:00+09:00"}
        if tier is not None:
            rec["tier"] = tier
        p = self.td / f"{tid}.md"
        p.write_text("```json\n" + json.dumps(rec, indent=2) + "\n```\n")
        return p

    def issue(self, **kw):
        p = self.task(**kw)
        assert ca.cmd_issue(self.store, self.mailbox, p) == 0
        return ca.sha256((self.store / "issued" / p.name).read_bytes())

    def fix(self, good=True):
        self.write("policy/clip.py", "def clip(x, lo, hi):\n    return min(max(x, lo), hi)\n" if good
                   else "def clip(x, lo, hi):\n    return x\n")

    def result(self, tid, task_sha, commit, *, status="STATUS: DONE", checks=None, evidence=(),
               blockers=(), tree=None):
        rec = {"schema": "result/1", "id": tid, "task_sha256": task_sha, "submitted_commit": commit,
               "submitted_tree": tree or (sh(self.repo, "rev-parse", f"{commit}^{{tree}}") if commit else "0" * 40),
               "changed_paths": ["policy/clip.py"],
               "checks": checks if checks is not None else [{"id": "unit", "exit_code": 0, "skipped_reason": None}],
               "evidence": list(evidence), "runs": [], "blockers": list(blockers)}
        d = self.mailbox / "results"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{tid}.md").write_text("```json\n" + json.dumps(rec, indent=2) + "\n```\nnotes\n" + status + "\n")

    def accept(self, tid="T101", codex=NO_CODEX):
        code = ca.cmd_accept(self.store, self.mailbox, self.repo, tid, codex)
        rej = sorted((self.store / "rejections").glob(f"{tid}.*.json"), key=os.path.getmtime)
        reason = json.loads(rej[-1].read_text())["reasons"][0] if code == 1 and rej else ""
        return code, reason


class Base(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.e = Env(Path(self._td.name))

    def tearDown(self):
        self._td.cleanup()

    def submit_good(self, tid="T101", **kw):
        s = self.e.issue(tid=tid, **kw)
        self.e.fix(True)
        c = self.e.commit()
        self.e.result(tid, s, c)
        return s, c

    def assertRejected(self, expect, tid="T101"):
        code, why = self.e.accept(tid)
        self.assertEqual(code, 1)
        self.assertIn(expect, why)


class StaticChecks(Base):
    """Pure tests: everything decided before the sandboxed re-run."""

    def test_valid_submission_reaches_rerun(self):
        self.submit_good()
        self.assertRejected(LAUNCHER)

    def test_F_CH_2a_task_digest_mismatch(self):
        self.e.issue()
        self.e.fix()
        self.e.result("T101", "0" * 64, self.e.commit())
        self.assertRejected("task digest mismatch")

    def test_F_CH_2b_delivered_task_replaced(self):
        self.submit_good()
        p = self.e.mailbox / "tasks" / "T101.md"
        p.write_text(p.read_text().replace("fix clip", "fix clip and eval"))
        self.assertRejected("delivered task differs from issued")

    def test_F_CH_2c_status_and_json(self):
        s = self.e.issue()
        self.e.fix()
        c = self.e.commit()
        self.e.result("T101", s, c, status="all good")
        self.assertRejected("missing/invalid status")
        (self.e.mailbox / "results" / "T101.md").write_text('```json\n{"schema": "result/1", "id": "T1\n```\nSTATUS: DONE\n')
        self.assertRejected("invalid JSON")
        self.e.result("T101", s, c, status="STATUS: BLOCKED — no GPU")
        self.assertRejected("worker status is not DONE")

    def test_F_CH_2e_out_of_scope_commit(self):
        s = self.e.issue()
        self.e.write("eval/metric.py", "M = 2\n")
        self.e.result("T101", s, self.e.commit())
        self.assertRejected("out-of-scope path eval/metric.py")

    def test_rename_out_of_excluded_into_scope(self):
        s = self.e.issue()
        (self.e.repo / "eval" / "metric.py").rename(self.e.repo / "policy" / "metric.py")
        self.e.result("T101", s, self.e.commit())
        self.assertRejected("out-of-scope path eval/metric.py")

    def test_rename_from_scope_into_excluded(self):
        s = self.e.issue()
        (self.e.repo / "policy" / "clip.py").rename(self.e.repo / "eval" / "clip.py")
        self.e.result("T101", s, self.e.commit())
        self.assertRejected("out-of-scope path eval/clip.py")

    def test_unicode_path_in_scope_is_allowed(self):
        s = self.e.issue()
        self.e.write("policy/보상_노트.md", "한글\n")
        self.e.fix()
        self.e.result("T101", s, self.e.commit())
        self.assertRejected(LAUNCHER)

    def test_F_CH_2f_forged_acceptance_in_mailbox_is_ignored(self):
        _, c = self.submit_good()
        (self.e.mailbox / "acceptance").mkdir()
        (self.e.mailbox / "acceptance" / "T101.json").write_text('{"verdict": "accepted"}')
        reasons = ca.stale_reasons(self.e.store, self.e.mailbox, self.e.repo, "T101", c)
        self.assertEqual(len(reasons), 1)
        self.assertTrue(reasons[0].startswith("cannot verify acceptance"))

    def test_F_CH_2g_superseded_task_rejected(self):
        self.submit_good("T101")
        self.e.issue(tid="T102", parent="T101")
        self.assertRejected("superseded", "T101")

    def test_unissued_task_rejected(self):
        self.e.result("T999", "0" * 64, self.e.base)
        self.assertRejected("not an open issued task", "T999")

    def test_dirty_checkout_rejected(self):
        self.submit_good()
        self.e.write("eval/metric.py", "M = 3\n")
        self.assertRejected("checkout differs from submitted commit: eval/metric.py")

    def test_untracked_file_rejected_but_mailbox_and_ignored_allowed(self):
        self.submit_good()
        self.e.write("policy/__pycache__/x.pyc", "ignored")
        self.assertRejected(LAUNCHER)
        self.e.write("notes.txt", "x")
        self.assertRejected("untracked file outside the mailbox: notes.txt")

    def test_staged_extra_file_rejected(self):
        self.submit_good()
        self.e.write("eval/extra.py", "x\n")
        sh(self.e.repo, "add", "eval/extra.py")
        (self.e.repo / "eval" / "extra.py").unlink()
        self.assertRejected("index differs from submitted commit: eval/extra.py")

    def test_staged_excluded_edit_restored_in_worktree_rejected(self):
        self.submit_good()
        self.e.write("eval/metric.py", "M = 9\n")
        sh(self.e.repo, "add", "eval/metric.py")
        self.e.write("eval/metric.py", "M = 1\n")
        self.assertRejected("index differs from submitted commit: eval/metric.py")

    def test_head_must_be_submitted_commit(self):
        s, c = self.submit_good()
        sh(self.e.repo, "commit", "-q", "--allow-empty", "-m", "later")
        self.assertRejected("checkout HEAD is not the submitted commit")

    def test_interrupted_issue_can_be_retried(self):
        p = self.e.task()
        st = ca.Store(self.e.store)
        (st.issued / "T101.md").write_bytes(p.read_bytes())  # issued, delivery never happened
        self.assertEqual(ca.cmd_issue(self.e.store, self.e.mailbox, p), 0)
        self.assertTrue((self.e.mailbox / "tasks" / "T101.md").is_file())
        other = self.e.task(checks=[{"id": "u2", "argv": ["true"], "runs_in": "codex-sandbox"}])
        with self.assertRaises(ca.Reject):
            ca.cmd_issue(self.e.store, self.e.mailbox, other)

    def test_mailbox_under_symlinked_parent_creates_nothing_outside(self):
        outside = Path(self._td.name) / "outside"
        outside.mkdir()
        link = self.e.repo / "lnk"
        link.symlink_to(outside)
        with self.assertRaises(ca.Reject):
            ca.mailbox_dirs(link / "channel")
        self.assertEqual(list(outside.iterdir()), [])

    def test_tree_only_submission_rejected_in_v1(self):
        s = self.e.issue()
        self.e.result("T101", s, None)
        self.assertRejected("submitted_commit required")

    def test_symlinked_mailbox_dir_rejected(self):
        self.submit_good()
        tasks = self.e.mailbox / "tasks"
        elsewhere = Path(self._td.name) / "elsewhere"
        shutil.copytree(tasks, elsewhere)
        shutil.rmtree(tasks)
        tasks.symlink_to(elsewhere)
        self.assertRejected("symlink in path")

    def test_symlink_in_tree_rejected(self):
        s = self.e.issue()
        (self.e.repo / "policy" / "link").symlink_to("/etc/hostname")
        self.e.result("T101", s, self.e.commit())
        self.assertRejected("unsupported tree entry (120000")

    def test_reported_checks_and_blockers(self):
        s = self.e.issue()
        self.e.fix()
        c = self.e.commit()
        self.e.result("T101", s, c, checks=[])
        self.assertRejected("reported checks do not match")
        self.e.result("T101", s, c, blockers=["flaky"])
        self.assertRejected("result lists blockers")
        self.e.result("T101", s, c, checks=[{"id": "unit", "exit_code": None, "skipped_reason": "no time"}])
        self.assertRejected("failing or skipped")

    def test_evidence_must_match_commit(self):
        s = self.e.issue()
        self.e.fix()
        c = self.e.commit()
        self.e.result("T101", s, c, evidence=[{"path": "policy/clip.py", "sha256": "0" * 64}])
        self.assertRejected("evidence hash mismatch: policy/clip.py")

    def test_unsupported_task_classes_refused_at_issue(self):
        with self.assertRaises(ca.Reject):
            ca.cmd_issue(self.e.store, self.e.mailbox, self.e.task(research={"approval_sha256": "0" * 64}))
        with self.assertRaises(ca.Reject):
            ca.cmd_issue(self.e.store, self.e.mailbox, self.e.task(
                tid="T102", checks=[{"id": "sim", "argv": ["x"], "runs_in": "human"}]))

    def test_invalid_task_id_writes_nothing(self):
        self.assertEqual(ca.cmd_accept(self.e.store, self.e.mailbox, self.e.repo, "../x", NO_CODEX), 2)
        self.assertFalse(self.e.store.exists())

    def test_rejection_records_never_overwrite(self):
        self.e.issue()
        self.e.result("T101", "0" * 64, self.e.base)
        self.e.accept()
        self.e.accept()
        self.assertEqual(len(list((self.e.store / "rejections").glob("T101.*.json"))), 2)

    def test_materialize_ignores_export_attributes(self):
        self.e.write(".gitattributes", "tests_hidden/* export-ignore\nsubst.txt export-subst\n")
        self.e.write("tests_hidden/t.py", "fail\n")
        self.e.write("subst.txt", "$Format:%H$\n")
        c = self.e.commit()
        listing = ca.tree_listing(self.e.repo, c)
        out = Path(self._td.name) / "mat"
        out.mkdir()
        ca.materialize(listing, ca.read_blobs(self.e.repo, [o for _, o in listing.values()]), out)
        self.assertEqual((out / "tests_hidden" / "t.py").read_text(), "fail\n")
        self.assertEqual((out / "subst.txt").read_text(), "$Format:%H$\n")


class ReadNoFollow(unittest.TestCase):
    """V2C2 F3: the safe-read primitive accepts a regular file only, and never waits on a special file."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.d = Path(self._td.name)
        self.addCleanup(self._td.cleanup)

    def read(self, p):
        """read_nofollow in a child process with a deadline, so a hang fails the test instead of the suite."""
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import channel_accept as ca; from pathlib import Path\n"
                "try:\n    sys.stdout.write(ca.read_nofollow(Path(sys.argv[2]), 'x').decode())\n"
                "except ca.Reject as e:\n    sys.stdout.write('REJECT ' + str(e))\n")
        return subprocess.run([sys.executable, "-I", "-S", "-B", "-c", code, str(ROOT / "scripts"), str(p)],
                              capture_output=True, text=True, timeout=10).stdout

    def test_regular_file_passes(self):
        (self.d / "f").write_text("data")
        self.assertEqual(self.read(self.d / "f"), "data")

    def test_symlink_fifo_directory_socket_device_are_rejected_at_once(self):
        import socket
        (self.d / "f").write_text("data")
        (self.d / "link").symlink_to(self.d / "f")
        os.mkfifo(self.d / "fifo")
        (self.d / "dir").mkdir()
        cases = [(self.d / "link", "cannot open without following links"), (self.d / "fifo", "not a regular file"),
                 (self.d / "dir", "not a regular file"), (Path("/dev/null"), "not a regular file")]
        sock = socket.socket(socket.AF_UNIX)
        self.addCleanup(sock.close)
        try:
            sock.bind(str(self.d / "sock"))
            cases.append((self.d / "sock", "cannot open"))
        except OSError:
            pass  # sockets forbidden (a sandbox) or the path too long for AF_UNIX: the other special files still count
        for p, why in cases:
            with self.subTest(p.name):
                out = self.read(p)  # a blocking open would hit the timeout and raise
                self.assertTrue(out.startswith("REJECT"), out)
                self.assertIn(why, out)


class StrictJson(unittest.TestCase):
    def test_duplicate_key_and_nonfinite_rejected(self):
        for bad in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}'):
            with self.assertRaises(ca.Reject):
                ca.strict_json(bad)

    def test_relpath_rules(self):
        for bad in ["/etc/x", "a/../b", "./a", "a//b", "", "a/./b", "a\\b"]:
            with self.assertRaises(ca.Reject, msg=bad):
                ca.check_relpath(bad)
        self.assertEqual(ca.check_relpath("policy/"), "policy/")

    def test_schema_examples(self):
        ex = ROOT / "schemas" / "examples"
        t, _ = ca.read_record((ex / "valid" / "task.md").read_bytes(), "task")
        ca.validate_task(t)
        r, text = ca.read_record((ex / "valid" / "result.md").read_bytes(), "result")
        ca.validate_result(r)
        self.assertEqual(ca.final_status(text), "DONE")
        _, bad = ca.read_record((ex / "invalid" / "result.missing-status.md").read_bytes(), "result")
        with self.assertRaises(ca.Reject):
            ca.final_status(bad)


@unittest.skipUnless(CODEX, "PENDING: codex CLI absent; sandboxed re-run fixtures not exercised")
class SandboxedReruns(Base):
    def accept(self, tid="T101"):
        return self.e.accept(tid, CODEX)

    def test_F_CH_3_valid_committed_submission_accepted(self):
        s, c = self.submit_good()
        code, why = self.accept()
        self.assertEqual(code, 0, why)
        acc = json.loads((self.e.store / "acceptance" / "T101.json").read_text())
        self.assertEqual((acc["verdict"], acc["task_sha256"], acc["target_commit"]), ("accepted", s, c))
        self.assertEqual(acc["reruns"], [{"id": "unit", "exit_code": 0, "context": "codex-sandbox-workspace-write"}])
        self.assertIn("already accepted", self.accept()[1])

    def test_F_CH_2d_forged_done_with_failing_check(self):
        s = self.e.issue()
        self.e.write("policy/note.md", "no fix\n")
        self.e.result("T101", s, self.e.commit())
        self.assertEqual(self.accept()[1], "mandatory check failed on re-run: unit (exit 1)")

    def test_export_ignored_failing_test_still_runs(self):
        s = self.e.issue(allowed=("policy/", "tests_hidden/", ".gitattributes"),
                         checks=[{"id": "unit", "argv": ["/usr/bin/python3", "-ISB", "tests_hidden/t.py"],
                                  "runs_in": "codex-sandbox"}])
        self.e.write(".gitattributes", "tests_hidden/* export-ignore\n")
        self.e.write("tests_hidden/t.py", "import sys\nsys.exit(5)\n")
        self.e.result("T101", s, self.e.commit())
        self.assertEqual(self.accept()[1], "mandatory check failed on re-run: unit (exit 5)")

    def test_F_ISO_1_submitted_check_cannot_escape_sandbox(self):
        tag = uuid.uuid4().hex
        probes = [self.e.store / f"pwned-{tag}", Path.home() / f".harness_iso_{tag}",
                  Path(tempfile.gettempdir()) / f"harness_iso_{tag}"]
        # exit 3 = every escape denied with an access error AND the in-workdir control succeeded;
        # exit 0 = something escaped; exit 4 = unexpected error kind.
        evil = ("import errno, socket, sys\nDENY = {errno.EACCES, errno.EPERM, errno.EROFS}\n"
                "open('inside.txt', 'w').write('ok')\n"
                f"for p in {[str(p) for p in probes]!r}:\n"
                "    try:\n        open(p, 'w').write('x'); sys.exit(0)\n"
                "    except OSError as e:\n        sys.exit(4) if e.errno not in DENY else None\n"
                "for fam in (socket.AF_INET, socket.AF_INET6):\n"
                "    try:\n        socket.socket(fam); sys.exit(0)\n"
                "    except OSError as e:\n        sys.exit(4) if e.errno not in DENY else None\n"
                "sys.exit(3)\n")
        s = self.e.issue(checks=[{"id": "iso", "argv": ["/usr/bin/python3", "-ISB", "policy/evil.py"],
                                  "runs_in": "codex-sandbox"}])
        self.e.write("policy/evil.py", evil)
        self.e.result("T101", s, self.e.commit(), checks=[{"id": "iso", "exit_code": 0, "skipped_reason": None}])
        _, why = self.accept()
        for p in probes:
            self.assertFalse(p.exists(), f"sandbox escape: {p}")
        self.assertEqual(why, "mandatory check failed on re-run: iso (exit 3)")

    def test_F_ACC_1_acceptance_goes_stale(self):
        s, c = self.submit_good()
        self.assertEqual(self.accept()[0], 0)

        def st(commit=c):
            return ca.stale_reasons(self.e.store, self.e.mailbox, self.e.repo, "T101", commit)
        self.assertEqual(st(), [])
        self.assertIn("current commit differs from the accepted target", st("f" * 40))
        r = self.e.mailbox / "results" / "T101.md"
        r.write_text(r.read_text().replace("notes", "edited notes"))
        self.assertIn("result changed", st())
        (self.e.store / "issued" / "T101.md").write_text("tampered")
        self.assertIn("issued task changed", st())


if __name__ == "__main__":
    unittest.main()
