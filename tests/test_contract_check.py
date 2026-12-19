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
            "environment": {"simulator": "2.3.2", "torch": "2.7.0+cu128"},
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
               "environment": {"simulator": "2.3.2", "torch": "2.7.0+cu128"},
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
        self.write_run(environment={"simulator": "3.0.0", "torch": "2.7.0+cu128"})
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

    def finalize(self, phase, hours=None, now=None):
        return cc.check(phase, self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                        trusted_uid=UID, now=now or NOW, actual_hours=hours)

    def test_units_grid_bounds_and_overflow(self):
        for bad in (1e-10, 0.0001, 0.0004, 0.4004, 2e6, 1e308, -1.0):
            with self.assertRaises(cc.Reject, msg=bad):
                cc.units(bad, "x")
        self.assertEqual([cc.units(x, "x") for x in (0.001, 0.1, 0.5, 2, 999999.999)], [1, 100, 500, 2000, 999999999])
        self.assertEqual(cc.units(0, "x", allow_zero=True), 0)
        with self.assertRaises(cc.Reject):
            cc.units(0, "x")
        with self.assertRaises(cc.Reject):  # off-grid amount in a stored ledger line
            cc.parse_ledger(json.dumps({"schema": "budget/1", "kind": "reserve", "run_id": "R009", "approval_sha256": "a" * 64,
                                        "run_sha256": "b" * 64, "runs": 1, "gpu_hours": 0.0004,
                                        "at": "2026-12-14T00:00:00+09:00"}) + "\n")

    def test_finalize_shares_full_reservation_binding(self):
        # a stored reserve for this packet but a different approval digest / amount cannot be finalized
        line = json.loads(self.check("reserve")["ledger_line"])
        for field, value in (("approval_sha256", "c" * 64), ("gpu_hours", 0.25)):
            bad = dict(line, **{field: value})
            self.ledger.write_text(json.dumps(bad) + "\n")
            for phase, h in (("release", None), ("consume", 0.1), ("launch", None)):
                with self.assertRaises(cc.Reject, msg=(field, phase)):
                    self.finalize(phase, h)

    def test_release_frees_exact_reservation_and_takes_no_hours(self):
        self.reserve()
        with self.assertRaises(cc.Reject):
            self.finalize("release", 0.1)
        self.assertEqual(json.loads(self.finalize("release")["ledger_line"])["gpu_hours"], 0.5)
        with self.assertRaises(cc.Reject):
            self.finalize("consume")  # consume needs hours

    def test_late_consume_and_zero_usage(self):
        self.reserve()
        late = NOW + dt.timedelta(days=31)
        self.assertEqual(json.loads(self.finalize("consume", 0, now=late)["ledger_line"])["gpu_hours"], 0)
        with self.assertRaises(cc.Reject):
            self.finalize("consume", 0.0004)

    def test_unterminated_ledger_refused_for_every_phase(self):
        line = self.check("reserve")["ledger_line"]
        self.ledger.write_text(line)  # complete JSON, no newline: an interrupted append
        for phase, h in (("reserve", None), ("launch", None), ("release", None), ("consume", 0.1)):
            with self.assertRaises(cc.Reject, msg=phase) as cm:
                self.finalize(phase, h)
            self.assertIn("newline", str(cm.exception))

    def test_precision_and_disjoint_seeds(self):
        self.write_run(reservation={"runs": 1, "gpu_hours": 0.0001})
        self.rejects("at most 3 decimals")
        self.write_run(reservation={"runs": 1, "gpu_hours": 1e-10})
        self.rejects("at most 3 decimals")
        self.write_run(reservation={"runs": 1, "gpu_hours": 0})
        self.rejects("at least 0.001")
        self.approval["seeds"]["eval"] = [1]
        self.write_approval()
        self.write_run()
        self.rejects("must be disjoint")

    def test_builtin_not_expanded_inside_slot_values(self):
        import research_launch as rlm
        tpl = ["/usr/bin/python3", "{snapshot}/x.py", "--name", "{run_id}"]
        out = rlm.resolve(["/usr/bin/python3", "{snapshot}/x.py", "--name", "{snapshot}"], tpl, "/S", "/D")
        self.assertEqual(out, ["/usr/bin/python3", "/S/x.py", "--name", "{snapshot}"])

    def test_setuid_bit_in_snapshot_rejected(self):
        os.chmod(self.snapshot / "policy" / "net.py", 0o4644)
        self.rejects("setuid")

    def test_bool_reservation_rejected(self):
        self.write_run(reservation={"runs": True, "gpu_hours": 0.5})
        self.rejects("reservation must be runs=1")

    def test_cli_refuses_user_owned_store(self):
        code = cc.main(["check", "--phase", "reserve", "--approval", str(self.store / "approval.json"), "--run",
                        str(self.run_p), "--budget", str(self.ledger), "--snapshot", str(self.snapshot),
                        "--repo", str(self.repo), "--expect-run-sha256", sha(self.run_p.read_bytes()),
                        "--expect-task", "T201", "--expect-commit", self.commit])
        self.assertEqual(code, 1)

    def test_cli_requires_expected_packet_digest_and_strict_hours(self):
        base = ["check", "--phase", "consume", "--approval", "a", "--run", "r", "--budget", "b", "--snapshot", "s",
                "--repo", "g"]
        ok = ["--expect-task", "T201", "--expect-commit", "c" * 40]
        for extra in ([], ["--expect-run-sha256", "XYZ"] + ok, ["--expect-run-sha256", "a" * 64, "--gpu-hours", "1e-3"] + ok,
                      ["--expect-run-sha256", "a" * 64, "--gpu-hours", "0.0001"] + ok,
                      ["--expect-run-sha256", "a" * 64],  # task and commit are required
                      ["--expect-run-sha256", "a" * 64, "--expect-task", "201", "--expect-commit", "c" * 40],
                      ["--expect-run-sha256", "a" * 64, "--expect-task", "T201", "--expect-commit", "HEAD"]):
            with self.assertRaises(SystemExit):
                cc.main(base + extra)

    def test_packet_bytes_must_match_expected_digest(self):
        with self.assertRaises(cc.Reject) as cm:
            cc.check("reserve", self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                     trusted_uid=UID, now=NOW, expect_run_sha256="0" * 64)
        self.assertIn("expected (reviewed) packet digest", str(cm.exception))
        cc.check("reserve", self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                 trusted_uid=UID, now=NOW, expect_run_sha256=sha(self.run_p.read_bytes()))

    def test_exact_decimal_units(self):
        D = cc.decimal.Decimal
        for bad in (0.0010000001, D("0.0010000001"), D("0.00100000000000000001"), 10 ** 401, D("1e999999"),
                    D("-0"), True, "1"):
            with self.assertRaises(cc.Reject, msg=repr(bad)):
                cc.units(bad, "x")
        with self.assertRaises(cc.Reject):
            cc.units(1e-10, "x", allow_zero=True)
        self.assertEqual(cc.units(D("0.001"), "x"), 1)
        self.assertEqual(cc.units(D("0.500"), "x"), 500)
        self.assertEqual(cc.loads('{"h": 0.00100000000000000001}')["h"], D("0.00100000000000000001"))
        self.assertEqual([cc.hours_out(m) for m in (0, 1, 420, 1000, 999999999)], [0, 0.001, 0.42, 1, 999999.999])

    def test_protected_paths_must_be_canonical(self):
        # pathlib already folds "." and repeated "/" (the folded Path is also what is opened);
        # ".." survives pathlib and must be refused
        for bad in ("rel/x", "/a/../b", "//a/b", "/a/b/../c"):
            with self.assertRaises(cc.Reject, msg=bad):
                cc.canonical_abs(cc.Path(bad), "x")
        with self.assertRaises(cc.Reject):
            cc.canonical_abs("/a/./b", "x")
        self.assertEqual(str(cc.canonical_abs(cc.Path("/var/lib/x"), "x")), "/var/lib/x")

    def test_nested_git_and_special_dir_bits_rejected(self):
        (self.snapshot / "policy" / ".git").mkdir()
        self.rejects(".git entry")
        os.rmdir(self.snapshot / "policy" / ".git")
        os.chmod(self.snapshot / "policy", 0o2755)
        self.rejects("setuid/setgid/sticky")
        os.chmod(self.snapshot / "policy", 0o755)

    def test_snapshot_root_special_bits_rejected(self):
        os.chmod(self.snapshot, 0o2755)
        self.rejects("snapshot root not sealed")
        os.chmod(self.snapshot, 0o0755)
        if os.stat(self.snapshot).st_mode & 0o7000:  # GNU semantics: clear explicitly
            subprocess.run(["/usr/bin/chmod", "00755", str(self.snapshot)], check=True)
        self.check("reserve")

    def test_exceptional_numeric_tokens_are_rejections(self):
        for raw in ('{"h": 1e9999999999999999999999}', '{"h": 1.5e-9999999999999999999999}', '{"h": ' + "9" * 5000 + '}'):
            with self.assertRaises(cc.Reject, msg=raw[:20]):
                cc.loads(raw)

    def test_task_and_commit_bound_from_the_same_bytes(self):
        def run(**kw):
            return cc.check("reserve", self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                            trusted_uid=UID, now=NOW, expect_run_sha256=sha(self.run_p.read_bytes()), **kw)
        run(expect_task="T201", expect_commit=self.commit)
        with self.assertRaises(cc.Reject) as cm:
            run(expect_task="T999", expect_commit=self.commit)
        self.assertIn("task_id differs", str(cm.exception))
        # a different commit object with the SAME tree: tree checks pass, the commit binding must not
        tree = sh(self.repo, "rev-parse", f"{self.commit}^{{tree}}")
        twin = subprocess.run(["/usr/bin/git", "-C", str(self.repo), "commit-tree", tree, "-m", "twin"], check=True,
                              capture_output=True, env=GITENV).stdout.decode().strip()
        self.assertNotEqual(twin, self.commit)
        self.write_run(snapshot_commit=twin)
        run(expect_task="T201", expect_commit=twin)  # consistent twin packet passes on its own terms
        with self.assertRaises(cc.Reject) as cm:
            run(expect_task="T201", expect_commit=self.commit)
        self.assertIn("snapshot_commit differs", str(cm.exception))

    def test_digest_checked_before_decoding(self):
        self.run_p.write_bytes(b"\xff not utf-8")
        with self.assertRaises(cc.Reject) as cm:
            cc.check("reserve", self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                     trusted_uid=UID, now=NOW, expect_run_sha256="0" * 64)
        self.assertIn("expected (reviewed) packet digest", str(cm.exception))

    def test_verify_ledger_cli(self):
        self.reserve()
        self.assertEqual(cc.main(["verify-ledger", "--budget", str(self.ledger)]), 0)
        self.ledger.write_text(self.ledger.read_text().rstrip("\n"))
        self.assertEqual(cc.main(["verify-ledger", "--budget", str(self.ledger)]), 1)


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


