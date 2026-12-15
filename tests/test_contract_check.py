"""F-GATE-2a/2b/2c and launch tests for scripts/contract_check.py and scripts/research_launch.py.

Root ownership cannot be created without sudo, so tests call check()/main() with
trusted_uid = the test user's uid ("test mode": protected-path location checks are skipped,
ownership checks use the test uid). The CLI entry points hard-code uid 0.
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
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
TEST_ROOT = Path(os.environ.get("HARNESS_TEST_ROOT", Path.home() / ".research-harness" / "_tests"))
NOW = dt.datetime.now().astimezone()
EXPIRES = (NOW + dt.timedelta(days=30)).isoformat(timespec="seconds")
RUNNER = ("import sys; sys.path.insert(0, %r); import {mod} as m; "
          "sys.exit(m.main(sys.argv[1:], trusted_uid=%d))" % (str(ROOT / "scripts"), UID))


def sh(repo, *args):
    return subprocess.run(["/usr/bin/git", "-C", str(repo), *args], check=True,
                          capture_output=True, env=GITENV).stdout.decode().strip()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def argv_for(rid="R001", seed="1", script="{snapshot}/policy/run.py"):
    return ["/usr/bin/python3", "-ISB", script, "--seed", seed, "--run_name", rid]


class Gate(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        td = self.td = Path(self._td.name)
        os.chmod(td, 0o755)
        self.repo = td / "repo"
        self.repo.mkdir()
        sh(self.repo, "init", "-q")
        files = {"research/CONTRACT.md": "objective: toy\n", "eval/evaluate.py": "def score(x):\n    return x\n",
                 "eval/metrics.py": "M = 1\n", "policy/net.py": "W = 0\n",
                 "policy/run.py": "import os\nopen('out.txt','w').write(os.environ['RESEARCH_RUN_ID'] + "
                                  "os.environ.get('PYTHONPATH', ''))\n"}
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
        self.store.mkdir(parents=True)
        for d in (td / "approvals", self.store):
            os.chmod(d, 0o755)
        self.approval = {
            "schema": "approval/1", "project": "toy", "contract_path": "research/CONTRACT.md",
            "contract_sha256": sha(files["research/CONTRACT.md"].encode()), "base_tree": self.base_tree,
            "frozen": [{"path": "eval/evaluate.py", "sha256": sha(files["eval/evaluate.py"].encode())},
                       {"path": "eval/metrics.py", "sha256": sha(files["eval/metrics.py"].encode())}],
            "editable": ["policy/"],
            "command": {"argv_template": ["/usr/bin/python3", "-ISB", "{snapshot}/policy/run.py", "--seed", "{seed}",
                                          "--run_name", "{run_id}"],
                        "slots": {"seed": "[0-9]{1,6}", "run_id": "R[0-9]{3,}"},
                        "env": {"CUDA_VISIBLE_DEVICES": ""}},
            "environment": {"isaaclab": "2.3.2", "torch": "2.7.0+cu128"},
            "seeds": {"train": [1, 2, 3], "eval": [101]}, "budget": {"runs": 2, "gpu_hours": 1.0},
            "expires": EXPIRES, "approved_by": "human", "approved_at": "2026-12-14T23:00:00+09:00"}
        self.write_approval()
        self.ledger = self.store / "budget.jsonl"
        self.ledger.write_text("")
        os.chmod(self.ledger, 0o644)
        self.snapshot = td / "runs" / "R001" / "src"
        self.snapshot.parent.mkdir(parents=True)
        cc.export_commit(self.repo, self.commit, self.snapshot)
        self.run_p = td / "R001.json"
        self.write_run()

    def tearDown(self):
        for dirpath, _, _ in os.walk(self.td):
            os.chmod(dirpath, 0o755)
        self._td.cleanup()

    # -- helpers --------------------------------------------------------------
    def write_approval(self, raw=None):
        p = self.store / "approval.json"
        p.write_text(raw if raw is not None else json.dumps(self.approval, indent=2))
        os.chmod(p, 0o644)
        self.a_sha = sha(p.read_bytes())

    def write_run(self, **over):
        run = {"schema": "run/1", "run_id": "R001", "task_id": "T201", "project": "toy", "kind": "train",
               "approval_sha256": self.a_sha, "snapshot_commit": self.commit,
               "snapshot_tree": sh(self.repo, "rev-parse", f"{self.commit}^{{tree}}"),
               "argv": argv_for(), "env": {"CUDA_VISIBLE_DEVICES": ""},
               "environment": {"isaaclab": "2.3.2", "torch": "2.7.0+cu128"},
               "seeds": [1], "reservation": {"runs": 1, "gpu_hours": 0.5}, "launch": None, "outcome": None}
        run.update(over)
        self.run_p.write_text(json.dumps(run, indent=2))
        return run

    def check(self, phase="reserve", now=None):
        return cc.check(phase, self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                        trusted_uid=UID, now=now or NOW)

    def reserve(self):
        with open(self.ledger, "a") as f:
            f.write(self.check("reserve")["ledger_line"] + "\n")

    def rejects(self, expect, phase="reserve", now=None):
        with self.assertRaises(cc.Reject) as cm:
            self.check(phase, now)
        self.assertIn(expect, str(cm.exception))

    def new_snapshot(self, name):
        c = sh(self.repo, "rev-parse", "HEAD")
        snap = self.td / "runs" / name / "src"
        snap.parent.mkdir(parents=True)
        cc.export_commit(self.repo, c, snap)
        self.snapshot = snap
        self.write_run(snapshot_commit=c, snapshot_tree=sh(self.repo, "rev-parse", f"{c}^{{tree}}"))


class FGate2a(Gate):
    def test_valid_reserve_then_launch(self):
        line = json.loads(self.check("reserve")["ledger_line"])
        self.assertEqual((line["kind"], line["run_id"], line["approval_sha256"], line["run_sha256"]),
                         ("reserve", "R001", self.a_sha, sha(self.run_p.read_bytes())))
        self.rejects("not reserved exactly once", "launch")
        self.reserve()
        self.assertTrue(self.check("launch")["ok"])
        self.rejects("reused RUN ID", "reserve")

    def test_reservation_bound_to_exact_packet(self):
        self.reserve()
        self.write_run(reservation={"runs": 1, "gpu_hours": 0.5}, task_id="T999")
        self.rejects("not reserved exactly once for this exact packet", "launch")

    def test_argv_slot_value_outside_regex(self):
        self.write_run(argv=argv_for(seed="1; rm -rf ~"))
        self.rejects("does not match slot seed")

    def test_seed_kind_separation(self):
        self.write_run(argv=argv_for(seed="101"), seeds=[101])
        self.rejects("seeds not in the approved train list")
        self.write_run(argv=argv_for(seed="101"), seeds=[101], kind="eval")
        self.check()
        self.write_run(argv=argv_for(seed="2"))
        self.rejects("seed slot must equal the packet's single seed")

    def test_repeated_slot_must_be_consistent(self):
        self.approval["command"]["argv_template"] += ["--again", "{seed}"]
        self.write_approval()
        self.write_run(argv=argv_for() + ["--again", "2"])
        self.rejects("inconsistent values")

    def test_extra_or_changed_argv(self):
        self.write_run(argv=argv_for() + ["--headless"])
        self.rejects("argv length")
        self.write_run(argv=argv_for(script="{snapshot}/eval/evaluate.py"))
        self.rejects("differs from the approved template element")

    def test_run_id_slot_must_match_packet(self):
        self.write_run(argv=argv_for(rid="R002"))
        self.rejects("run_id slot differs")

    def test_frozen_helper_changed(self):
        (self.repo / "eval" / "metrics.py").write_text("M = 2\n")
        sh(self.repo, "commit", "-qam", "tamper")
        self.new_snapshot("R001b")
        self.rejects("frozen file changed: eval/metrics.py")

    def test_change_outside_editable(self):
        (self.repo / "README.md").write_text("x\n")
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-qm", "outside")
        self.new_snapshot("R001c")
        self.rejects("change outside editable surface: README.md")

    def test_commit_must_name_snapshot_tree(self):
        self.write_run(snapshot_commit=sh(self.repo, "rev-parse", "HEAD~1"))
        self.rejects("snapshot_commit does not name snapshot_tree")

    def test_contract_changed(self):
        self.approval["contract_sha256"] = "0" * 64
        self.write_approval()
        self.write_run()
        self.rejects("contract digest mismatch")

    def test_approval_digest_mismatch_expiry_and_unsigned(self):
        self.write_run(approval_sha256="0" * 64)
        self.rejects("approval digest mismatch")
        self.write_run()
        self.rejects("approval expired", now=NOW + dt.timedelta(days=31))
        self.approval["approved_by"] = "PENDING-HUMAN"
        self.write_approval()
        self.write_run()
        self.rejects("not signed off")

    def test_budget_runs_and_hours(self):
        self.reserve()
        self.write_run(run_id="R002", argv=argv_for(rid="R002"), reservation={"runs": 1, "gpu_hours": 0.25})
        self.reserve()
        self.write_run(run_id="R003", argv=argv_for(rid="R003"), reservation={"runs": 1, "gpu_hours": 0.1})
        self.rejects("budget exhausted")
        self.ledger.write_text("")
        self.write_run(reservation={"runs": 1, "gpu_hours": 1.5})
        self.rejects("budget exhausted")

    def test_ledger_transitions_and_types(self):
        self.reserve()
        first = json.loads(self.ledger.read_text().splitlines()[0])
        rel = dict(first, kind="release")
        with open(self.ledger, "a") as f:
            f.write(json.dumps(rel) + "\n" + json.dumps(rel) + "\n")
        self.rejects("illegal transition")
        self.ledger.write_text(json.dumps(dict(first, runs=True)) + "\n")
        self.rejects("ledger line 1 invalid")
        self.ledger.write_text(json.dumps(dict(first, kind="release")) + "\n")
        self.rejects("illegal transition")
        self.ledger.write_text(json.dumps(first) + "\n" + json.dumps(dict(first, kind="release", gpu_hours=0.1)) + "\n")
        self.rejects("release must equal the reservation")

    def test_overage_blocks_further_reservations(self):
        self.reserve()
        first = json.loads(self.ledger.read_text().splitlines()[0])
        with open(self.ledger, "a") as f:
            f.write(json.dumps(dict(first, kind="consume", gpu_hours=0.9)) + "\n")
        self.write_run(run_id="R002", argv=argv_for(rid="R002"), reservation={"runs": 1, "gpu_hours": 0.2})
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

    def test_environment_and_env_mismatch(self):
        self.write_run(environment={"isaaclab": "3.0.0", "torch": "2.7.0+cu128"})
        self.rejects("environment mismatch")
        self.write_run(env={"CUDA_VISIBLE_DEVICES": "0"})
        self.rejects("run env differs from the approved command env")

    def test_env_injection_denied(self):
        for k in ("LD_PRELOAD", "PYTHONPATH", "PATH", "GIT_DIR", "RESEARCH_RUN_ID"):
            self.write_run(env={k: "/x"})
            self.rejects(f"env variable not allowed: {k}")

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
        self.rejects("approval: not trusted")
        os.chmod(self.store / "approval.json", 0o644)
        os.chmod(self.ledger, 0o666)
        self.rejects("budget ledger: not trusted")

    def test_ledger_must_be_canonical(self):
        other = self.store / "other.jsonl"
        other.write_text("")
        with self.assertRaises(cc.Reject) as cm:
            cc.check("reserve", self.store / "approval.json", self.run_p, other, self.snapshot, self.repo,
                     trusted_uid=UID, now=NOW)
        self.assertIn("budget.jsonl beside the approval", str(cm.exception))

    def test_reused_packet_with_launch_record(self):
        self.write_run(launch={"pid": 1, "host": "h", "started_at": "2026-12-14T00:00:00+09:00"})
        self.rejects("already has launch/outcome")

    def test_finalize_consume_and_release(self):
        self.reserve()
        line = json.loads(cc.check("consume", self.store / "approval.json", self.run_p, self.ledger, self.snapshot,
                                   self.repo, trusted_uid=UID, now=NOW, actual_hours=0.4)["ledger_line"])
        self.assertEqual((line["kind"], line["gpu_hours"], line["run_sha256"]), ("consume", 0.4, sha(self.run_p.read_bytes())))
        with open(self.ledger, "a") as f:
            f.write(json.dumps(line) + "\n")
        with self.assertRaises(cc.Reject):
            cc.check("release", self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                     trusted_uid=UID, now=NOW)

    def test_finalize_allowed_after_expiry_but_launch_is_not(self):
        self.reserve()
        late = NOW + dt.timedelta(days=31)
        self.rejects("approval expired", phase="launch", now=late)
        out = cc.check("release", self.store / "approval.json", self.run_p, self.ledger, self.snapshot,
                       self.repo, trusted_uid=UID, now=late)
        self.assertEqual(json.loads(out["ledger_line"])["kind"], "release")

    def test_precision_and_disjoint_seeds(self):
        self.write_run(reservation={"runs": 1, "gpu_hours": 0.0001})
        self.rejects("at most 3 decimals")
        self.approval["seeds"]["eval"] = [1]
        self.write_approval()
        self.write_run()
        self.rejects("must be disjoint")

    def test_builtin_not_expanded_inside_slot_values(self):
        import research_launch as rlm
        tpl = ["/usr/bin/python3", "{snapshot}/x.py", "--name", "{run_id}"]
        out = rlm.resolve(["/usr/bin/python3", "{snapshot}/x.py", "--name", "{snapshot}"], tpl, "/S", "/D")
        self.assertEqual(out, ["/usr/bin/python3", "/S/x.py", "--name", "{snapshot}"])

    def test_bool_reservation_rejected(self):
        self.write_run(reservation={"runs": True, "gpu_hours": 0.5})
        self.rejects("reservation must be runs=1")

    def test_cli_refuses_user_owned_store(self):
        code = cc.main(["check", "--phase", "reserve", "--approval", str(self.store / "approval.json"), "--run",
                        str(self.run_p), "--budget", str(self.ledger), "--snapshot", str(self.snapshot),
                        "--repo", str(self.repo)])
        self.assertEqual(code, 1)


class GitParity(Gate):
    def test_tree_id_matches_git_for_tricky_layouts(self):
        for k, v in {"a.b/x": "1", "a/x": "2", "a-b": "3", "bin.dat": None, "exe.sh": "#!/bin/sh\n"}.items():
            p = self.repo / k
            p.parent.mkdir(parents=True, exist_ok=True)
            if v is None:
                p.write_bytes(bytes(range(256)))
            else:
                p.write_text(v)
        os.chmod(self.repo / "exe.sh", 0o755)
        (self.repo / "empty_dir").mkdir()
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-qm", "tricky")
        c = sh(self.repo, "rev-parse", "HEAD")
        out = self.td / "export"
        tree = cc.export_commit(self.repo, c, out)
        self.assertEqual(tree, sh(self.repo, "rev-parse", "HEAD^{tree}"))
        (out / "empty_dir").mkdir()
        self.assertEqual(cc.tree_id(cc.snapshot_files(out, None)), tree)

    def test_export_ignores_archive_attributes(self):
        (self.repo / ".gitattributes").write_text("eval/* export-ignore\n")
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-qm", "attrs")
        out = self.td / "export2"
        cc.export_commit(self.repo, sh(self.repo, "rev-parse", "HEAD"), out)
        self.assertTrue((out / "eval" / "metrics.py").is_file())

    def test_export_refuses_existing_destination(self):
        with self.assertRaises(FileExistsError):
            cc.export_commit(self.repo, self.commit, self.snapshot)


class SchemaExamples(unittest.TestCase):
    def test_examples(self):
        ex = ROOT / "schemas" / "examples"
        cc.validate_approval(cc.loads((ex / "valid" / "approval.json").read_text()))
        cc.validate_run(cc.loads((ex / "valid" / "run.json").read_text()))
        cc.parse_ledger((ex / "valid" / "budget.jsonl").read_text())
        for name in ("approval.duplicate-key.json", "approval.nan.json", "approval.absolute-path.json",
                     "approval.escaping-path.json"):
            with self.assertRaises(cc.Reject, msg=name):
                cc.validate_approval(cc.loads((ex / "invalid" / name).read_text()))


class FGate2b(Gate):
    def test_edit_original_checkout_after_sealing(self):
        (self.repo / "policy" / "net.py").write_text("W = 666\n")
        (self.repo / "eval" / "metrics.py").write_text("M = 666\n")
        sh(self.repo, "commit", "-qam", "post-seal edit")
        self.assertTrue(self.check()["ok"])  # sealed copy unaffected; identity = sealed tree


class FGate2c(Gate):
    def test_concurrent_reservations_for_last_slot_via_documented_pipeline(self):
        self.approval["budget"]["runs"] = 1
        self.write_approval()
        procs = []
        for rid in ("R001", "R002"):
            p = self.td / f"{rid}.json"
            self.write_run(run_id=rid, argv=argv_for(rid=rid))
            p.write_text(self.run_p.read_text())
            inner = ["/usr/bin/python3", "-ISB", "-c", RUNNER.format(mod="contract_check"), "check", "--phase",
                     "reserve", "--approval", str(self.store / "approval.json"), "--run", str(p), "--budget",
                     str(self.ledger), "--snapshot", str(self.snapshot), "--repo", str(self.repo)]
            q = " ".join("'" + a.replace("'", "'\\''") + "'" for a in inner)
            # Same shape as PROTECTED_OPS §3(c), with `tee -a` standing in for `sudo tee -a`.
            script = (f'line=$({q}); [ "$(printf "%s\\n" "$line" | wc -l)" -eq 1 ]; '
                      f'printf "%s\\n" "$line" | tee -a "{self.ledger}" >/dev/null; '
                      f'tail -n 1 "{self.ledger}" | grep -qxF "$line"')
            procs.append(subprocess.Popen(["/usr/bin/flock", str(self.ledger), "/bin/bash", "-euo", "pipefail",
                                           "-c", script], stderr=subprocess.DEVNULL))
        codes = sorted(p.wait() for p in procs)
        lines = [ln for ln in self.ledger.read_text().splitlines() if ln]
        self.assertEqual(codes[0], 0)
        self.assertNotEqual(codes[1], 0)
        self.assertEqual(len(lines), 1)


class Launch(Gate):
    def args(self, runs_root):
        return ["--approval", str(self.store / "approval.json"), "--run", str(self.run_p), "--budget",
                str(self.ledger), "--snapshot", str(self.snapshot), "--repo", str(self.repo),
                "--runs-root", str(runs_root)]

    def launch(self, runs_root, env=None):
        return subprocess.run(["/usr/bin/python3", "-ISB", "-c", RUNNER.format(mod="research_launch"),
                               *self.args(runs_root)], capture_output=True, timeout=60,
                              env=env or {"PATH": "/usr/bin:/bin", "PYTHONPATH": "/evil"})

    def test_launch_requires_reservation(self):
        r = self.launch(self.td / "out")
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.td / "out" / "toy" / "R001").exists())

    def test_launch_execs_verified_argv_in_run_dir(self):
        self.reserve()
        r = self.launch(self.td / "out")
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        run_dir = self.td / "out" / "toy" / "R001"
        self.assertEqual((run_dir / "out.txt").read_text(), "R001")  # ambient PYTHONPATH not inherited
        rec = json.loads((run_dir / "launch.json").read_text())
        self.assertEqual(rec["argv"][2], str(self.snapshot) + "/policy/run.py")
        self.assertEqual(rec["run_sha256"], sha(self.run_p.read_bytes()))
        self.assertNotIn("PYTHONPATH", rec["env_names"])
        self.assertEqual(self.launch(self.td / "out").returncode, 1)  # same RUN: claim exists

    def test_packet_replaced_after_validation_is_not_executed(self):
        self.reserve()
        original = cc.check
        evil = json.loads(self.run_p.read_text())
        evil["argv"][2] = "{snapshot}/eval/evaluate.py"

        def check_then_swap(*a, **kw):
            out = original(*a, **kw)
            self.run_p.write_text(json.dumps(evil))
            return out
        rl.cc.check = check_then_swap
        try:
            ns = rl.argparse.Namespace(approval=str(self.store / "approval.json"), run=str(self.run_p),
                                       budget=str(self.ledger), snapshot=str(self.snapshot), repo=str(self.repo),
                                       runs_root=str(self.td / "out"))
            argv, _, _ = rl.prepare(ns, UID)
        finally:
            rl.cc.check = original
        self.assertEqual(argv[2], str(self.snapshot) + "/policy/run.py")

    def test_exec_failure_is_recorded(self):
        self.approval["command"]["argv_template"][0] = "/nonexistent/python"
        self.write_approval()
        self.write_run(argv=["/nonexistent/python"] + argv_for()[1:])
        self.reserve()
        r = self.launch(self.td / "out")
        self.assertEqual(r.returncode, 127)
        self.assertTrue((self.td / "out" / "toy" / "R001" / "launch_failed.json").is_file())


if __name__ == "__main__":
    unittest.main()
