"""Researcher sign-off, exercised against a temporary store without privilege."""
import hashlib
import io
import json
import shutil
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import install_campaign as installer


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class InstallCampaign(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "store" / "toy"
        self.project.mkdir(parents=True)
        self.approval = self.project / "approval-12.json"
        self.grant = self.project / "autonomy-3.json"
        self.copies = self.root / "copies"
        self.draft = self.root / "draft.json"
        # Same real schema fixture as test_contract_check.SchemaExamples.
        self.record = json.loads((ROOT / "schemas/examples/valid/approval.json").read_bytes())
        self.record.update(approved_by="PENDING-HUMAN", approved_at="PENDING-HUMAN")
        self.record["budget"]["gpu_hours"] = 1.234
        self.draft.write_text(json.dumps(self.record))
        self.args = [
            "--project", "toy", "--approval-draft", str(self.draft),
            "--approval-draft-sha256", digest(self.draft), "--approval-name", self.approval.name,
            "--grant-name", self.grant.name, "--campaign", "C004", "--run-from", "3",
            "--run-to", "6", "--runs", "2", "--gpu-hours", "0.125", "--kill-grace-s", "17",
            "--kinds", "eval", "train", "--slot", "seed=10[12]", "--rw-extra", "/opt/cache",
            "--device-extra", "/dev/dri/renderD128", "--gpu-shared", "--expires", self.record["expires"],
            "--store-root", str(self.project.parent), "--copy-dir", str(self.copies),
            "--note", "첫 메모", "--note", "둘째 메모",
        ]
        self.install = self.enterContext(patch.object(installer, "privileged_install", side_effect=shutil.copyfile))
        self.init = self.enterContext(patch.object(installer, "privileged_init", side_effect=self.init_project))

    @staticmethod
    def init_project(path):
        path.mkdir()
        (path / "budget.jsonl").touch()

    def option(self, name, value):
        self.args[self.args.index(name) + 1] = value

    def call(self, answers=("  김연구  ", "yes")):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), patch("builtins.input", side_effect=answers) as inp:
            status = installer.main(self.args)
        self.output = output.getvalue()
        self.assertRegex(self.output, "[가-힣]")
        return status, inp.call_count

    def refused(self, answers=(), prompts=0):
        self.assertEqual(self.call(answers), (1, prompts))
        self.install.assert_not_called()
        self.init.assert_not_called()
        self.assertFalse(self.approval.exists())
        self.assertFalse(self.grant.exists())

    def test_sign_and_install(self):
        original = self.draft.read_bytes()
        self.assertEqual(self.call(), (0, 2))
        self.assertEqual(self.draft.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(self.copies.stat().st_mode), 0o700)
        for path in (self.approval, self.grant):
            self.assertEqual(path.read_bytes(), (self.copies / path.name).read_bytes())
            self.assertIn(digest(path), self.output)
        self.assertIn(str(self.copies), self.output)
        a = json.loads(self.approval.read_bytes())
        g = json.loads(self.grant.read_bytes())
        for obj in (a, g):
            self.assertEqual(obj["approved_by"], "김연구")
            stamp = datetime.fromisoformat(obj["approved_at"])
            self.assertIsNotNone(stamp.utcoffset())
            self.assertEqual(stamp.isoformat(timespec="seconds"), obj["approved_at"])
        self.assertEqual(a, dict(self.record, approved_by="김연구", approved_at=a["approved_at"]))
        self.assertEqual(g, {
            "schema": "autonomy/1", "project": "toy", "campaign": "C004",
            "approval_sha256": digest(self.approval), "run_ids": {"from": 3, "to": 6},
            "budget": {"runs": 2, "gpu_hours": 0.125}, "kill_grace_s": 17, "kinds": ["eval", "train"],
            "slots": {"seed": "10[12]"}, "sandbox": {"rw_extra": ["/opt/cache"],
                                                     "devices_extra": ["/dev/dri/renderD128"]},
            "gpu_shared": True, "expires": self.record["expires"],
            "approved_by": "김연구", "approved_at": g["approved_at"],
        })

    def previous(self):
        old = dict(self.record, approved_by="previous", approved_at="2026-01-01T00:00:00+09:00",
                   frozen=[{"path": "eval/evaluate.py", "sha256": "f" * 64},
                           {"path": "eval/retired.py", "sha256": "e" * 64}])
        path = self.root / "previous.json"
        path.write_text(json.dumps(old))
        self.args += ["--previous-approval", str(path), "--previous-approval-sha256", digest(path)]

    def test_scope_and_frozen_diff_visible_before_first_prompt(self):
        self.previous()

        def inspect(prompt):
            self.assertIn("승인자 이름", prompt)
            scope = sys.stdout.getvalue()
            for item in ("toy", self.record["base_tree"], self.record["contract_sha256"], "policy/",
                         "1.234", self.record["expires"], "train.py", "CUDA_VISIBLE_DEVICES", "C004",
                         "10[12]", "/opt/cache", "/dev/dri/renderD128", "0.125", "17", "첫 메모", "둘째 메모",
                         "eval/evaluate.py", "eval/retired.py", "eval/metrics.py",
                         "하드웨어/로봇 조작 권한은 포함되지 않습니다."):
                self.assertIn(item, scope)
            self.assertRegex(scope, r"train 시드: 3개 .*1–3")
            self.assertRegex(scope, r"eval 시드: 2개 .*101–102")
            self.assertIn("동결 항목 수: 2", scope)
            changed_line = next(line for line in scope.splitlines() if "최상위" in line)
            self.assertIn("frozen", changed_line)
            for unchanged in ("budget", "approved_by", "approved_at"):
                self.assertNotIn(unchanged, changed_line)
            return ""

        self.refused(inspect, prompts=1)

    def test_bad_pins(self):
        self.previous()
        for opt in ("--approval-draft-sha256", "--previous-approval-sha256"):
            with self.subTest(opt=opt):
                old = self.args[self.args.index(opt) + 1]
                self.option(opt, "0" * 64)
                self.refused()
                self.option(opt, old)

    def test_existing_targets(self):
        for path in (self.approval, self.grant, self.copies):
            with self.subTest(path=path):
                if path == self.copies:
                    path.mkdir()
                else:
                    path.write_text("existing")
                self.assertEqual(self.call(()), (1, 0))
                self.install.assert_not_called()
                self.init.assert_not_called()
                if path == self.copies:
                    self.assertEqual(list(path.iterdir()), [])
                    path.rmdir()
                else:
                    self.assertEqual(path.read_text(), "existing")
                    path.unlink()

    def test_unpaired_previous_digest_is_a_usage_error(self):
        self.args += ["--previous-approval", str(self.draft)]
        with self.assertRaises(SystemExit) as exc, redirect_stderr(io.StringIO()):
            installer.main(self.args)
        self.assertEqual(exc.exception.code, 2)
        self.install.assert_not_called()

    def test_root(self):
        with patch.object(installer.os, "geteuid", return_value=0):
            self.refused()

    def test_human_must_sign_and_confirm_exactly(self):
        for answers in (("  ",), (" PENDING-HUMAN ",), ("human", "no"), ("human", "yes ")):
            with self.subTest(answers=answers):
                self.refused(answers, prompts=len(answers))
                self.assertFalse(self.copies.exists())

    def test_invalid_parameters_and_draft(self):
        for opt, value in (("--kill-grace-s", "4"), ("--slot", "seed=("), ("--runs", "5"),
                           ("--grant-name", "../autonomy-3.json"), ("--approval-name", "budget.jsonl")):
            with self.subTest(opt=opt):
                old = self.args[self.args.index(opt) + 1]
                self.option(opt, value)
                self.refused()
                self.option(opt, old)
        self.record["budget"]["runs"] = 0
        self.draft.write_text(json.dumps(self.record))
        self.option("--approval-draft-sha256", digest(self.draft))
        self.refused()

    def test_init_requires_new_project(self):
        self.args.append("--init-project")
        self.refused()
        self.project.rmdir()
        self.args.pop()
        self.refused()
        self.args.append("--init-project")
        def init_after_copy(path):
            self.assertTrue((self.copies / self.approval.name).is_file())
            self.init_project(path)

        self.init.side_effect = init_after_copy
        self.assertEqual(self.call(), (0, 2))
        self.assertEqual((self.project / "budget.jsonl").read_bytes(), b"")
        self.assertTrue(self.grant.is_file())

    def test_late_existing_target(self):
        def answer(prompt):
            if "승인자 이름" in prompt:
                return "human"
            self.approval.write_text("another issuance")
            return "yes"

        self.assertEqual(self.call(answer), (1, 2))
        self.install.assert_not_called()
        self.assertEqual(self.approval.read_text(), "another issuance")
        self.assertFalse(self.grant.exists())

    def test_approval_digest_mismatch_stops_grant(self):
        self.install.side_effect = lambda src, dst: dst.write_text("incomplete")
        self.assertEqual(self.call(), (1, 2))
        self.assertEqual(self.approval.read_text(), "incomplete")
        self.assertFalse(self.grant.exists())

    def test_grant_bound_to_unsigned_draft_is_refused(self):
        draft_grant = installer.draft_grant

        def grant_with_stale_digest(ns, approval_path, tmp):
            grant = draft_grant(ns, approval_path, tmp)
            if approval_path == self.approval:
                grant["approval_sha256"] = digest(self.draft)
            return grant

        with patch.object(installer, "draft_grant", side_effect=grant_with_stale_digest):
            self.assertEqual(self.call(), (1, 2))
        self.assertIn("허가서와 설치된 승인서의 SHA-256이 다릅니다.", self.output)
        self.assertFalse(self.grant.exists())
        self.assertEqual(self.approval.read_bytes(), (self.copies / self.approval.name).read_bytes())

    def test_grant_install_failure_keeps_verified_approval(self):
        def fail_grant(src, dst):
            if dst == self.grant:
                raise OSError("grant install failed")
            shutil.copyfile(src, dst)

        self.install.side_effect = fail_grant
        self.assertEqual(self.call(), (1, 2))
        self.assertEqual(self.approval.read_bytes(), (self.copies / self.approval.name).read_bytes())
        self.assertFalse(self.grant.exists())
        self.assertIn(str(self.approval), self.output)
        self.assertIn("유지", self.output)

    def test_existing_grant_appearing_during_approval_install(self):
        def late_grant(src, dst):
            shutil.copyfile(src, dst)
            if dst == self.approval:
                self.grant.write_text("another grant")

        self.install.side_effect = late_grant
        self.assertEqual(self.call(), (1, 2))
        self.assertEqual(self.grant.read_text(), "another grant")
        self.assertEqual(self.approval.read_bytes(), (self.copies / self.approval.name).read_bytes())

    def test_grant_digest_mismatch_is_reported(self):
        def corrupt_grant(src, dst):
            shutil.copyfile(src, dst)
            if dst == self.grant:
                dst.write_text("corrupt")

        self.install.side_effect = corrupt_grant
        self.assertEqual(self.call(), (1, 2))
        self.assertTrue(self.approval.is_file())
        self.assertEqual(self.grant.read_text(), "corrupt")