def documented_locked_append() -> str:
    """The exact LOCKED_APPEND body from docs/PROTECTED_OPS.md, with `sudo /usr/bin/tee` replaced by
    `/usr/bin/tee` (the only substitution), so the test exercises the documented program text."""
    doc = (ROOT / "docs" / "PROTECTED_OPS.md").read_text()
    body = doc.split("LOCKED_APPEND='", 1)[1].split("'\n", 1)[0]
    assert body.count("sudo /usr/bin/tee") == 1 and "sudo" not in body.replace("sudo /usr/bin/tee", "")
    return body.replace("sudo /usr/bin/tee", "/usr/bin/tee")


def documented_seal_gates() -> str:
    """The seal lines of PROTECTED_OPS §3(b) from the first type gate to the final publish, with
    `sudo ` removed, `-user root` mapped to the test user, and the chown line dropped (the only
    substitutions), for an unprivileged fixture."""
    # stable boundaries outside the commands under test: after the cp line, up to the stage removal
    doc = (ROOT / "docs" / "PROTECTED_OPS.md").read_text()
    lines = doc.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("sudo /usr/bin/cp -r ")) + 1
    end = next(i for i, ln in enumerate(lines) if i > start and ln.startswith('rm -rf "$STAGE"'))
    body = [ln for ln in lines[start:end] if not ln.startswith("sudo /usr/bin/chown ")]
    assert body[-1].startswith('sudo /usr/bin/chmod 00755 "$R"')  # the complete publish line is included
    return "\n".join(body).replace("sudo ", "").replace("-user root", "-user " + pwd_name()) + "\n"


