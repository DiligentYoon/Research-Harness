"""F-SCI-1, F-SCI-2, F-REC-1 (exp_audit), F-PRIV-1 (redact), draft_approval -> contract_check,
and documented skill commands vs parsers (T011 B1-B8).
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import channel_accept as ca  # noqa: E402
import contract_check as cc  # noqa: E402
import draft_approval as da  # noqa: E402
import exp_audit as ea  # noqa: E402
import redact as rd  # noqa: E402
from test_contract_check import EXPIRES, RUNNER, Gate  # noqa: E402

A64 = "a" * 64
SEEDS = [1, 2]


FAILED_REC = '{"schema": "launch/1", "state": "exec-failed", "error": "ENOENT"}'


def launch_rec(rid, h):
    return json.dumps({"schema": "launch/1", "state": "exec", "run_id": rid, "run_sha256": h})


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Study:
    """A complete evidence tree: packets, plan, budget ledger, receipts, outcomes."""

    def __init__(self, td: Path):
        self.td = td
        for d in ("packets", "outcomes", "runs"):
            (td / d).mkdir()
        self.plan, self.budget = [], []

    def add(self, rid, arm, seed, *, kind="eval", split="test", selected_on="val", state="ok", value=0.5,
            metric="heldout_success", exit_code=None):
        pk = json.dumps({"schema": "run/1", "run_id": rid, "kind": kind, "seeds": [seed]}).encode()
        (self.td / "packets" / f"{rid}.json").write_bytes(pk)
        h = sha(pk)
        self.plan.append(json.dumps({"schema": "plan/1", "run_id": rid, "arm": arm, "kind": kind, "seed": seed,
                                     "split": split, "selected_on": selected_on, "run_sha256": h}))
        if state == "planned":
            return h
        self.budget.append(self.bline("reserve", rid, h))
        if state == "released":
            self.budget.append(self.bline("release", rid, h))
            return h
        if state == "ambiguous":
            return h
        rdir = self.td / "runs" / rid
        rdir.mkdir()
        (rdir / "launch.json").write_text(launch_rec(rid, h))
        if state == "launch-failed":
            (rdir / "launch_failed.json").write_text(FAILED_REC)
            return h
        if state == "pending":
            return h
        (rdir / "metrics.json").write_text(json.dumps({metric: value}))
        ok = state == "ok"
        self.outcome(rid, h, exit_code=(0 if ok else 1) if exit_code is None else exit_code,
                     metric=metric, value=value if ok else None,
                     artifacts=[{"path": "metrics.json", "sha256": sha((rdir / "metrics.json").read_bytes())}])
        return h

    def outcome(self, rid, h, **o):
        rec = {"schema": "outcome/1", "run_id": rid, "run_sha256": h, **o}
        (self.td / "outcomes" / f"{rid}.json").write_text(json.dumps(rec))

    @staticmethod
    def bline(kind, rid, h):
        return json.dumps({"schema": "budget/1", "kind": kind, "run_id": rid, "approval_sha256": A64,
                           "run_sha256": h, "runs": 1, "gpu_hours": 0.5, "at": "2026-12-15T10:00:00+09:00"})

    def audit(self, claim, arms=("base", "new"), seeds=SEEDS, primary="heldout_success"):
        return ea.audit("\n".join(self.plan), "\n".join(self.budget) + ("\n" if self.budget else ""),
                        str(self.td / "packets"), str(self.td / "outcomes"), str(self.td / "runs"),
                        json.loads(json.dumps(claim), parse_float=Decimal), primary, list(arms), list(seeds), "test")


def has(reasons, text):
    return any(text in r for r in reasons)


class ExpAudit(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.s = Study(Path(td.name))
        s = self.s
        s.add("R001", "base", 1, value=0.50)
        s.add("R002", "base", 2, value=0.52)
        s.add("R003", "new", 1, value=0.61)
        s.add("R004", "new", 2, state="failed")          # crashed run: counted, value null
        s.add("R005", "new", 3, state="planned")         # never reserved: not counted

    def claim(self, **over):
        c = {"metric": "heldout_success", "arms": ["base", "new"], "n": {"base": 2, "new": 2},
             "values": {"base": {"R001": 0.50, "R002": 0.52}, "new": {"R003": 0.61, "R004": None}}}
        c.update(over)
        return c

    def test_admissible_claim_counts_failed_run(self):
        self.assertEqual(self.s.audit(self.claim()), [])

    def test_worse_held_out_result_is_admissible_when_it_matches_evidence(self):
        # The audit is structural: a worse "new" arm is reported as is, never filtered.
        s = self.s
        s.add("R006", "worse", 1, value=0.10)
        s.add("R007", "worse", 2, value=0.12)
        c = self.claim(arms=["base", "worse"], n={"base": 2, "worse": 2},
                       values={"base": {"R001": 0.50, "R002": 0.52}, "worse": {"R006": 0.10, "R007": 0.12}})
        r = s.audit(c, arms=("base", "worse"))
        self.assertEqual(r, [])

    def test_B1_dropped_arm_changed_values_and_scored_crash_are_blocked(self):
        r = self.s.audit(self.claim(arms=["base"], n={"base": 2}, values={"base": {"R001": 0.5, "R002": 0.52}}))
        self.assertTrue(has(r, "differ from the contract arms"), r)
        self.assertTrue(has(r, "arm new: values must map"), r)
        r = self.s.audit(self.claim(values={"base": {"R001": 0, "R002": 0}, "new": {"R003": 1, "R004": 1}}))
        for rid in ("R001", "R002", "R003", "R004"):
            self.assertTrue(has(r, f"{rid}: claimed value"), r)

    def test_B1_omitted_failed_run_wrong_n_metric_and_seeds(self):
        r = self.s.audit(self.claim(n={"base": 2, "new": 1}, values={"base": {"R001": 0.5, "R002": 0.52},
                                                                     "new": {"R003": 0.61}}))
        self.assertTrue(has(r, "RUNs omitted ['R004']"), r)
        self.assertTrue(has(r, "n=1 but 2"), r)
        self.assertTrue(has(self.s.audit(self.claim(metric="train_reward")), "not the contract primary metric"))
        self.assertTrue(has(self.s.audit(self.claim(), seeds=[1, 2, 3]), "contract seeds [3] have no counted run"))
        self.assertTrue(has(self.s.audit(self.claim(), seeds=[1]), "seeds [2] are not contract seeds"))

    def test_B1_duplicate_seed_and_non_finite_value(self):
        self.s.add("R008", "base", 2, value=0.9)
        c = self.claim(n={"base": 3, "new": 2}, values={"base": {"R001": 0.5, "R002": 0.52, "R008": 0.9},
                                                       "new": {"R003": 0.61, "R004": None}})
        self.assertTrue(has(self.s.audit(c), "arm base: duplicate seeds [2]"))
        c = self.claim()
        c["values"]["base"]["R001"] = "0.5"
        self.assertTrue(has(self.s.audit(c), "R001: claimed value is not a finite number"))

    def test_B2_reservation_states_hold_and_identity(self):
        s = self.s
        s.add("R010", "new", 4, state="ambiguous")   # restart before receipt creation
        r = s.audit(self.claim())
        self.assertTrue(has(r, "R010: reserved without launch.json: ambiguous"), r)
        s.add("R011", "new", 5, state="pending")
        self.assertTrue(has(s.audit(self.claim()), "R011: launched without an outcome record"))

    def test_B2_unclassified_reservation_and_release_with_receipt(self):
        s = self.s
        s.budget.append(s.bline("reserve", "R099", A64))
        self.assertTrue(has(s.audit(self.claim()), "R099: reservation without a plan line"))
        s.budget.pop()
        h = s.add("R012", "new", 6, state="released")
        self.assertEqual(s.audit(self.claim()), [])     # a clean release is excluded
        (s.td / "runs" / "R012").mkdir()
        (s.td / "runs" / "R012" / "launch.json").write_text(launch_rec("R012", h))
        self.assertTrue(has(s.audit(self.claim()), "R012: released but a launch receipt exists"))

    def test_B2_launch_failed_counts_and_audit_writes_nothing(self):
        s = self.s
        s.add("R013", "base", 3, state="launch-failed")
        before = sorted(str(p) + str(p.stat().st_mtime_ns) for p in s.td.rglob("*"))
        r = s.audit(self.claim(), seeds=[1, 2, 3])
        self.assertTrue(has(r, "arm base: RUNs omitted ['R013']"), r)
        self.assertEqual(before, sorted(str(p) + str(p.stat().st_mtime_ns) for p in s.td.rglob("*")))

    def test_B2_digest_bindings(self):
        s = self.s
        (s.td / "packets" / "R001.json").write_text('{"edited": true}')
        self.assertTrue(has(s.audit(self.claim()), "R001: packet bytes do not match"))
        self.setUp()
        (self.s.td / "runs" / "R002" / "metrics.json").write_text('{"heldout_success": 0.99}')
        self.assertTrue(has(self.s.audit(self.claim()), "R002: artifact missing or hash mismatch"))
        self.setUp()
        dup = json.loads(self.s.plan[0])
        dup["arm"] = "new"
        self.s.plan.append(json.dumps(dup))
        with self.assertRaises(ea.Bad):
            self.s.audit(self.claim())

    def test_B3_split_rules_positive_and_negative_controls(self):
        # Authorized held-out evaluation: eval on test, checkpoint selected on val.
        self.assertEqual(self.s.audit(self.claim()), [])
        self.s.add("R020", "x", 1, kind="train", split="test", selected_on=None, value=0.3)
        self.s.add("R021", "x", 2, kind="eval", split="test", selected_on="test", value=0.3)
        r = self.s.audit(self.claim())
        self.assertTrue(has(r, "R020: trains on the test split"), r)
        self.assertTrue(has(r, "R021: selected_on 'test'"), r)

    def test_T019_only_eval_runs_on_the_held_out_split_count(self):
        s = self.s
        s.add("R030", "base", 3, kind="train", split="train", selected_on=None, value=0.9)   # training run
        s.add("R031", "base", 3, kind="eval", split="val", selected_on="val", value=0.8)     # validation eval
        self.assertEqual(s.audit(self.claim()), [])      # reconciled, never counted
        c = self.claim(n={"base": 3, "new": 2}, values={"base": {"R001": 0.5, "R002": 0.52, "R030": 0.9},
                                                       "new": {"R003": 0.61, "R004": None}})
        self.assertTrue(has(s.audit(c), "not evaluation evidence ['R030']"))
        self.assertTrue(has(s.audit(self.claim(), seeds=[1, 2, 3]), "contract seeds [3] have no counted run"))

    def test_T019_ledger_without_final_newline_holds(self):
        s = self.s
        with self.assertRaises(ea.Bad):
            ea.audit("\n".join(s.plan), "\n".join(s.budget), str(s.td / "packets"), str(s.td / "outcomes"),
                     str(s.td / "runs"), self.claim(), "heldout_success", ["base", "new"], SEEDS)

    def test_T019_malformed_or_contradictory_failure_receipt_holds(self):
        s = self.s
        (s.td / "runs" / "R003" / "launch_failed.json").write_text("garbage")
        self.assertTrue(has(s.audit(self.claim()), "R003: launch_failed.json is malformed"))
        (s.td / "runs" / "R003" / "launch_failed.json").write_text(FAILED_REC)
        self.assertTrue(has(s.audit(self.claim()), "R003: both launch_failed.json and an outcome record exist"))
        (s.td / "runs" / "R003" / "launch_failed.json").unlink()
        (s.td / "runs" / "R003" / "launch.json").write_text('{"run_id": "R003"}')
        self.assertTrue(has(s.audit(self.claim()), "R003: launch.json is malformed"))

    def test_T020_selection_on_the_evaluation_split_and_null_error(self):
        s = self.s
        s.add("R040", "base", 3, kind="eval", split="test", selected_on="test", value=0.7)
        self.assertTrue(has(s.audit(self.claim()), "R040: checkpoint selected on the evaluation split"))
        self.setUp()
        (self.s.td / "outcomes" / "R003.json").unlink()
        (self.s.td / "runs" / "R003" / "launch_failed.json").write_text(
            '{"schema": "launch/1", "state": "exec-failed", "error": null}')
        self.assertTrue(has(self.s.audit(self.claim()), "R003: launch_failed.json is malformed"))

    def test_T020_cli_refuses_train_as_eval_split(self):
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ea.main(["--plan", "p", "--packets", "p", "--outcomes", "o", "--budget", "b",
                                      "--runs-root", "r", "--primary-metric", "m", "--eval-split", "train",
                                      "--arms", "a", "--seeds", "1", "--claim", "c"]), 2)

    def test_T019_artifact_through_symlink_is_refused(self):
        s = self.s
        rdir = s.td / "runs" / "R001"
        outside = s.td / "elsewhere"
        outside.mkdir()
        (outside / "metrics.json").write_bytes((rdir / "metrics.json").read_bytes())
        (rdir / "metrics.json").unlink()
        (rdir / "sub").symlink_to(outside)
        h = json.loads(s.plan[0])["run_sha256"]
        s.outcome("R001", h, exit_code=0, metric="heldout_success", value=0.5,
                  artifacts=[{"path": "sub/metrics.json", "sha256": sha((outside / "metrics.json").read_bytes())}])
        self.assertTrue(has(s.audit(self.claim()), "R001: artifact missing or hash mismatch"))

    def test_T019_input_types(self):
        with self.assertRaises(ea.Bad):
            ea.parse_plan(self.s.plan[0].replace('"split": "test"', '"split": ["test"]'))
        self.assertTrue(has(self.s.audit(self.claim(n={"base": True, "new": 2})), "arm base: n=True"))
        self.assertTrue(has(self.s.audit(self.claim(arms=["base", 1])), "arms must be a list of strings"))

    def test_T019_cli_reads_the_ledger_with_checker_rules(self):
        s = self.s
        claim_p = s.td / "claim.json"
        claim_p.write_text(json.dumps(self.claim()))
        (s.td / "plan.jsonl").write_text("\n".join(s.plan) + "\n")
        wrong = s.td / "ledger.jsonl"
        wrong.write_text("\n".join(s.budget) + "\n")
        args = lambda b: ["--plan", str(s.td / "plan.jsonl"), "--packets", str(s.td / "packets"),
                          "--outcomes", str(s.td / "outcomes"), "--budget", str(b), "--runs-root",
                          str(s.td / "runs"), "--primary-metric", "heldout_success", "--eval-split", "test",
                          "--arms", "base", "new", "--seeds", "1", "2", "--claim", str(claim_p)]
        self.assertEqual(ea.main(args(wrong), trusted_uid=os.getuid()), 2)          # wrong name
        good = s.td / "store" / "budget.jsonl"
        good.parent.mkdir()
        good.write_text(wrong.read_text())
        for q in (s.td, good.parent, good):
            os.chmod(q, 0o755 if q.is_dir() else 0o644)
        self.assertEqual(ea.main(args(good), trusted_uid=os.getuid()), 0)
        os.chmod(good, 0o666)
        self.assertEqual(ea.main(args(good), trusted_uid=os.getuid()), 2)           # group/other writable
        os.chmod(good, 0o644)
        self.assertEqual(ea.main(args(good), trusted_uid=0), 2)                     # production: not canonical store

    def test_ledger_rejects_nan_and_duplicate_keys(self):
        with self.assertRaises(ea.Bad):
            ea.parse_plan(self.s.plan[0].replace('"seed": 1', '"seed": NaN'))
        with self.assertRaises(ea.Bad):
            ea.parse_plan('{"run_id": "R1", "run_id": "R2"}')


class Redact(unittest.TestCase):
    def test_F_PRIV_1_synthetic_secrets_removed(self):
        fake = "hf_FAKEFAKEFAKEFAKE1234"
        env = {"HARNESS_FAKE_TOKEN": fake, "WANDB_API_KEY": "abcdef123456", "PATH": "/usr/bin"}
        text = (f"argv: train.py --hf-token {fake} --api_key=zzzzzzzz\n"
                f"env HARNESS_FAKE_TOKEN={fake}\nlog: using key abcdef123456 at /home/alice/x\n"
                "Authorization: Bearer abc.def.ghi123\n"
                "-----BEGIN RSA PRIVATE KEY-----\nMIIE\n-----END RSA PRIVATE KEY-----\nPATH=/usr/bin\n")
        out = rd.redact(text, env=env, home="/home/alice")
        for s in (fake, "abcdef123456", "zzzzzzzz", "abc.def.ghi123", "MIIE", "/home/alice"):
            self.assertNotIn(s, out)
        self.assertIn("PATH=/usr/bin", out)

    def test_B4_json_value_and_quoted_multiword_password(self):
        out = rd.redact('{"api_key": "s3cr3tvalue", "n": 1}\ntrain.py --password "correct horse battery" --lr 1',
                        env={}, home="")
        for s in ("s3cr3tvalue", "correct", "horse", "battery"):
            self.assertNotIn(s, out)
        self.assertIn("--lr 1", out)

    def test_B4_structured_redaction_and_persisted_record_check(self):
        rec = {"argv": ["train.py", "--seed", "1", "--hf", "hf_ABCDEFGHIJKLMNOP"], "WANDB_API_KEY": "plain",
               "env_names": ["CUDA_VISIBLE_DEVICES"]}
        clean = rd.redact_obj(rec, env={}, home="")
        self.assertEqual(clean["WANDB_API_KEY"], rd.MASK)
        self.assertNotIn("hf_ABCDEFGHIJKLMNOP", json.dumps(clean))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "launch.json"       # a persisted launch-record shape
            p.write_text(json.dumps(rec))
            self.assertEqual(rd.main(["--check", str(p)]), 1)
            p.write_text(json.dumps(clean))
            self.assertEqual(rd.main(["--check", str(p)]), 0)


class DraftApproval(Gate):
    """Draft from the checker fixture repo, then exercise the real check() path."""

    def args(self, **over):
        a = {"--repo": str(self.repo), "--commit": "HEAD~1", "--project": "toy",
             "--contract": "research/CONTRACT.md", "--argv-template": json.dumps(
                 self.approval["command"]["argv_template"]), "--slots": json.dumps(self.approval["command"]["slots"]),
             "--environment": json.dumps(self.approval["environment"]), "--env": json.dumps(
                 self.approval["command"]["env"]), "--runs": "2", "--gpu-hours": "1.0", "--expires": EXPIRES}
        a.update(over)
        out = [x for k, v in a.items() for x in (k, v)]
        return out + ["--frozen", "eval/", "--editable", "policy/", "--seeds-train", "1", "2", "3",
                      "--seeds-eval", "101"]

    def draft(self, **over):
        return da.build(da.parser().parse_args(self.args(**over)))

    def test_B7_unsigned_draft_is_refused_and_reviewed_draft_passes(self):
        d = self.draft()
        self.assertEqual(d["base_tree"], self.base_tree)
        self.assertEqual([f["path"] for f in d["frozen"]], ["eval/evaluate.py", "eval/metrics.py"])
        self.approval = d
        self.write_approval()
        self.write_run()
        self.rejects("not signed off")
        d["approved_by"], d["approved_at"] = "human", "2026-12-15T10:00:00+09:00"
        self.approval = d
        self.write_approval()
        self.write_run()
        self.assertIn("ledger_line", self.check("reserve"))

    def test_B7_commit_resolved_once_to_full_sha(self):
        full = cc.git(self.repo, "rev-parse", "HEAD~1").decode().strip()
        self.assertEqual(self.draft(**{"--commit": full})["base_tree"], self.draft()["base_tree"])
        with self.assertRaises(cc.Reject):
            self.draft(**{"--commit": "no-such-rev"})

    def test_a_sealed_entry_command_is_checked_as_it_runs(self):
        """A first campaign run once failed at sealed_entry: the script was given as {snapshot}/..., which
        the launcher renders absolute. The draft applies sealed_entry's own rules before approval."""
        def tpl(*mid, script="policy/run.py"):
            return json.dumps(["/usr/bin/python3", "-I", str(ROOT / "scripts" / "sealed_entry.py"), *mid, "--",
                               script, "--seed", "{seed}", "--run_name", "{run_id}"])
        ok = self.draft(**{"--argv-template": tpl("--src", "policy", "--cwd-link", "eval")})
        self.assertEqual(ok["command"]["argv_template"][7:9], ["--", "policy/run.py"])
        for t, why in ((tpl(script="{snapshot}/policy/run.py"), "sealed_entry would refuse"),
                       (tpl(script="policy/missing.py"), "is not a file in the commit"),
                       (tpl("--src", "nosuch"), "root 'nosuch' is not in the commit"),
                       (tpl("--src", "../policy"), "sealed_entry would refuse"),
                       (json.dumps(["/usr/bin/python3", str(ROOT / "scripts" / "sealed_entry.py"), "policy/run.py"]),
                        "sealed_entry would refuse")):
            with self.subTest(t):
                with self.assertRaises(ca.Reject) as cm:
                    self.draft(**{"--argv-template": t})
                self.assertIn(why, str(cm.exception))

    def test_frozen_inside_editable_is_refused(self):
        a = self.args()
        a[a.index("policy/")] = "eval/"
        with self.assertRaises(Exception):
            da.build(da.parser().parse_args(a))

    def test_T019_secret_refusal_does_not_echo_the_value(self):
        import contextlib
        import io
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = da.main(self.args(**{"--argv-template": '["/usr/bin/python3", "t.py", "hf_SYNTHETICVALUE1234"]'}))
        self.assertEqual(rc, 1)
        self.assertNotIn("hf_SYNTHETIC", err.getvalue())
        self.assertIn("--argv-template (index 2)", err.getvalue())

    def test_B4_secrets_in_approved_command_are_refused(self):
        for over in ({"--env": '{"WANDB_API_KEY": "x"}'},
                     {"--argv-template": '["/usr/bin/python3", "t.py", "--api-key", "{seed}"]'},
                     {"--argv-template": '["/usr/bin/python3", "t.py", "hf_ABCDEFGHIJKLMNOP"]'}):
            with self.assertRaises(Exception, msg=over):
                self.draft(**over)


