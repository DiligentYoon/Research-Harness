"""F-GATE-2a/2b/2c for scripts/contract_check.py and scripts/research_launch.py (step 3.4).

Root ownership cannot be created without sudo, so tests call check()/main() with
trusted_uid = the test user's uid. The CLI entry points hard-code uid 0 (root-owned store).
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import datetime as dt
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import contract_check as cc  # noqa: E402
import research_launch as rl  # noqa: E402

UID = os.getuid()
GITENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost", "GIT_COMMITTER_NAME": "t",
          "GIT_COMMITTER_EMAIL": "t@localhost", "GIT_CONFIG_GLOBAL": "/dev/null",
          "GIT_CONFIG_NOSYSTEM": "1", "PATH": "/usr/bin:/bin"}
TEST_ROOT = Path.home() / ".research-harness" / "_tests"
NOW = dt.datetime(2026, 12, 15, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=9)))


def sh(repo, *args):
    return subprocess.run(["/usr/bin/git", "-C", str(repo), *args], check=True,
                          capture_output=True, env=GITENV).stdout.decode().strip()


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Gate(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        td = self.td = Path(self._td.name)
        self.repo = td / "repo"
        self.repo.mkdir()
        sh(self.repo, "init", "-q")
        files = {"research/CONTRACT.md": "objective: toy\n", "eval/evaluate.py": "def score(x):\n    return x\n",
                 "eval/metrics.py": "M = 1\n", "policy/net.py": "W = 0\n",
                 "policy/run.py": "import os\nopen('out.txt','w').write(os.environ['RESEARCH_RUN_ID'])\n"}
        for k, v in files.items():
            p = self.repo / k
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(v)
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-q", "-m", "base")
        self.base_tree = sh(self.repo, "rev-parse", "HEAD^{tree}")
        (self.repo / "policy" / "net.py").write_text("W = 1\n")
        sh(self.repo, "commit", "-qam", "edit policy")
        self.commit = sh(self.repo, "rev-parse", "HEAD")
        self.store = td / "approvals" / "toy"
        self.store.mkdir(parents=True, mode=0o755)
        os.chmod(td / "approvals", 0o755)
        self.approval = {
            "schema": "approval/1", "project": "toy", "contract_path": "research/CONTRACT.md",
            "contract_sha256": sha(files["research/CONTRACT.md"].encode()), "base_tree": self.base_tree,
            "frozen": [{"path": "eval/evaluate.py", "sha256": sha(files["eval/evaluate.py"].encode())},
                       {"path": "eval/metrics.py", "sha256": sha(files["eval/metrics.py"].encode())}],
            "editable": ["policy/"],
            "command": {"argv_template": ["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "{seed}",
                                          "--run_name", "{run_id}"],
                        "slots": {"seed": "[0-9]{1,6}", "run_id": "R[0-9]{3,}"}},
            "environment": {"isaaclab": "2.3.2", "torch": "2.7.0+cu128"},
            "seeds": {"train": [1, 2, 3], "eval": [101]}, "budget": {"runs": 2, "gpu_hours": 1.0},
            "expires": "2027-01-31T23:59:59+09:00", "approved_by": "human", "approved_at": "2026-12-14T23:00:00+09:00"}
        self.write_approval()
        self.ledger = self.store / "budget.jsonl"
        self.ledger.write_text("")
        os.chmod(self.ledger, 0o644)
        self.snapshot = td / "runs" / "R001" / "src"
        self.seal(self.commit, self.snapshot)
        self.run_p = td / "R001.json"
        self.write_run()

    def tearDown(self):
        for dirpath, dirs, files in os.walk(self.td):
            os.chmod(dirpath, 0o755)
        self._td.cleanup()

    # -- helpers --------------------------------------------------------------
    def write_approval(self, raw=None):
        p = self.store / "approval.json"
        if p.exists():
            os.chmod(p, 0o644)
        p.write_text(raw if raw is not None else json.dumps(self.approval, indent=2))
        os.chmod(p, 0o644)
        self.a_sha = sha(p.read_bytes())

    def seal(self, commit, dest):
        """Simulates the human seal: git archive -> tar -x -> read-only copy."""
        data = subprocess.run(["/usr/bin/git", "-C", str(self.repo), "archive", commit],
                              check=True, capture_output=True, env=GITENV).stdout
        dest.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            t.extractall(dest, filter="data")

    def write_run(self, **over):
        run = {"schema": "run/1", "run_id": "R001", "task_id": "T201", "project": "toy",
               "approval_sha256": self.a_sha, "snapshot_commit": self.commit,
               "snapshot_tree": sh(self.repo, "rev-parse", f"{self.commit}^{{tree}}"),
               "argv": ["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "1", "--run_name", "R001"],
               "env": {"CUDA_VISIBLE_DEVICES": ""}, "environment": {"isaaclab": "2.3.2", "torch": "2.7.0+cu128"},
               "seeds": [1], "reservation": {"runs": 1, "gpu_hours": 0.5}, "launch": None, "outcome": None}
        run.update(over)
        self.run_p.write_text(json.dumps(run, indent=2))
        return run

    def check(self, phase="reserve", now=NOW):
        return cc.check(phase, self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                        trusted_uid=UID, now=now)

    def reserve(self):
        line = self.check("reserve")["ledger_line"]
        with open(self.ledger, "a") as f:
            f.write(line + "\n")

    def rejects(self, expect, phase="reserve", now=NOW):
        with self.assertRaises(cc.Reject) as cm:
            self.check(phase, now)
        self.assertIn(expect, str(cm.exception))


class FGate2a(Gate):
    def test_valid_reserve_then_launch(self):
        line = json.loads(self.check("reserve")["ledger_line"])
        self.assertEqual((line["kind"], line["run_id"], line["approval_sha256"]), ("reserve", "R001", self.a_sha))
        self.rejects("not reserved exactly once", "launch")
        self.reserve()
        self.assertTrue(self.check("launch")["ok"])
        self.rejects("reused RUN ID", "reserve")

    def test_argv_slot_value_outside_regex(self):
        self.write_run(argv=["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "1; rm -rf ~",
                             "--run_name", "R001"])
        self.rejects("does not match slot seed")

    def test_seed_not_in_packet_or_approval(self):
        self.write_run(argv=["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "2",
                             "--run_name", "R001"])
        self.rejects("seed slot not in the packet seeds")
        self.write_run(seeds=[7], argv=["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "7",
                                        "--run_name", "R001"])
        self.rejects("seeds not in the approved lists")

    def test_extra_or_changed_argv(self):
        self.write_run(argv=["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "1",
                             "--run_name", "R001", "--headless"])
        self.rejects("argv length")
        self.write_run(argv=["/usr/bin/python3", "-ISB", "{snapshot}/eval/evaluate.py", "--seed", "1",
                             "--run_name", "R001"])
        self.rejects("differs from the approved template element")

    def test_run_id_slot_must_match_packet(self):
        self.write_run(argv=["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "1",
                             "--run_name", "R002"])
        self.rejects("run_id slot differs")

    def test_frozen_helper_changed(self):
        (self.repo / "eval" / "metrics.py").write_text("M = 2\n")
        sh(self.repo, "commit", "-qam", "tamper")
        c = sh(self.repo, "rev-parse", "HEAD")
        snap = self.td / "runs" / "R001b" / "src"
        self.seal(c, snap)
        self.snapshot = snap
        self.write_run(snapshot_commit=c, snapshot_tree=sh(self.repo, "rev-parse", f"{c}^{{tree}}"))
        self.rejects("frozen file changed: eval/metrics.py")

    def test_change_outside_editable(self):
        (self.repo / "README.md").write_text("x\n")
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-qm", "outside")
        c = sh(self.repo, "rev-parse", "HEAD")
        snap = self.td / "runs" / "R001c" / "src"
        self.seal(c, snap)
        self.snapshot = snap
        self.write_run(snapshot_commit=c, snapshot_tree=sh(self.repo, "rev-parse", f"{c}^{{tree}}"))
        self.rejects("change outside editable surface: README.md")

    def test_contract_changed(self):
        self.approval["contract_sha256"] = "0" * 64
        self.write_approval()
        self.write_run()
        self.rejects("contract digest mismatch")

    def test_approval_digest_mismatch_and_expiry(self):
        self.write_run(approval_sha256="0" * 64)
        self.rejects("approval digest mismatch")
        self.write_run()
        self.rejects("approval expired", now=dt.datetime(2027, 2, 1, tzinfo=dt.timezone.utc))

    def test_budget_exhausted(self):
        self.reserve()
        for rid in ("R002", "R003"):
            self.write_run(run_id=rid, argv=["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "1",
                                             "--run_name", rid], reservation={"runs": 1, "gpu_hours": 0.25})
            if rid == "R002":
                self.reserve()
        self.rejects("budget exhausted")

    def test_gpu_hours_exhausted(self):
        self.write_run(reservation={"runs": 1, "gpu_hours": 1.5})
        self.rejects("budget exhausted")

    def test_symlink_in_snapshot(self):
        os.symlink("/etc/hostname", self.snapshot / "policy" / "link")
        self.rejects("symlink in snapshot: policy/link")

    def test_snapshot_tree_mismatch(self):
        (self.snapshot / "policy" / "net.py").write_text("W = 99\n")
        self.rejects("sealed snapshot tree hash differs")

    def test_absolute_or_escaping_paths(self):
        for bad in ("/etc/passwd", "eval/../../x"):
            self.approval["frozen"][0]["path"] = bad
            self.write_approval()
            self.write_run()
            self.rejects("frozen path")

    def test_environment_mismatch(self):
        self.write_run(environment={"isaaclab": "3.0.0", "torch": "2.7.0+cu128"})
        self.rejects("environment mismatch")

    def test_env_injection_denied(self):
        for k in ("LD_PRELOAD", "PYTHONPATH", "PATH", "GIT_DIR"):
            self.write_run(env={k: "/x"})
            self.rejects(f"env variable not allowed: {k}")
        self.write_run(env={"PYTHONHASHSEED": "0"})
        self.check()

    def test_duplicate_key_and_nonfinite(self):
        raw = json.dumps(self.approval, indent=2)
        self.write_approval(raw.replace('"project": "toy",', '"project": "toy",\n  "project": "evil",', 1))
        self.write_run()
        self.rejects("duplicate JSON key")
        self.write_approval(raw.replace('"gpu_hours": 1.0', '"gpu_hours": NaN'))
        self.write_run()
        self.rejects("non-finite")

    def test_untrusted_approval_or_ledger_mode(self):
        os.chmod(self.store / "approval.json", 0o666)
        self.rejects("approval: not owned by the trusted user or writable by others")
        os.chmod(self.store / "approval.json", 0o644)
        os.chmod(self.ledger, 0o666)
        self.rejects("budget ledger: not owned")

    def test_ledger_must_be_beside_approval(self):
        other = self.td / "approvals" / "budget.jsonl"
        other.write_text("")
        os.chmod(other, 0o644)
        with self.assertRaises(cc.Reject) as cm:
            cc.check("reserve", self.store / "approval.json", self.run_p, other, self.snapshot, self.repo,
                     trusted_uid=UID, now=NOW)
        self.assertIn("beside the approval", str(cm.exception))

    def test_reused_packet_with_launch_record(self):
        self.write_run(launch={"pid": 1, "host": "h", "started_at": "2026-12-14T00:00:00+09:00"})
        self.rejects("already has launch/outcome")

    def test_cli_refuses_wrong_uid_store(self):
        # CLI hard-codes uid 0: user-owned files must be refused.
        code = cc.main(["--phase", "reserve", "--approval", str(self.store / "approval.json"), "--run",
                        str(self.run_p), "--budget", str(self.ledger), "--snapshot", str(self.snapshot),
                        "--repo", str(self.repo)])
        self.assertEqual(code, 1)


class FGate2b(Gate):
    def test_edit_original_checkout_after_sealing(self):
        (self.repo / "policy" / "net.py").write_text("W = 666\n")
        (self.repo / "eval" / "metrics.py").write_text("M = 666\n")
        sh(self.repo, "commit", "-qam", "post-seal edit")
        self.assertTrue(self.check()["ok"])  # sealed copy unaffected; identity = sealed tree


class FGate2c(Gate):
    def test_concurrent_reservations_for_last_slot(self):
        self.approval["budget"]["runs"] = 1
        self.write_approval()
        procs = []
        for rid in ("R001", "R002"):
            p = self.td / f"{rid}.json"
            run = json.loads(json.dumps(self.write_run(run_id=rid, argv=[
                "/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "1", "--run_name", rid])))
            p.write_text(json.dumps(run))
            code = ("import sys; sys.path.insert(0, %r); import contract_check as cc; "
                    "sys.exit(cc.main(sys.argv[1:], trusted_uid=%d))" % (str(ROOT / "scripts"), UID))
            inner = ["/usr/bin/python3", "-ISB", "-c", code, "--phase", "reserve", "--approval",
                     str(self.store / "approval.json"), "--run", str(p), "--budget", str(self.ledger),
                     "--snapshot", str(self.snapshot), "--repo", str(self.repo)]
            q = " ".join("'" + a.replace("'", "'\\''") + "'" for a in inner)
            procs.append(subprocess.Popen(["/usr/bin/flock", str(self.ledger), "/bin/sh", "-c",
                                           f"{q} >> '{self.ledger}'"], stderr=subprocess.PIPE))
        codes = sorted(p.wait() for p in procs)
        lines = [l for l in self.ledger.read_text().splitlines() if l]
        self.assertEqual(codes, [0, 1])
        self.assertEqual(len(lines), 1)


class Launch(Gate):
    def args(self, run_dir):
        return ["--approval", str(self.store / "approval.json"), "--run", str(self.run_p), "--budget",
                str(self.ledger), "--snapshot", str(self.snapshot), "--repo", str(self.repo),
                "--run-dir", str(run_dir)]

    def test_launch_requires_reservation(self):
        ns = rl.argparse.Namespace(**{k.lstrip("-").replace("-", "_"): v
                                      for k, v in zip(self.args(self.td / "out")[::2], self.args(self.td / "out")[1::2])})
        with self.assertRaises(cc.Reject):
            rl.prepare(ns, UID)
        self.assertFalse((self.td / "out").exists())

    def test_launch_execs_verified_argv_in_run_dir(self):
        self.reserve()
        run_dir = self.td / "out"
        code = ("import sys; sys.path.insert(0, %r); import research_launch as rl; "
                "sys.exit(rl.main(sys.argv[1:], trusted_uid=%d))" % (str(ROOT / "scripts"), UID))
        r = subprocess.run(["/usr/bin/python3", "-ISB", "-c", code, *self.args(run_dir)],
                           capture_output=True, env={"PATH": "/usr/bin:/bin", "PYTHONPATH": "/evil"}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual((run_dir / "out.txt").read_text(), "R001")
        rec = json.loads((run_dir / "launch.json").read_text())
        self.assertEqual(rec["argv"][2], str(self.snapshot) + "/policy/run.py")
        self.assertNotIn("PYTHONPATH", rec["env_names"])
        r2 = subprocess.run(["/usr/bin/python3", "-ISB", "-c", code, *self.args(run_dir)],
                            capture_output=True, env={"PATH": "/usr/bin:/bin"}, timeout=60)
        self.assertEqual(r2.returncode, 1)  # run dir exists: never reused


if __name__ == "__main__":
    unittest.main()
