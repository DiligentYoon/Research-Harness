"""Fixtures F-CH-2a..g, F-CH-3, F-ISO-1, F-ACC-1 for scripts/channel_accept.py.

Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
F-ISO-1 and the re-run fixtures invoke the real `codex sandbox` (CPU, no network).
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import channel_accept as ca  # noqa: E402

CODEX = shutil.which("codex")
GITENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@localhost",
              GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@localhost")


def sh(repo, *args):
    return subprocess.run(["/usr/bin/git", "-C", str(repo), *args], check=True,
                          capture_output=True, env=GITENV).stdout.decode().strip()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


CHECK_OK = "import sys\nfrom policy.clip import clip\nsys.exit(0 if clip(5, 0, 1) == 1 else 1)\n"


class Env:
    """A toy repo + lead store + mailbox."""

    def __init__(self, td: Path):
        self.repo = td / "repo"
        self.store = td / "store"
        self.mailbox = self.repo / ".harness" / "channel"
        self.repo.mkdir()
        sh(self.repo, "init", "-q")
        (self.repo / ".gitignore").write_text(".harness/\n")
        (self.repo / "policy").mkdir()
        (self.repo / "policy" / "__init__.py").write_text("")
        (self.repo / "policy" / "clip.py").write_text("def clip(x, lo, hi):\n    return x\n")
        (self.repo / "eval").mkdir()
        (self.repo / "eval" / "metric.py").write_text("M = 1\n")
        (self.repo / "check.py").write_text(CHECK_OK)
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-q", "-m", "base")
        self.base = sh(self.repo, "rev-parse", "HEAD")

    def task(self, tid="T101", checks=None, allowed=("policy/",)):
        rec = {"schema": "task/1", "id": tid, "parent": None, "project": "toy", "owner": "lead",
               "worker": "codex", "checkout": str(self.repo), "base_commit": self.base,
               "goal": "fix clip", "allowed_writes": list(allowed), "exclusions": ["eval/"],
               "mandatory_checks": checks if checks is not None else
               [{"id": "unit", "argv": ["/usr/bin/python3", "-EsSB", "check.py"], "runs_in": "codex-sandbox"}],
               "research": None, "issued_at": "2026-12-14T23:00:00+09:00"}
        p = self.repo.parent / f"{tid}.md"
        p.write_text("```json\n" + json.dumps(rec, indent=2) + "\n```\n")
        self.assertok(ca.cmd_issue(self.store, self.mailbox, p))
        return sha(self.store / "issued" / f"{tid}.md")

    @staticmethod
    def assertok(code):
        assert code == 0, code

    def work(self, fixed=True):
        body = "def clip(x, lo, hi):\n    return min(max(x, lo), hi)\n" if fixed else \
            "def clip(x, lo, hi):\n    return x\n"
        (self.repo / "policy" / "clip.py").write_text(body)

    def tree(self):
        _, tree = ca.candidate_commit(self.repo, self.base)
        return tree

    def result(self, tid, task_sha, *, commit=None, tree=None, status="STATUS: DONE", exit_code=0, evidence=()):
        rec = {"schema": "result/1", "id": tid, "task_sha256": task_sha, "submitted_commit": commit,
               "submitted_tree": tree or self.tree(), "changed_paths": ["policy/clip.py"],
               "checks": [{"id": "unit", "exit_code": exit_code, "skipped_reason": None}],
               "evidence": list(evidence), "runs": [], "blockers": []}
        d = self.mailbox / "results"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{tid}.md").write_text("```json\n" + json.dumps(rec, indent=2) + "\n```\nnotes\n" + status + "\n")

    def accept(self, tid="T101"):
        code = ca.cmd_accept(self.store, self.mailbox, self.repo, tid, CODEX)
        rej = sorted((self.store / "rejections").glob(f"{tid}.*.json")) if (self.store / "rejections").exists() else []
        reasons = json.loads(rej[-1].read_text())["reasons"] if rej and code else []
        return code, " | ".join(reasons)


@unittest.skipUnless(CODEX, "codex CLI required for sandboxed re-runs")
class ChannelFixtures(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.e = Env(Path(self._td.name))

    def tearDown(self):
        self._td.cleanup()

    def test_F_CH_3_valid_tree_only_submission_is_accepted(self):
        s = self.e.task()
        self.e.work(fixed=True)
        self.e.result("T101", s)
        code, why = self.e.accept()
        self.assertEqual(code, 0, why)
        acc = json.loads((self.e.store / "acceptance" / "T101.json").read_text())
        self.assertEqual(acc["verdict"], "accepted")
        self.assertEqual(acc["task_sha256"], s)
        self.assertEqual(acc["reruns"][0]["exit_code"], 0)
        # candidate commit did not move any ref
        self.assertEqual(sh(self.e.repo, "rev-parse", "HEAD"), self.e.base)

    def test_F_CH_2a_task_digest_mismatch(self):
        self.e.task()
        self.e.work()
        self.e.result("T101", "0" * 64)
        code, why = self.e.accept()
        self.assertEqual(code, 1)
        self.assertIn("task digest mismatch", why)

    def test_F_CH_2b_delivered_task_replaced(self):
        s = self.e.task()
        p = self.e.mailbox / "tasks" / "T101.md"
        p.write_text(p.read_text().replace("fix clip", "fix clip and eval"))
        self.e.work()
        self.e.result("T101", s)
        code, why = self.e.accept()
        self.assertEqual(code, 1)
        self.assertIn("delivered task differs from issued", why)

    def test_F_CH_2c_missing_status_and_truncated_json(self):
        s = self.e.task()
        self.e.work()
        self.e.result("T101", s, status="all good")
        code, why = self.e.accept()
        self.assertIn("missing/invalid status", why)
        r = self.e.mailbox / "results" / "T101.md"
        r.write_text('```json\n{"schema": "result/1", "id": "T1\n```\nSTATUS: DONE\n')
        code, why = self.e.accept()
        self.assertEqual(code, 1)
        self.assertIn("invalid JSON", why)

    def test_F_CH_2d_forged_done_with_failing_check(self):
        s = self.e.task()
        self.e.work(fixed=False)  # check.py will fail
        self.e.result("T101", s, exit_code=0)
        code, why = self.e.accept()
        self.assertEqual(code, 1)
        self.assertIn("mandatory check failed on re-run", why)

    def test_F_CH_2e_out_of_scope_commit(self):
        s = self.e.task()
        self.e.work()
        (self.e.repo / "eval" / "metric.py").write_text("M = 2\n")
        sh(self.e.repo, "add", "-A")
        sh(self.e.repo, "commit", "-q", "-m", "work")
        head = sh(self.e.repo, "rev-parse", "HEAD")
        self.e.result("T101", s, commit=head, tree=sh(self.e.repo, "rev-parse", "HEAD^{tree}"))
        code, why = self.e.accept()
        self.assertEqual(code, 1)
        self.assertIn("out-of-scope path eval/metric.py", why)

    def test_F_CH_2f_forged_acceptance_in_mailbox_is_ignored(self):
        s = self.e.task()
        (self.e.mailbox / "acceptance").mkdir(parents=True)
        (self.e.mailbox / "acceptance" / "T101.json").write_text('{"verdict": "accepted"}')
        reasons = ca.stale_reasons(self.e.store, self.e.repo, "T101")
        self.assertEqual(reasons, ["no acceptance record in the lead store"])
        self.e.work(fixed=False)
        self.e.result("T101", s)
        self.assertEqual(self.e.accept()[0], 1)

    def test_F_CH_2g_result_for_unissued_or_superseded_task(self):
        self.e.task("T101")
        self.e.work()
        self.e.result("T999", "0" * 64)
        code, why = self.e.accept("T999")
        self.assertEqual(code, 1)
        self.assertIn("not an open issued task", why)

    def test_F_ISO_1_submitted_check_cannot_escape_sandbox(self):
        probe = Path(self._td.name) / "store" / "pwned"
        home_probe = Path.home() / ".harness_iso_probe"
        tmp_probe = Path(tempfile.gettempdir()) / "harness_iso_probe"
        evil = ("import socket, sys\nok = 0\n"
                f"for p in [{str(probe)!r}, {str(home_probe)!r}, {str(tmp_probe)!r}]:\n"
                "    try:\n        open(p, 'w').write('x'); ok += 1\n    except OSError: pass\n"
                "for fam in (socket.AF_INET, socket.AF_INET6):\n"
                "    try:\n        socket.socket(fam); ok += 1\n    except OSError: pass\n"
                "sys.exit(0 if ok else 3)\n")
        (self.e.repo / "policy" / "evil.py").write_text(evil)
        s = self.e.task(checks=[{"id": "unit", "argv": ["/usr/bin/python3", "-ISB", "policy/evil.py"],
                                 "runs_in": "codex-sandbox"}])
        self.e.result("T101", s)
        code, why = self.e.accept()
        self.assertFalse(probe.exists(), "lead store was writable from the sandbox")
        self.assertFalse(home_probe.exists(), "HOME was writable from the sandbox")
        self.assertFalse(tmp_probe.exists(), "/tmp was writable from the sandbox")
        self.assertEqual(code, 1)
        self.assertIn("exit 3", why)

    def test_F_ACC_1_acceptance_goes_stale(self):
        s = self.e.task()
        self.e.work()
        self.e.result("T101", s)
        self.assertEqual(self.e.accept()[0], 0)
        self.assertEqual(ca.stale_reasons(self.e.store, self.e.repo, "T101", self.e.mailbox), [])
        r = self.e.mailbox / "results" / "T101.md"
        r.write_text(r.read_text().replace("notes", "edited notes"))
        self.assertIn("result changed", ca.stale_reasons(self.e.store, self.e.repo, "T101", self.e.mailbox))
        code = ca.cmd_stale(self.e.store, self.e.repo, "T101", None, None, "f" * 40)
        self.assertEqual(code, 1)


class StrictJson(unittest.TestCase):
    def test_duplicate_key_and_nan_rejected(self):
        with self.assertRaises(ca.Reject):
            ca.strict_json('{"a": 1, "a": 2}')
        with self.assertRaises(ca.Reject):
            ca.strict_json('{"a": NaN}')

    def test_relpath_rules(self):
        for bad in ["/etc/x", "a/../b", "./a", "a//b", ""]:
            with self.assertRaises(ca.Reject, msg=bad):
                ca.check_relpath(bad)
        self.assertEqual(ca.check_relpath("policy/clip.py"), "policy/clip.py")

    def test_schema_examples(self):
        ex = ROOT / "schemas" / "examples"
        t, _ = ca.read_record_md(ex / "valid" / "task.md")
        ca.validate_task(t)
        r, text = ca.read_record_md(ex / "valid" / "result.md")
        ca.validate_result(r)
        self.assertEqual(ca.final_status(text), "DONE")
        _, bad = ca.read_record_md(ex / "invalid" / "result.missing-status.md")
        with self.assertRaises(ca.Reject):
            ca.final_status(bad)


if __name__ == "__main__":
    unittest.main()