def pwd_name():
    import pwd
    return pwd.getpwuid(os.getuid()).pw_name


class Seal(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.R = Path(self._td.name) / "R001"
        self.R.mkdir(mode=0o700)
        (self.R / "src" / "pkg").mkdir(parents=True)
        (self.R / "src" / "pkg" / "a.py").write_text("x\n")
        (self.R / "src" / "run.sh").write_text("#!/bin/sh\n")
        self.body = documented_seal_gates()

    def tearDown(self):
        subprocess.run(["/usr/bin/chmod", "-R", "u+rwx", self._td.name])
        self._td.cleanup()

    def seal(self, body=None):
        return subprocess.run(["/bin/bash", "-euo", "pipefail", "-c", 'R=$1\n' + (body or self.body), "_", str(self.R)],
                              capture_output=True, env={"PATH": "/usr/bin:/bin"})

    def fake(self, name, script):
        f = Path(self._td.name) / name
        f.write_text("#!/bin/sh\n" + script + "\n")
        os.chmod(f, 0o755)
        return str(f)

    def test_normalizes_special_bits_including_root_and_publishes(self):
        os.chmod(self.R / "src", 0o2775)
        os.chmod(self.R / "src" / "pkg", 0o2777)
        os.chmod(self.R / "src" / "run.sh", 0o4775)
        os.chmod(self.R / "src" / "pkg" / "a.py", 0o666)
        r = self.seal()
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        modes = {p: os.stat(self.R / p).st_mode & 0o7777 for p in ("", "src", "src/pkg", "src/run.sh", "src/pkg/a.py")}
        self.assertEqual(modes, {"": 0o755, "src": 0o755, "src/pkg": 0o755, "src/run.sh": 0o755, "src/pkg/a.py": 0o644})
        cc.snapshot_files(self.R / "src", os.getuid())  # the checker accepts the result

    def test_symlink_or_fifo_stops_before_publish(self):
        for make in (lambda: os.symlink("a.py", self.R / "src" / "pkg" / "l"),
                     lambda: os.mkfifo(self.R / "src" / "pkg" / "p")):
            make()
            r = self.seal()
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(os.stat(self.R).st_mode & 0o777, 0o700)  # still private
            for n in ("l", "p"):
                if os.path.lexists(self.R / "src" / "pkg" / n):
                    os.unlink(self.R / "src" / "pkg" / n)

    def test_failed_first_inspection_stops_the_block_there(self):
        # only the FIRST find fails (no output, exit 7); every later command would succeed
        os.chmod(self.R / "src" / "pkg" / "a.py", 0o666)
        body = self.body.replace("/usr/bin/find", self.fake("find-fails", "exit 7"), 1)
        r = self.seal(body)
        self.assertEqual(r.returncode, 7, r.stderr.decode())
        self.assertEqual(os.stat(self.R / "src" / "pkg" / "a.py").st_mode & 0o777, 0o666)  # later chmods never ran
        self.assertEqual(os.stat(self.R).st_mode & 0o777, 0o700)

    def test_final_verification_gate_stops_publish(self):
        # the LAST find (verification) reports an offending entry; normalization has already run
        os.chmod(self.R / "src" / "pkg" / "a.py", 0o666)  # so reaching 0644 proves the chmod step ran
        i = self.body.rindex("/usr/bin/find")
        body = self.body[:i] + self.fake("find-reports", 'echo "$2"') + self.body[i + len("/usr/bin/find"):]
        r = self.seal(body)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(os.stat(self.R / "src" / "pkg" / "a.py").st_mode & 0o777, 0o644)
        self.assertEqual(os.stat(self.R).st_mode & 0o777, 0o700)


class FGate2c(Gate):
    def setUp(self):
        super().setUp()
        self.tdir = self.td / "tools"  # stands in for /usr/local/lib/research-harness
        self.tdir.mkdir()
        (self.tdir / "contract_check.py").write_text(RUNNER.format(mod="contract_check") + "\n")
        self.body = documented_locked_append()

    def locked(self, run_p, *phase, tdir=None):
        # same outer invocation as PROTECTED_OPS: flock, env -i PATH=/usr/bin:/bin, bash -euo pipefail -c BODY
        args = ["--approval", str(self.store / "approval.json"), "--run", str(run_p), "--budget", str(self.ledger),
                "--snapshot", str(self.snapshot), "--repo", str(self.repo),
                "--expect-run-sha256", sha(run_p.read_bytes()), "--expect-task", "T201",
                "--expect-commit", self.commit]
        return subprocess.Popen(["/usr/bin/flock", str(self.ledger), "/usr/bin/env", "-i", "PATH=/usr/bin:/bin",
                                 "/bin/bash", "-euo", "pipefail", "-c", self.body,
                                 "_", str(tdir or self.tdir), str(self.ledger), *phase, *args],
                                stderr=subprocess.DEVNULL)

    def test_guards_stop_empty_multiline_and_failing_producers(self):
        for name, prog in (("empty", "pass"), ("multi", "print('a'); print('b')"),
                           ("fail", "import sys; print('{}'); sys.exit(1)")):
            d = self.td / f"fake-{name}"
            d.mkdir()
            (d / "contract_check.py").write_text(prog + "\n")
            self.assertNotEqual(self.locked(self.run_p, "--phase", "reserve", tdir=d).wait(), 0, name)
            self.assertEqual(self.ledger.read_text(), "", name)

    def test_successful_release_through_documented_pipeline(self):
        self.assertEqual(self.locked(self.run_p, "--phase", "reserve").wait(), 0)
        self.assertEqual(self.locked(self.run_p, "--phase", "release").wait(), 0)
        self.assertEqual([(e["kind"], e["gpu_hours"]) for e in self.lines()], [("reserve", 0.5), ("release", 0.5)])

    def test_every_documented_block_passes_bash_syntax_check(self):
        doc = (ROOT / "docs" / "PROTECTED_OPS.md").read_text()
        blocks = [b.split("\n```", 1)[0] for b in doc.split("```bash\n")[1:]]
        self.assertGreaterEqual(len(blocks), 5)
        for b in blocks:
            r = subprocess.run(["/bin/bash", "-n"], input=b.encode(), capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr.decode())

    def lines(self):
        return [json.loads(ln) for ln in self.ledger.read_text().splitlines() if ln]

    def test_concurrent_reservations_for_last_slot_via_documented_pipeline(self):
        self.approval["budget"]["runs"] = 1
        self.write_approval()
        procs = []
        for rid in ("R001", "R002"):
            p = self.td / f"{rid}.json"
            self.write_run(run_id=rid, argv=argv_for(rid=rid))
            p.write_text(self.run_p.read_text())
            procs.append(self.locked(p, "--phase", "reserve"))
        codes = sorted(p.wait() for p in procs)
        self.assertEqual(codes[0], 0)
        self.assertNotEqual(codes[1], 0)
        self.assertEqual(len(self.lines()), 1)
        self.assertTrue(self.ledger.read_text().endswith("\n"))

    def test_documented_finalize_forms_and_refusals_append_nothing(self):
        self.assertEqual(self.locked(self.run_p, "--phase", "reserve").wait(), 0)
        self.assertNotEqual(self.locked(self.run_p, "--phase", "release", "--gpu-hours", "0.1").wait(), 0)
        self.assertNotEqual(self.locked(self.run_p, "--phase", "consume", "--gpu-hours", "0.0004").wait(), 0)
        self.assertEqual(len(self.lines()), 1)  # refusals produce no output and append nothing
        self.assertEqual(self.locked(self.run_p, "--phase", "consume", "--gpu-hours", "0.42").wait(), 0)
        self.assertNotEqual(self.locked(self.run_p, "--phase", "release").wait(), 0)  # finalized once
        self.assertEqual([(e["kind"], e["gpu_hours"]) for e in self.lines()], [("reserve", 0.5), ("consume", 0.42)])


class Launch(Gate):
    def args(self, runs_root):
        return ["--approval", str(self.store / "approval.json"), "--run", str(self.run_p), "--budget",
                str(self.ledger), "--snapshot", str(self.snapshot), "--repo", str(self.repo),
                "--runs-root", str(runs_root), "--expect-run-sha256", sha(self.run_p.read_bytes()),
                "--expect-task", "T201", "--expect-commit", self.commit]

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

    def test_receipt_and_cwd_follow_the_created_directory(self):
        self.reserve()
        ns = rl.argparse.Namespace(approval=str(self.store / "approval.json"), run=str(self.run_p),
                                   budget=str(self.ledger), snapshot=str(self.snapshot), repo=str(self.repo),
                                   runs_root=str(self.td / "out"),
                                   expect_run_sha256=sha(self.run_p.read_bytes()), expect_task="T201",
                                   expect_commit=self.commit)
        _, _, run_dir, dfd = rl.prepare(ns, UID)
        try:
            moved = run_dir.with_name("moved")
            os.rename(run_dir, moved)
            os.mkdir(run_dir)  # an impostor at the old path
            rl.write_new(dfd, "probe.json", {})
            self.assertTrue((moved / "probe.json").is_file())
            self.assertTrue((moved / "launch.json").is_file())
            self.assertEqual(os.listdir(run_dir), [])
        finally:
            os.close(dfd)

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
                                       runs_root=str(self.td / "out"),
                                   expect_run_sha256=sha(self.run_p.read_bytes()), expect_task="T201",
                                   expect_commit=self.commit)
            argv, _, _, dfd = rl.prepare(ns, UID)
            os.close(dfd)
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