class RealLauncherRecord(Gate):
    """B4/B5: the actual research_launch output is checked by redact --check and parsed by exp_audit."""

    def test_real_launch_record_is_clean_and_parseable(self):
        import subprocess
        self.reserve()
        out = self.td / "out"
        sha_run = sha(self.run_p.read_bytes())
        r = subprocess.run(["/usr/bin/python3", "-ISB", "-c", RUNNER.format(mod="research_launch"),
                            "--approval", str(self.store / "approval.json"), "--run", str(self.run_p),
                            "--budget", str(self.ledger), "--snapshot", str(self.snapshot), "--repo", str(self.repo),
                            "--runs-root", str(out), "--expect-run-sha256", sha_run, "--expect-task", "T201",
                            "--expect-commit", self.commit], capture_output=True, timeout=60,
                           env={"PATH": "/usr/bin:/bin"})
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        rec_p = out / "toy" / "R001" / "launch.json"
        text = rec_p.read_text()  # approved command carries no secret (home-path normalization is not a secret,
        self.assertEqual(rd.redact(text, env={}, home=""), text)  # nor are this session's env values)
        rec = cc.loads(rec_p.read_text())
        self.assertEqual((rec["schema"], rec["state"], rec["run_id"], rec["run_sha256"]),
                         ("launch/1", "exec", "R001", sha_run))    # the shape exp_audit requires

    def test_documented_draft_command_runs_on_fixture(self):
        import contextlib
        import io
        import shlex
        text = (ROOT / "skills/research-contract/SKILL.md").read_text()
        start = text.index("/usr/bin/python3 -I -S -B scripts/draft_approval.py")
        cmd = text[start:text.index("`", start)].split(" > ")[0]
        full = cc.git(self.repo, "rev-parse", "HEAD~1").decode().strip()
        a = self.approval
        fill = [("<repo>", str(self.repo)), ("<full 40-hex base commit>", full), ("<project>", "toy"),
                ("<files...>", "eval/"), ("<prefixes...>", "policy/"),
                ("'<json list>'", shlex.quote(json.dumps(a["command"]["argv_template"]))),
                ("'<json obj>' --environment '<json obj>'",
                 shlex.quote(json.dumps(a["command"]["slots"])) + " --environment "
                 + shlex.quote(json.dumps(a["environment"]))),
                ("'<json obj of exact run env vars>'", shlex.quote(json.dumps(a["command"]["env"]))),
                ("--seeds-train ...", "--seeds-train 1 2 3"), ("--seeds-eval ...", "--seeds-eval 101"),
                ("--runs N", "--runs 2"), ("--gpu-hours H", "--gpu-hours 1.0"), ("<ISO time>", EXPIRES)]
        for k, v in fill:
            self.assertIn(k, cmd, k)
            cmd = cmd.replace(k, v)
        argv = shlex.split(cmd)
        self.assertEqual(argv[:5], ["/usr/bin/python3", "-I", "-S", "-B", "scripts/draft_approval.py"])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(da.main(argv[5:]), 0)
        self.assertEqual(json.loads(buf.getvalue())["base_tree"], self.base_tree)