class Dependency(Gate):
    """D-027: a gitlink is a user-managed dependency: not exported or sealed, but it must be at its
    gitlink and clean when a run is reserved or launched; a changed pin is a change outside the
    editable surface."""

    def setUp(self):
        super().setUp()
        self.dep_src = self.td / "dep-src"
        self.dep_src.mkdir()
        sh(self.dep_src, "init", "-q")
        (self.dep_src / "lib").mkdir()
        (self.dep_src / "lib" / "__init__.py").write_text("X = 1\n")
        (self.dep_src / "tool.sh").write_text("#!/bin/sh\n")
        os.chmod(self.dep_src / "tool.sh", 0o755)
        (self.dep_src / ".gitignore").write_text("*.usd\n__pycache__/\n")
        sh(self.dep_src, "add", "-A")
        sh(self.dep_src, "commit", "-q", "-m", "dep")
        sh(self.repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(self.dep_src), "dep")
        sh(self.repo, "commit", "-q", "-m", "add dep")
        self.dep = self.repo / "dep"
        self.pin = sh(self.dep, "rev-parse", "HEAD")
        self.approval["base_tree"] = self.base_tree = sh(self.repo, "rev-parse", "HEAD^{tree}")
        self.write_approval()
        (self.repo / "policy" / "net.py").write_text("W = 2\n")
        sh(self.repo, "commit", "-qam", "edit policy")
        self.commit = sh(self.repo, "rev-parse", "HEAD")
        snap = self.td / "runs" / "R001b" / "src"
        snap.parent.mkdir(parents=True)
        cc.export_commit(self.repo, self.commit, snap)
        self.snapshot = snap
        self.write_run(snapshot_commit=self.commit, snapshot_tree=sh(self.repo, "rev-parse", "HEAD^{tree}"))

    def test_clean_pin_passes_and_is_recorded_not_exported(self):
        out = self.check("reserve")
        self.assertEqual(out["dependencies"], [{"path": "dep", "checkout": str(self.dep), "gitlink": self.pin,
                                                 "head": self.pin, "clean": True}])
        self.assertFalse((self.snapshot / "dep").exists())
        self.assertTrue((self.snapshot / ".gitmodules").is_file())
        (self.dep / "lib" / "x.usd").write_text("generated")  # ignored output is outside the claim
        self.check("reserve")

    def test_head_differs_from_gitlink(self):
        (self.dep / "lib" / "__init__.py").write_text("X = 2\n")
        sh(self.dep, "commit", "-qam", "moved")
        self.rejects("differs from the recorded gitlink")

    def test_modified_deleted_mode_staged_and_untracked(self):
        cases = [
            (lambda: (self.dep / "lib" / "__init__.py").write_text("X = 9\n"), "modified tracked file"),
            (lambda: os.chmod(self.dep / "tool.sh", 0o644), "modified tracked file"),
            (lambda: (self.dep / "lib" / "__init__.py").unlink(), "deleted tracked file"),
            (lambda: ((self.dep / "new.py").write_text("1\n"), sh(self.dep, "add", "new.py")), "staged changes"),
            (lambda: (self.dep / "new.py").write_text("1\n"), "untracked file"),
        ]
        for act, msg in cases:
            with self.subTest(msg=msg):
                act()
                self.rejects(msg)
                self.rejects(msg, phase="launch")
                sh(self.dep, "reset", "-q", "--hard")
                sh(self.dep, "clean", "-qfd")
                os.chmod(self.dep / "tool.sh", 0o755)
                self.check("reserve")

    def test_finalize_does_not_depend_on_the_checkout(self):
        self.reserve()
        (self.dep / "lib" / "__init__.py").write_text("X = 9\n")
        self.rejects("modified tracked file", phase="launch")
        out = cc.check("consume", self.store / "approval.json", self.run_p, self.ledger, self.snapshot, self.repo,
                       trusted_uid=UID, now=NOW, actual_hours=0)
        self.assertEqual((out["phase"], out["dependencies"]), ("consume", []))

    def test_changed_pin_is_outside_editable_surface(self):
        (self.dep / "lib" / "__init__.py").write_text("X = 2\n")
        sh(self.dep, "commit", "-qam", "moved")
        sh(self.repo, "add", "dep")
        sh(self.repo, "commit", "-q", "-m", "bump dep")
        self.new_snapshot("R001c")
        self.rejects("gitlink added, removed or changed versus the approved base: dep")

    def test_pin_change_refused_even_inside_an_editable_prefix_or_with_an_identical_tree(self):
        self.approval["editable"] = ["policy/", "dep"]
        self.write_approval()
        self.write_run(snapshot_commit=self.commit, snapshot_tree=sh(self.repo, "rev-parse", "HEAD^{tree}"))
        self.check("reserve")  # the unchanged pin still passes
        sh(self.dep, "commit", "-q", "--allow-empty", "-m", "same tree, new commit")
        sh(self.repo, "add", "dep")
        sh(self.repo, "commit", "-q", "-m", "bump dep (identical tree)")
        self.new_snapshot("R001d")
        self.rejects("gitlink added, removed or changed versus the approved base: dep")

    def test_dependency_files_in_snapshot_rejected(self):
        os.chmod(self.snapshot, 0o755)
        (self.snapshot / "dep").mkdir()
        (self.snapshot / "dep" / "lib.py").write_text("X = 1\n")
        self.rejects("sealed snapshot tree hash differs")

    def test_symlinked_or_missing_checkout(self):
        moved = self.td / "dep-moved"
        os.rename(self.dep, moved)
        os.symlink(moved, self.dep)
        self.rejects("symlink in path")
        os.unlink(self.dep)
        self.dep.mkdir()
        self.rejects("not checked out")

    def test_export_requires_a_clean_pinned_dependency(self):
        (self.dep / "lib" / "__init__.py").write_text("X = 9\n")
        with self.assertRaises(cc.Reject):
            cc.export_commit(self.repo, self.commit, self.td / "runs" / "exp")
        self.assertFalse((self.td / "runs" / "exp").exists())

    def test_launch_receipt_records_dependencies(self):
        self.reserve()
        r = subprocess.run(["/usr/bin/python3", "-ISB", "-c", RUNNER.format(mod="research_launch"),
                            "--approval", str(self.store / "approval.json"), "--run", str(self.run_p),
                            "--budget", str(self.ledger), "--snapshot", str(self.snapshot), "--repo", str(self.repo),
                            "--runs-root", str(self.td / "out"), "--expect-run-sha256", sha(self.run_p.read_bytes()),
                            "--expect-task", "T201", "--expect-commit", self.commit],
                           capture_output=True, timeout=60, env={"PATH": "/usr/bin:/bin"})
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        rec = json.loads((self.td / "out" / "toy" / "R001" / "launch.json").read_text())
        self.assertEqual(rec["dependencies"][0]["gitlink"], self.pin)

    def test_launch_to_entry_binds_the_verified_checkout(self):
        """Integrated: research_launch passes the checked dependency to sealed_entry; an approved --dep
        that names another checkout of the dependency (at another commit) is refused before the script."""
        other = self.td / "dep-other"
        subprocess.run(["/usr/bin/git", "clone", "-q", str(self.dep_src), str(other)], check=True, env=GITENV,
                       capture_output=True)
        (other / "lib" / "__init__.py").write_text("X = 'other commit'\n")
        sh(other, "commit", "-qam", "another commit")
        self.assertNotEqual(sh(other, "rev-parse", "HEAD"), self.pin)
        entry = str(ROOT / "scripts" / "sealed_entry.py")
        (self.repo / "policy" / "run.py").write_text("import lib\nopen('out.txt', 'w').write(lib.__file__)\n")
        sh(self.repo, "commit", "-qam", "use lib")
        self.commit = sh(self.repo, "rev-parse", "HEAD")
        for n, (dep, code) in enumerate(((self.dep, 0), (other, 3))):
            with self.subTest(dep=str(dep)):
                tmpl = ["/usr/bin/python3", "-I", entry, "--src", ".", "--dep", str(dep), "--check", "lib",
                        "--", "policy/run.py", "--seed", "{seed}", "--run_name", "{run_id}"]
                self.approval["command"]["argv_template"] = tmpl
                self.write_approval()
                self.new_snapshot(f"E{n}")
                rid = f"R00{n + 5}"
                self.write_run(run_id=rid, snapshot_commit=self.commit,
                               snapshot_tree=sh(self.repo, "rev-parse", "HEAD^{tree}"),
                               argv=[a.replace("{seed}", "1").replace("{run_id}", rid) for a in tmpl])
                self.reserve()
                out = self.td / f"out{n}"
                r = subprocess.run(["/usr/bin/python3", "-ISB", "-c", RUNNER.format(mod="research_launch"),
                                    "--approval", str(self.store / "approval.json"), "--run", str(self.run_p),
                                    "--budget", str(self.ledger), "--snapshot", str(self.snapshot),
                                    "--repo", str(self.repo), "--runs-root", str(out),
                                    "--expect-run-sha256", sha(self.run_p.read_bytes()), "--expect-task", "T201",
                                    "--expect-commit", self.commit],
                                   capture_output=True, timeout=60, env={"PATH": "/usr/bin:/bin"})
                self.assertEqual(r.returncode, code, r.stderr.decode())
                run_dir = out / "toy" / rid
                if code == 0:
                    self.assertTrue((run_dir / "out.txt").read_text().startswith(str(self.dep)))
                    rec = json.loads((run_dir / "imports.json").read_text())
                    self.assertEqual(rec["modules"]["lib"]["gitlink"], self.pin)
                else:
                    self.assertIn("not inside a dependency checkout verified", r.stderr.decode())
                    self.assertFalse((run_dir / "out.txt").exists())