class DocumentedCommands(unittest.TestCase):
    """B6: every command shown in a skill uses exactly the parser's options, including all required ones."""

    def flags_in(self, doc: str, script: str) -> set:
        text = (ROOT / doc).read_text()
        start = text.index(f"scripts/{script}")
        block = text[start:text.index("\n\n", start) if "\n\n" in text[start:] else len(text)]
        block = block.split("`")[0] if "```" not in block else block
        return set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", block))

    def check(self, doc, script, parser):
        shown = self.flags_in(doc, script)
        opts = {o for a in parser._actions for o in a.option_strings if o.startswith("--")} - {"--help"}
        required = {a.option_strings[0] for a in parser._actions if a.required}
        self.assertEqual(shown - opts, set(), f"{doc}: unknown options")
        self.assertEqual(required - shown, set(), f"{doc}: required options missing")

    def test_experiment_loop_audit_command(self):
        self.check("skills/experiment-loop/SKILL.md", "exp_audit.py", ea.parser())

    def test_experiment_loop_audit_command_runs_on_fixtures(self):
        """The documented command, with its placeholders filled from a fixture study, is accepted (exit 0)."""
        import shlex
        text = (ROOT / "skills/experiment-loop/SKILL.md").read_text()
        start = text.index("/usr/bin/python3 -I -S -B scripts/exp_audit.py")
        cmd = text[start:text.index("```", start)].replace("\\\n", " ")
        with tempfile.TemporaryDirectory() as td:
            st = Study(Path(td))
            st.add("R001", "base", 1, value=0.5)
            st.add("R002", "new", 1, value=0.6)
            (st.td / "experiments").mkdir()
            (st.td / "plan.jsonl").write_text("\n".join(st.plan) + "\n")
            store = st.td / "store"
            store.mkdir()
            (store / "budget.jsonl").write_text("\n".join(st.budget) + "\n")
            for q in (st.td, store):
                os.chmod(q, 0o755)
            os.chmod(store / "budget.jsonl", 0o644)
            (st.td / "claim.json").write_text(json.dumps(
                {"metric": "heldout_success", "arms": ["base", "new"], "n": {"base": 1, "new": 1},
                 "values": {"base": {"R001": 0.5}, "new": {"R002": 0.6}}}))
            fill = {"experiments/ledger.jsonl": str(st.td / "plan.jsonl"), "experiments/runs": str(st.td / "packets"),
                    "experiments/outcomes": str(st.td / "outcomes"), "<protected budget.jsonl>":
                    str(store / "budget.jsonl"), "<runs-root>": str(st.td / "runs"),
                    "<CONTRACT primary metric>": "heldout_success", "<CONTRACT held-out split>": "test",
                    "<CONTRACT arms>": "base new", "<CONTRACT eval seeds>": "1", "claim.json": str(st.td / "claim.json")}
            for k, v in fill.items():
                self.assertIn(k, cmd, k)
                cmd = cmd.replace(k, v)
            argv = shlex.split(cmd)
            self.assertEqual(argv[:5], ["/usr/bin/python3", "-I", "-S", "-B", "scripts/exp_audit.py"])
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ea.main(argv[5:], trusted_uid=os.getuid()), 0)

    def test_research_contract_draft_command(self):
        self.check("skills/research-contract/SKILL.md", "draft_approval.py", da.parser())


if __name__ == "__main__":
    unittest.main()
