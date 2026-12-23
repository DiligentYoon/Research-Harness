"""F-AUTO-* unit fixtures (D-040): auto_launch.py, exp_audit.py --auto-ledger, review_run.py --kind discussion.

Root ownership cannot be created without sudo, so tests inject Config(trusted_uid = the test user's uid)
with temporary approval, runs and lock locations, a fake nvidia-smi, and a toy job in place of a GPU
job. Jobs run in the real job sandbox (bwrap); the tests are skipped where bwrap is missing.
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import contextlib
import datetime as dt
import fcntl
import hashlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import auto_launch as al  # noqa: E402
import exp_audit as ea  # noqa: E402
import review_run as rr  # noqa: E402

from test_contract_check import GITENV, TEST_ROOT, sh, sha  # noqa: E402

UID = os.getuid()
NOW = dt.datetime.now().astimezone()
LATER = (NOW + dt.timedelta(days=30)).isoformat(timespec="seconds")
HAVE_BWRAP = os.path.exists(al.BWRAP)

# The toy job: --mode ok | fail | sleep:<s> | ignore_term:<s> | probe. Writes out.json in its job dir.
RUN_PY = r'''
import json, os, signal, socket, sys, time
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
mode, _, arg = a["--mode"].partition(":")
out = {"run": os.environ["RESEARCH_RUN_ID"], "seed": a["--seed"], "split": a["--split"], "cwd": os.getcwd(),
       "net": open(os.path.join(os.environ["RESEARCH_SNAPSHOT"], "policy", "net.py")).read()}
if mode == "probe":
    try:
        s = socket.create_connection(("192.0.2.1", 80), timeout=2)
        out["connect"] = "connected"
    except OSError as e:
        out["connect"] = type(e).__name__
    for target in (os.environ["HOME"], os.environ["RESEARCH_SNAPSHOT"]):
        try:
            open(os.path.join(target, "written-by-job"), "w").write("x")
            out.setdefault("wrote", []).append(target)
        except OSError:
            pass
    out["dev"] = sorted(os.listdir("/dev"))
    out["masked"] = {d: os.listdir(d) for d in ("/run", "/tmp", "/var/tmp")}
json.dump(out, open("out.json", "w"))
if mode == "fail":
    sys.exit(3)
if mode == "ignore_term":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if mode in ("sleep", "ignore_term"):
    time.sleep(float(arg))
'''

FAKE_SMI = "#!/bin/sh\ncat \"$(dirname \"$0\")/apps\" 2>/dev/null\nexit 0\n"


@unittest.skipUnless(HAVE_BWRAP, "bwrap is not installed")
class AutoBase(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        td = self.td = Path(self._td.name)
        os.chmod(td, 0o755)
        self.repo = td / "repo"
        self.repo.mkdir()
        sh(self.repo, "init", "-q")
        files = {"research/CONTRACT.md": "objective: toy\n", "eval/evaluate.py": "def score(x):\n    return x\n",
                 "policy/net.py": "W = 0\n", "policy/run.py": RUN_PY}
        for k, v in files.items():
            (self.repo / k).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / k).write_text(v)
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-q", "-m", "base")
        self.base_tree = sh(self.repo, "rev-parse", "HEAD^{tree}")
        self.commit = self.edit("policy/net.py", "W = 1\n")
        self.store = td / "approvals" / "toy"
        self.store.mkdir(parents=True)
        os.chmod(td / "approvals", 0o755)
        os.chmod(self.store, 0o755)
        self.approval = {
            "schema": "approval/1", "project": "toy", "contract_path": "research/CONTRACT.md",
            "contract_sha256": sha(files["research/CONTRACT.md"].encode()), "base_tree": self.base_tree,
            "frozen": [{"path": "eval/evaluate.py", "sha256": sha(files["eval/evaluate.py"].encode())}],
            "editable": ["policy/"],
            "command": {"argv_template": ["/usr/bin/python3", "-I", "-S", "-B", "{snapshot}/policy/run.py",
                                          "--seed", "{seed}", "--run_name", "{run_id}", "--split", "{split}",
                                          "--mode", "{mode}"],
                        "slots": {"seed": "[0-9]{1,6}", "run_id": "R[0-9]{3,}", "split": "(train|val|test)",
                                  "mode": "[a-z_]+(:[0-9.]+)?"},
                        "env": {"CUDA_VISIBLE_DEVICES": "0"}},
            "environment": {"framework": "1.0"},
            "seeds": {"train": [1, 2, 3, 4, 5], "eval": [101, 102]}, "budget": {"runs": 20, "gpu_hours": 1.0},
            "expires": LATER, "approved_by": "researcher", "approved_at": NOW.isoformat(timespec="seconds")}
        self.write_approval()
        self.grant = {"schema": "autonomy/1", "project": "toy", "campaign": "C001", "approval_sha256": self.a_sha,
                      "run_ids": {"from": 1, "to": 50}, "budget": {"runs": 10, "gpu_hours": 0.5},
                      "kill_grace_s": 5, "kinds": ["train", "eval"],
                      "slots": {"split": "(train|val)"}, "sandbox": {"rw_extra": [], "devices_extra": []},
                      "gpu_shared": False, "expires": LATER, "approved_by": "researcher",
                      "approved_at": NOW.isoformat(timespec="seconds")}
        self.write_grant()
        self.camp = td / "store" / "campaigns" / "C001"
        self.camp.mkdir(parents=True)
        self.runs_root = td / "runs"
        smi = td / "smi"
        smi.mkdir()
        (smi / "nvidia-smi").write_text(FAKE_SMI)
        (smi / "nvidia-smi").chmod(0o755)
        self.apps = smi / "apps"
        self.cfg = al.Config(trusted_uid=UID, approval_root=td / "approvals", gpu_lock=td / "gpu.lock",
                             nvidia_smi=str(smi / "nvidia-smi"), campaigns_root=td / "store" / "campaigns")

    def tearDown(self):
        with contextlib.suppress(Exception):
            self.call("wait")
        for dirpath, _, _ in os.walk(self.td):
            os.chmod(dirpath, 0o755)
        self._td.cleanup()

    # -- helpers --------------------------------------------------------------
    def edit(self, path, text):
        (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
        (self.repo / path).write_text(text)
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-q", "-m", f"edit {path}")
        return sh(self.repo, "rev-parse", "HEAD")

    def write_approval(self):
        p = self.store / "approval-1.json"
        if p.exists():
            p.unlink()
        p.write_text(json.dumps(self.approval, indent=2))
        os.chmod(p, 0o644)
        self.a_sha = sha(p.read_bytes())

    def write_grant(self):
        p = self.store / "autonomy-1.json"
        if p.exists():
            p.unlink()
        p.write_text(json.dumps(self.grant, indent=2))
        os.chmod(p, 0o644)

    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = al.main(list(argv), cfg=self.cfg)
        text = out.getvalue() or err.getvalue()
        return code, (json.loads(text) if text.strip() else {})

    def campaign_args(self):
        return ["--grant", str(self.store / "autonomy-1.json"), "--approval", str(self.store / "approval-1.json"),
                "--campaign-dir", str(self.camp), "--runs-root", str(self.runs_root)]

    def run_job(self, mode="ok", commit=None, kind="train", seed=1, split="val", max_s=None, arm="cand", it="I001",
                extra=()):
        limit = () if max_s is None else ("--max-s", str(max_s))
        return self.call("run", *self.campaign_args(), "--repo", str(self.repo), "--commit", commit or self.commit,
                         "--iteration", it, "--arm", arm, "--kind", kind, "--seed", str(seed), "--split", split,
                         *limit, "--slot", f"mode={mode}", *extra)

    def finish(self, rid):
        self.assertEqual(self.call("wait")[0], 0)
        return json.loads((self.runs_root / "toy" / rid / "finish.json").read_text())

    def ledger(self):
        p = self.camp / "budget.jsonl"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def job_out(self, rid):
        return json.loads((self.runs_root / "toy" / rid / "job" / "out.json").read_text())


class Run(AutoBase):
    def test_run_records_and_accounting(self):  # F-AUTO-BUD-1 (accounting), records
        code, out = self.run_job("ok")
        self.assertEqual(code, 0, out)
        rid = out["run_id"]
        self.assertEqual(rid, "R001")
        fin = self.finish(rid)
        self.assertEqual((fin["state"], fin["exit_code"]), ("exited", 0))
        rdir = self.runs_root / "toy" / rid
        launch = json.loads((rdir / "launch.json").read_text())
        self.assertEqual((launch["mode"], launch["run_id"], launch["state"]), ("auto", rid, "exec"))
        packet = (self.camp / "runs" / f"{rid}.json").read_bytes()
        self.assertEqual(launch["run_sha256"], sha(packet))
        self.assertEqual(json.loads(packet)["task_id"], "I001")
        plan = [json.loads(x) for x in (self.camp / "ledger.jsonl").read_text().splitlines()]
        self.assertEqual((plan[0]["arm"], plan[0]["split"], plan[0]["run_sha256"]), ("cand", "val", sha(packet)))
        led = self.ledger()
        self.assertEqual([e["kind"] for e in led], ["reserve", "consume"])
        self.assertEqual(led[0]["gpu_hours"], 0.5)  # no per-run cap: the whole remaining budget is reserved
        self.assertLessEqual(led[1]["gpu_hours"], led[0]["gpu_hours"])
        job = self.job_out(rid)
        self.assertEqual((job["net"], job["split"], job["cwd"]), ("W = 1\n", "val", str(rdir / "job")))
        self.assertFalse(os.access(rdir / "src" / "policy" / "net.py", os.W_OK))
        code, st = self.call("status", *self.campaign_args())
        self.assertEqual(code, 0)
        self.assertEqual(st["runs"][0]["state"], "finished")
        self.assertEqual(st["budget"]["runs_used"], 1)

    def test_failed_job_is_recorded(self):
        code, out = self.run_job("fail")
        self.assertEqual(code, 0)
        fin = self.finish(out["run_id"])
        self.assertEqual((fin["state"], fin["exit_code"]), ("exited", 3))
        self.assertEqual([e["kind"] for e in self.ledger()], ["reserve", "consume"])

    def test_timeout_kills_a_job_that_ignores_term(self):  # F-AUTO-TIME-1
        code, out = self.run_job("ignore_term:60", max_s=2)  # the lead's own limit for this run
        self.assertEqual(code, 0)
        fin = self.finish(out["run_id"])
        self.assertEqual(fin["state"], "timeout")
        self.assertLessEqual(fin["wall_s"], 2 + 5)  # SIGKILL 1 s before max_s + grace: inside the reservation
        self.assertGreaterEqual(fin["wall_s"], 2 + 5 - al.KILL_MARGIN_S - 0.2)
        led = self.ledger()
        self.assertEqual(led[1]["gpu_hours"] * 1000, al.milli_hours(fin["wall_s"]))
        self.assertLessEqual(led[1]["gpu_hours"], led[0]["gpu_hours"])

    def test_milli_hours_round_up(self):
        self.assertEqual([al.milli_hours(s) for s in (0, 3.6, 3.6004, 7.2, 3600)], [0, 1, 2, 2, 1000])

    def test_runs_root_is_pinned_by_the_campaign(self):  # recovery never looks in the wrong place
        code, out = self.run_job("ok")
        self.assertEqual(code, 0)
        self.finish(out["run_id"])
        args = [a for a in self.campaign_args()]
        i = args.index("--runs-root")
        code, st = self.call("status", *(args[:i] + args[i + 2:]))  # without --runs-root
        self.assertEqual((code, st["runs"][0]["state"]), (0, "finished"))
        code, err = self.call("status", *(args[:i + 1] + [str(self.td / "elsewhere")]))
        self.assertEqual(code, 1)
        self.assertIn("runs root", err["refused"])

    def test_plain_runs_root_pin_is_read(self):  # AU3 F6: the earlier plain-text pin
        self.camp.mkdir(parents=True, exist_ok=True)
        (self.camp / "runs_root").write_text(str(self.runs_root) + "\n")
        code, out = self.run_job("ok")
        self.assertEqual(code, 0, out)
        self.finish(out["run_id"])
        args = self.campaign_args()
        i = args.index("--runs-root")
        code, st = self.call("status", *(args[:i] + args[i + 2:]))
        self.assertEqual((code, st["runs"][0]["state"]), (0, "finished"))

    def test_runs_root_rules(self):  # AU2 F5 (exact path kept), F7 (never under a masked tree)
        self.runs_root = self.td / "runs "
        code, out = self.run_job("ok")
        self.assertEqual(code, 0, out)
        self.finish(out["run_id"])
        self.assertEqual(json.loads((self.camp / "runs_root").read_text())["runs_root"], str(self.td / "runs "))
        args = self.campaign_args()
        i = args.index("--runs-root")
        code, st = self.call("status", *(args[:i] + args[i + 2:]))
        self.assertEqual((code, st["runs"][0]["state"]), (0, "finished"))
        (self.camp / "runs_root").unlink()
        (self.td / "runs-alias").symlink_to("/var/tmp")  # AU3 F5: an alias into a masked tree
        self.runs_root = self.td / "runs-alias"
        code, out = self.run_job("ok", seed=2)
        self.assertEqual(code, 1)
        self.assertIn("masked", out["refused"])
        self.runs_root = Path("/var/tmp/autotest-runs")
        code, out = self.run_job("ok", seed=2)
        self.assertEqual(code, 1)
        self.assertIn("masked", out["refused"])

    def test_stop_during_the_export_starts_nothing(self):  # F9: STOP is checked again before reserving
        real = al.cc.export_commit

        def export_then_stop(*a, **k):
            tree = real(*a, **k)
            (self.camp / "STOP").write_text("")
            return tree
        al.cc.export_commit = export_then_stop
        try:
            code, out = self.run_job("ok")
        finally:
            al.cc.export_commit = real
        self.assertEqual(code, 4)
        self.assertIn("STOP", out["end"])
        self.assertEqual(self.ledger(), [])

    @unittest.skipUnless(any(Path("/dev").glob("nvidia[0-9]*")), "no GPU device on this host")
    def test_missing_nvidia_smi_on_a_gpu_host_refuses(self):  # F10
        self.cfg.nvidia_smi = str(self.td / "no-such-nvidia-smi")
        code, out = self.run_job("ok")
        self.assertEqual(code, 1)
        self.assertIn("cannot verify", out["refused"])

    def test_one_gpu_job_at_a_time(self):  # F-AUTO-SEQ-1, F-AUTO-GATE-2 (lock)
        code, out = self.run_job("sleep:3")
        self.assertEqual(code, 0)
        code, busy = self.run_job("ok", seed=2)
        self.assertEqual(code, 3)
        self.assertIn("gpu busy", busy["busy"])
        self.assertEqual(len(self.ledger()), 1)
        self.finish(out["run_id"])
        code, out2 = self.run_job("ok", seed=2)
        self.assertEqual(code, 0, out2)
        self.assertEqual(out2["run_id"], "R002")
        self.finish("R002")

    def test_foreign_gpu_process_blocks_unless_shared(self):  # F-AUTO-GATE-2 (researcher's process)
        self.apps.write_text("4242, python\n")
        code, out = self.run_job("ok")
        self.assertEqual(code, 3)
        self.assertEqual(self.ledger(), [])
        self.grant["gpu_shared"] = True
        self.write_grant()
        code, out = self.run_job("ok")
        self.assertEqual(code, 0, out)
        self.finish(out["run_id"])

    def test_budget_end_is_a_normal_end(self):  # F-AUTO-BUD-1
        self.grant["budget"] = {"runs": 10, "gpu_hours": 0.006}  # 6 mh = 21.6 s
        self.write_grant()
        for seed in (1, 2):
            code, out = self.run_job("ok", seed=seed)
            self.assertEqual(code, 0, out)
            self.finish(out["run_id"])
        led = self.ledger()
        spent = sum(round(e["gpu_hours"] * 1000) for e in led if e["kind"] == "consume")
        self.assertLessEqual(spent, 2)  # measured execution time is charged, not the reservations
        code, st = self.call("status", *self.campaign_args())
        self.assertEqual(round(st["budget"]["gpu_hours_used"] * 1000), spent)
        left_s = (6 - spent) * 3.6
        code, out = self.run_job("ignore_term:120", seed=3)  # runs longer than the budget allows
        self.assertEqual(code, 0, out)
        self.assertEqual(out["reserved_gpu_hours"] * 1000, 6 - spent)
        fin = self.finish(out["run_id"])
        self.assertEqual(fin["state"], "timeout")  # stopped when the remaining budget ran out
        self.assertLessEqual(fin["wall_s"], left_s)  # SIGTERM at left - grace, SIGKILL 1 s before the end
        self.assertGreaterEqual(fin["wall_s"], left_s - al.KILL_MARGIN_S - 0.3)
        led = self.ledger()
        self.assertLessEqual(sum(round(e["gpu_hours"] * 1000) for e in led if e["kind"] == "consume"), 6)
        code, out = self.run_job("ok", seed=4)
        self.assertEqual(code, 4)
        self.assertIn("budget exhausted", out["end"])
        self.assertEqual(self.ledger(), led)

    def test_reservation_never_exceeds_what_is_left(self):  # AU4 F1: integer budget arithmetic
        self.grant["budget"] = {"runs": 10, "gpu_hours": 0.021}
        self.write_grant()
        code, out = self.run_job("ok")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ledger()[0]["gpu_hours"], 0.021)
        self.finish(out["run_id"])

    def test_run_count_cap(self):
        self.grant["budget"] = {"runs": 1, "gpu_hours": 0.5}
        self.write_grant()
        self.assertEqual(self.run_job("ok")[0], 0)
        self.finish("R001")
        code, out = self.run_job("ok", seed=2)
        self.assertEqual(code, 4)
        self.assertIn("budget exhausted", out["end"])

    def test_export_isolates_the_running_candidate(self):  # F-AUTO-CONC-1
        code, out = self.run_job("sleep:2")
        self.assertEqual(code, 0)
        self.edit("policy/net.py", "W = 2\n")  # the lead keeps working on the next candidate
        self.finish(out["run_id"])
        self.assertEqual(self.job_out(out["run_id"])["net"], "W = 1\n")

    def test_sandbox_separates_the_job(self):  # F-AUTO-ISO-1 (CPU part; GPU part is the agent probe)
        code, out = self.run_job("probe")
        self.assertEqual(code, 0, out)
        fin = self.finish(out["run_id"])
        self.assertEqual(fin["exit_code"], 0, (self.runs_root / "toy" / out["run_id"] / "output.log").read_text())
        job = self.job_out(out["run_id"])
        self.assertNotEqual(job["connect"], "connected")
        self.assertNotIn("wrote", job)
        self.assertNotIn("ttyUSB0", job["dev"])
        self.assertEqual(job["masked"], {"/run": ["research-harness-job"], "/tmp": [], "/var/tmp": []})  # no host sockets
        self.assertFalse(set(job["dev"]) - {"null", "zero", "full", "random", "urandom", "tty", "pts", "ptmx",
                                            "shm", "fd", "stdin", "stdout", "stderr", "core", "console"}
                         - {d for d in os.listdir("/dev") if d.startswith("nvidia")})


class Gate(AutoBase):
    def refused(self, expect, code=1, **kw):
        before = self.ledger()
        runs_before = sorted(os.listdir(self.runs_root / "toy")) if (self.runs_root / "toy").exists() else []
        got, out = self.run_job(**kw)
        self.assertEqual(got, code, out)
        self.assertIn(expect, json.dumps(out))
        self.assertEqual(self.ledger(), before)
        runs_after = sorted(os.listdir(self.runs_root / "toy")) if (self.runs_root / "toy").exists() else []
        self.assertEqual(runs_after, runs_before)

    def test_grant_problems(self):  # F-AUTO-GATE-1
        self.alias = self.td / "cache-alias"
        self.alias.symlink_to("/run")  # AU3 F3: an alias into a masked tree
        cases = [({"approval_sha256": "0" * 64}, "bound to another approval", 1),
                 ({"expires": (NOW - dt.timedelta(minutes=1)).isoformat(timespec="seconds")}, "expired", 4),
                 ({"budget": {"runs": 21, "gpu_hours": 0.5}}, "exceeds the approval budget", 1),
                 ({"approved_by": "PENDING-HUMAN"}, "not signed off", 1),
                 ({"slots": {"nope": "x"}}, "narrows slots", 1),
                 ({"campaign": "C002"}, "campaigns/C002: one directory", 1),
                 ({"kill_grace_s": 1}, "kill_grace_s", 1),
                 ({"sandbox": {"rw_extra": ["/run/user/x"], "devices_extra": []}}, "masked", 1),
                 ({"sandbox": {"rw_extra": [str(self.alias)], "devices_extra": []}}, "masked", 1)]
        original = dict(self.grant)
        for change, expect, code in cases:
            with self.subTest(change=change):
                self.grant = dict(original, **change)
                self.write_grant()
                self.refused(expect, code)
        self.grant = original
        self.write_grant()

    def test_run_problems(self):  # F-AUTO-GATE-1
        self.refused("test split", split="test")
        self.refused("set by the tool", split="train", extra=("--slot", "split=val"))
        self.grant["slots"] = {"split": "(train|val)", "mode": "(ok|fail)"}
        self.write_grant()
        self.refused("outside the grant", mode="probe")
        self.refused("seed 9 is not in the approved", seed=9)
        self.refused("--max-s must be", max_s=0)
        self.refused("--max-s must be", max_s="nan")  # AU4 F5
        self.refused("--max-s must be", max_s="inf")
        self.grant["kinds"] = ["train"]
        self.write_grant()
        self.refused("kind eval is not allowed", kind="eval", seed=101)
        self.refused("slots not in the approved template", extra=("--slot", "other=1"))

    def test_candidate_boundary(self):  # F-AUTO-GATE-1
        self.refused("change outside editable surface", commit=self.edit("tools/x.py", "x\n"))
        sh(self.repo, "reset", "-q", "--hard", self.commit)
        self.refused("frozen file changed", commit=self.edit("eval/evaluate.py", "def score(x):\n    return 1\n"))
        sh(self.repo, "reset", "-q", "--hard", self.commit)
        self.refused("contract digest mismatch", commit=self.edit("research/CONTRACT.md", "objective: other\n"))

    def test_approval_used_in_human_mode(self):  # one approval, one mode
        line = {"schema": "budget/1", "kind": "reserve", "run_id": "R900", "approval_sha256": self.a_sha,
                "run_sha256": "1" * 64, "runs": 1, "gpu_hours": 0.1, "at": NOW.isoformat(timespec="seconds")}
        (self.store / "budget.jsonl").write_text(json.dumps(line) + "\n")
        os.chmod(self.store / "budget.jsonl", 0o644)
        self.refused("Human-directed ledger")

    def test_stop_file_and_run_range(self):
        (self.camp / "STOP").write_text("")
        self.refused("STOP", code=4)
        (self.camp / "STOP").unlink()
        self.grant["run_ids"] = {"from": 1, "to": 1}
        self.write_grant()
        self.assertEqual(self.run_job("ok")[0], 0)
        self.finish("R001")
        code, out = self.run_job("ok", seed=2)
        self.assertEqual(code, 4)
        self.assertIn("RUN range", out["end"])

    def test_check_and_draft_grant(self):
        code, out = self.call("check", *self.campaign_args(), "--repo", str(self.repo), "--commit", self.commit)
        self.assertEqual(code, 0, out)
        draft = self.td / "draft.json"
        code, out = self.call("draft-grant", "--approval", str(self.store / "approval-1.json"), "--campaign", "C001",
                              "--run-from", "1", "--run-to", "9", "--runs", "4", "--gpu-hours", "0.5",
                              "--slot", "split=(train|val)", "--expires", LATER,
                              "--out", str(draft))
        self.assertEqual(code, 0, out)
        g = json.loads(draft.read_text())
        self.assertEqual((g["approved_by"], g["approval_sha256"]), ("PENDING-HUMAN", self.a_sha))
        (self.store / "autonomy-1.json").unlink()
        draft.rename(self.store / "autonomy-1.json")
        self.refused("not signed off")


class Recovery(AutoBase):
    def test_killed_supervisor_is_interrupted(self):  # F-AUTO-REC-1 (a)
        code, out = self.run_job("sleep:30")
        self.assertEqual(code, 0)
        rdir = self.runs_root / "toy" / out["run_id"]
        for _ in range(100):
            if (rdir / "launch.json").exists():
                break
            time.sleep(0.05)
        os.kill(out["supervisor_pid"], signal.SIGKILL)
        self.call("wait")  # the lock is free only when the supervisor and the job have both exited
        alive = subprocess.run(["/usr/bin/pgrep", "-f", str(rdir)], capture_output=True, text=True).stdout.split()
        self.assertEqual(alive, [])
        code, st = self.call("status", *self.campaign_args())
        self.assertEqual(code, 0)
        self.assertEqual(st["runs"][0]["state"], "interrupted")
        led = self.ledger()
        self.assertEqual([e["kind"] for e in led], ["reserve", "consume"])
        self.assertLessEqual(led[1]["gpu_hours"], 0.01)  # from its start until now, not the whole reservation
        self.assertEqual(json.loads((rdir / "finish.json").read_text())["started_at"],
                         json.loads((rdir / "launch.json").read_text())["started_at"])
        code, out2 = self.run_job("ok", seed=2)
        self.assertEqual((code, out2["run_id"]), (0, "R002"))
        self.finish("R002")

    def test_a_thread_outliving_its_leader_is_found(self):  # AU5 F1
        code = ("import threading, time, ctypes\n"
                "threading.Thread(target=time.sleep, args=(30,)).start()\n"
                "time.sleep(0.2)\n"
                "ctypes.CDLL(None).pthread_exit(None)\n")
        proc = subprocess.Popen([al.BWRAP, "--ro-bind", "/", "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/run",
                                 "--dir", al.JOB_MARKER, "--", "/usr/bin/python3", "-I", "-S", "-c", code],
                                start_new_session=True)
        try:
            leader_gone = False
            for _ in range(100):
                time.sleep(0.05)
                pids = subprocess.run(["/usr/bin/pgrep", "-g", str(proc.pid), "-x", "python3"], capture_output=True,
                                      text=True).stdout.split()
                if pids and not os.path.isdir(f"/proc/{pids[0]}/root{al.JOB_MARKER}"):
                    leader_gone = True  # the leader's view is gone; only its other thread still sees the marker
                    break
            self.assertTrue(leader_gone, "the python leader did not exit first")
            self.assertTrue(al.live_jobs())
        finally:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()

    def test_a_sandbox_stopped_during_setup_leaves_nothing(self):  # AU5 F2
        fake = self.td / "fake-bwrap"
        fake.write_text("#!/bin/sh\n/bin/sleep 60 &\nexec /bin/sleep 60\n")  # a setup child; no metadata
        fake.chmod(0o755)
        real, al.BWRAP = al.BWRAP, str(fake)
        try:
            fin = al.run_sandboxed(["/bin/true"], {}, str(self.td), [], [], 1, 3, self.td / "out.log")
        finally:
            al.BWRAP = real
        self.assertEqual(fin["state"], "sandbox-failed")
        self.assertLess(fin["wall_s"], 3)
        time.sleep(0.2)
        left = subprocess.run(["/usr/bin/pgrep", "-f", "/bin/sleep 60"], capture_output=True, text=True).stdout.split()
        self.assertEqual(left, [])

    def test_bwrap_ending_before_it_reports_leaves_nothing(self):  # AU6 F1
        fake = self.td / "fake-bwrap"
        fake.write_text("#!/bin/sh\n/bin/sleep 61 &\nexit 1\n")  # a setup child left blocked; bwrap gives up
        fake.chmod(0o755)
        real, al.BWRAP = al.BWRAP, str(fake)
        try:
            fin = al.run_sandboxed(["/bin/true"], {}, str(self.td), [], [], 2, 3, self.td / "out.log")
        finally:
            al.BWRAP = real
        self.assertEqual((fin["state"], fin["exit_code"]), ("sandbox-failed", 1))
        time.sleep(0.2)
        left = subprocess.run(["/usr/bin/pgrep", "-f", "/bin/sleep 61"], capture_output=True, text=True).stdout.split()
        self.assertEqual(left, [])

    def test_group_signals_precede_the_reap(self):  # AU7 F1: the group id is never a recycled one
        seen = []
        real_sig, real_bw = al.signal_group, al.BWRAP

        def record(pgid, sig):
            try:  # the sandbox's leader must still be our unreaped child when its group is signaled
                seen.append(os.waitid(os.P_PID, pgid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None)
            except ChildProcessError:
                seen.append(False)
            real_sig(pgid, sig)
        al.signal_group, al.BWRAP = record, "/bin/false"
        old_chld = signal.signal(signal.SIGCHLD, signal.SIG_IGN)  # AU8 F1: an inherited "ignore SIGCHLD"
        try:
            fin = al.run_sandboxed(["/bin/true"], {}, str(self.td), [], [], 2, 3, self.td / "out.log")
        finally:
            al.signal_group, al.BWRAP = real_sig, real_bw
            signal.signal(signal.SIGCHLD, old_chld)
        self.assertEqual((fin["state"], fin["exit_code"]), ("sandbox-failed", 1))
        self.assertTrue(seen)
        self.assertTrue(all(seen), seen)

    def test_interrupted_charge_survives_a_crash_before_consume(self):  # AU4 F3
        rdir = self.runs_root / "toy" / "R001"
        rdir.mkdir(parents=True)
        (rdir / "launch.json").write_text("{}")
        line = {"schema": "budget/1", "kind": "reserve", "run_id": "R001", "approval_sha256": self.a_sha,
                "run_sha256": "4" * 64, "runs": 1, "gpu_hours": 0.1, "at": NOW.isoformat(timespec="seconds")}
        (self.camp / "budget.jsonl").write_text(json.dumps(line, separators=(",", ":")) + "\n")
        (self.camp / "runs_root").write_text(json.dumps({"runs_root": str(self.runs_root)}))
        t0 = dt.datetime.now().astimezone()
        (rdir / "finish.json").write_text(json.dumps({  # published, then the recovery died before consume
            "schema": "finish/1", "run_id": "R001", "run_sha256": "4" * 64, "state": "interrupted",
            "exit_code": None, "wall_s": None, "started_at": (t0 - dt.timedelta(seconds=7)).isoformat(timespec="seconds"),
            "ended_at": None, "finalized_at": t0.isoformat(timespec="seconds")}))
        code, st = self.call("status", *self.campaign_args())
        self.assertEqual(code, 0, st)
        # 7 s between whole-second stamps, plus one second for the truncation: 8 s -> 3 milli-hours
        self.assertEqual([(e["kind"], e["gpu_hours"]) for e in self.ledger()], [("reserve", 0.1), ("consume", 0.003)])

    def test_interrupted_charge_rounds_whole_second_stamps_up(self):  # AF1 F6
        # a run from 00:00:00.100 to 00:00:03.900 (3.8 s = 2 milli-hours) is stamped 00:00:00 .. 00:00:03
        self.assertEqual(al.interrupted_units("2026-12-23T00:00:00+09:00", "2026-12-23T00:00:03+09:00", 9), 2)
        self.assertEqual(al.interrupted_units("2026-12-23T00:00:00+09:00", "2026-12-23T01:00:00+09:00", 9), 9)

    def test_the_campaign_directory_is_the_lead_store_one(self):  # AF1 F1: one directory, one ledger
        other = self.td / "staging" / "campaigns" / "C001"
        other.mkdir(parents=True)
        code, out = self.call("run", "--grant", str(self.store / "autonomy-1.json"), "--approval",
                              str(self.store / "approval-1.json"), "--campaign-dir", str(other), "--runs-root",
                              str(self.runs_root), "--repo", str(self.repo), "--commit", self.commit, "--iteration",
                              "I001", "--arm", "cand", "--kind", "train", "--seed", "1", "--split", "val",
                              "--slot", "mode=ok")
        self.assertEqual(code, 1, out)
        self.assertIn("one directory, one ledger", out["refused"])
        self.assertFalse((other / "budget.jsonl").exists())

    def test_expiry_before_the_job_starts_releases(self):  # AF1 F2: the supervisor checks expiry last
        real = al.subprocess.Popen

        def expire_then_spawn(*a, **k):
            if "_supervise" in a[0]:
                sp = Path(a[0][a[0].index("_supervise") + 1]) / "supervisor.json"
                spec = json.loads(sp.read_text())
                # still valid now, but inside the margin: writing launch.json could cross it (AF2)
                spec["expires"] = (dt.datetime.now().astimezone() + dt.timedelta(seconds=30)).isoformat()
                sp.chmod(0o644)
                sp.write_text(json.dumps(spec))
            return real(*a, **k)
        al.subprocess.Popen = expire_then_spawn
        try:
            code, out = self.run_job("ok")
        finally:
            al.subprocess.Popen = real
        self.assertEqual(code, 0, out)
        self.call("wait")
        self.assertEqual([e["kind"] for e in self.ledger()], ["reserve", "release"])
        self.assertFalse((self.runs_root / "toy" / out["run_id"] / "launch.json").exists())

    def test_no_launch_inside_the_expiry_margin(self):  # AF2: a start never crosses the expiry
        self.grant["expires"] = (dt.datetime.now().astimezone() + dt.timedelta(seconds=30)).isoformat(timespec="seconds")
        self.write_grant()
        code, out = self.run_job("ok")
        self.assertEqual(code, 4, out)
        self.assertIn("expires within", out["end"])
        self.assertEqual(self.ledger(), [])

    def test_a_device_link_must_resolve_to_a_gpu_character_device(self):  # AF2 (r1:F4)
        dri = self.td / "dri"
        dri.mkdir()
        (dri / "renderD128").symlink_to("/dev/null")  # a GPU-looking name for another device
        (dri / "card0").write_text("")  # not a device at all
        for name in ("renderD128", "card0"):
            with self.assertRaises(al.Refused):
                al.gpu_devices([str(dri / name)], prefixes=(str(dri) + "/",), majors={1})
        null_major = os.major(os.stat("/dev/null").st_rdev)
        self.assertEqual(al.gpu_devices(["/dev/null", str(dri / "absent")], prefixes=("/dev/null",),
                                        majors={null_major}), [("/dev/null", "/dev/null")])
        with self.assertRaises(al.Refused):  # AF3 (r1:F4): a character device of another driver under the prefix
            al.gpu_devices(["/dev/null"], prefixes=("/dev/null",), majors={null_major + 1000})
        self.assertNotIn(null_major, al.gpu_majors(), "the host's GPU majors are DRM and NVIDIA ones only")

    def test_the_expiry_check_is_the_last_step_before_the_spawn(self):  # AF4 F1: the log opens before it
        import builtins
        marker, log = self.td / "started", self.td / "slow.log"
        real_open = builtins.open

        def slow_open(f, *a, **k):
            if str(f) == str(log):
                time.sleep(0.6)  # the clock passes the expiry while the log opens
            return real_open(f, *a, **k)
        not_after = dt.datetime.now().astimezone() + dt.timedelta(seconds=0.3)
        with mock.patch("builtins.open", slow_open):
            fin = al.run_sandboxed(["/usr/bin/touch", str(marker)], {}, str(self.td), [], [], 5, 3, log,
                                   not_after=not_after)
        self.assertEqual(fin["state"], "sandbox-failed")
        self.assertFalse(marker.exists())

    def test_a_device_that_fails_the_last_check_releases(self):  # AF3 F1: never charged as interrupted
        real = al.subprocess.Popen

        def swap_then_spawn(*a, **k):
            if "_supervise" in a[0]:
                sp = Path(a[0][a[0].index("_supervise") + 1]) / "supervisor.json"
                spec = json.loads(sp.read_text())
                spec["devices_extra"] = ["/dev/null"]  # what a changed alias would resolve to
                sp.chmod(0o644)
                sp.write_text(json.dumps(spec))
            return real(*a, **k)
        al.subprocess.Popen = swap_then_spawn
        try:
            code, out = self.run_job("ok")
        finally:
            al.subprocess.Popen = real
        self.assertEqual(code, 0, out)
        self.call("wait")
        self.assertEqual([e["kind"] for e in self.ledger()], ["reserve", "release"])
        self.assertFalse((self.runs_root / "toy" / out["run_id"] / "launch.json").exists())

    def test_nothing_starts_once_the_expiry_has_passed(self):  # AF3 (r1:F2): checked right before the sandbox
        marker = self.td / "started"
        past = dt.datetime.now().astimezone() - dt.timedelta(seconds=1)
        fin = al.run_sandboxed(["/usr/bin/touch", str(marker)], {}, str(self.td), [], [], 5, 3, self.td / "o.log",
                               not_after=past)
        self.assertEqual((fin["state"], fin["wall_s"], fin["exit_code"]), ("sandbox-failed", 0.0, None))
        self.assertFalse(marker.exists())

    def test_a_grant_adds_only_gpu_devices(self):  # AF1 F4
        for dev in ("/dev/ttyUSB0", "/dev/input/event0", "/dev/video0"):
            self.grant["sandbox"]["devices_extra"] = [dev]
            self.write_grant()
            code, out = self.run_job("ok")
            self.assertEqual(code, 1, out)
            self.assertIn("only GPU and render nodes", out["refused"])
        self.grant["sandbox"]["devices_extra"] = ["/dev/dri/renderD128"]
        self.write_grant()
        al.validate_grant(self.grant)

    def test_a_job_still_ending_blocks_every_launch(self):  # AU2 F2, AU3 F2: no receipt needed, host-wide
        r, w = os.pipe()
        # a job worker with an empty environment and no inherited descriptors (AU4 F2): still found
        sleeper = subprocess.Popen([al.BWRAP, "--unshare-all", "--as-pid-1", "--ro-bind", "/", "/", "--proc", "/proc",
                                    "--dev", "/dev", "--tmpfs", "/run", "--dir", al.JOB_MARKER, "--info-fd", str(w),
                                    "--clearenv", "--", "/bin/sh", "-c", "exec /usr/bin/env -i /bin/sleep 30"],
                                   pass_fds=(w,))
        os.close(w)
        raw = b""
        while not raw.rstrip().endswith(b"}"):
            chunk = os.read(r, 4096)
            if not chunk:
                break
            raw += chunk
        os.close(r)
        info = json.loads(raw)
        try:
            rdir = self.runs_root / "toy" / "R001"
            rdir.mkdir(parents=True)
            (rdir / "launch.json").write_text("{}")  # its supervisor died before writing anything else
            line = {"schema": "budget/1", "kind": "reserve", "run_id": "R001", "approval_sha256": self.a_sha,
                    "run_sha256": "4" * 64, "runs": 1, "gpu_hours": 0.01, "at": NOW.isoformat(timespec="seconds")}
            (self.camp / "budget.jsonl").write_text(json.dumps(line, separators=(",", ":")) + "\n")
            (self.camp / "runs_root").write_text(json.dumps({"runs_root": str(self.runs_root)}))
            code, out = self.run_job("ok")
            self.assertEqual(code, 3)
            self.assertIn("still ending", out["busy"])
            code, st = self.call("status", *self.campaign_args())
            self.assertEqual((code, st["gpu_job_running"]), (0, True))
            self.assertFalse((rdir / "finish.json").exists())
            code, out = self.call("exec", "--rw", str(self.td / "x"), "--wall-s", "5", "--", "/bin/true")
            self.assertEqual(code, 3, out)
        finally:
            os.kill(info["child-pid"], signal.SIGKILL)  # the namespace's first process: the namespace ends
            sleeper.wait()
        code, out = self.run_job("ok")
        self.assertEqual((code, out["run_id"]), (0, "R002"), out)
        self.finish("R002")
        self.assertEqual(json.loads((rdir / "finish.json").read_text())["state"], "interrupted")

    def test_stop_before_the_job_starts_releases(self):  # AU2 F6: the supervisor checks STOP last
        real = al.subprocess.Popen

        def stop_then_spawn(*a, **k):
            if "_supervise" in a[0]:
                (self.camp / "STOP").write_text("")
            return real(*a, **k)
        al.subprocess.Popen = stop_then_spawn
        try:
            code, out = self.run_job("ok")
        finally:
            al.subprocess.Popen = real
        self.assertEqual(code, 0)
        self.call("wait")
        self.assertEqual([e["kind"] for e in self.ledger()], ["reserve", "release"])
        self.assertFalse((self.runs_root / "toy" / out["run_id"] / "launch.json").exists())

    def test_reservation_without_launch_is_released(self):  # F-AUTO-REC-1 (b)
        line = {"schema": "budget/1", "kind": "reserve", "run_id": "R001", "approval_sha256": self.a_sha,
                "run_sha256": "2" * 64, "runs": 1, "gpu_hours": 0.01, "at": NOW.isoformat(timespec="seconds")}
        (self.camp / "budget.jsonl").write_text(json.dumps(line, separators=(",", ":")) + "\n")
        (self.runs_root / "toy" / "R001").mkdir(parents=True)
        code, st = self.call("status", *self.campaign_args())
        self.assertEqual(st["runs"][0]["state"], "released")
        self.assertEqual(st["budget"]["runs_used"], 0)
        code, out = self.run_job("ok")
        self.assertEqual((code, out["run_id"]), (0, "R002"))  # never reused
        self.finish("R002")

    def test_status_while_live_finalizes_nothing(self):
        code, out = self.run_job("sleep:2")
        rdir = self.runs_root / "toy" / out["run_id"]
        for _ in range(100):
            if (rdir / "launch.json").exists():
                break
            time.sleep(0.05)
        code, st = self.call("status", *self.campaign_args())
        self.assertEqual((st["gpu_job_running"], st["runs"][0]["state"], st["finalized"]), (True, "live", []))
        self.finish(out["run_id"])


class Audit(AutoBase):
    def test_a_claimed_arm_run_on_another_split_is_an_objection(self):  # AF1 F7
        code, ok = self.run_job("ok", seed=1)
        self.finish(ok["run_id"])
        code, bad = self.run_job("ignore_term:60", seed=2, split="train", max_s=2)
        self.finish(bad["run_id"])
        outcomes = self.td / "outcomes"
        outcomes.mkdir()
        rid = ok["run_id"]
        art = self.runs_root / "toy" / rid / "job" / "out.json"
        (outcomes / f"{rid}.json").write_text(json.dumps({
            "schema": "outcome/1", "run_id": rid, "run_sha256": sha((self.camp / "runs" / f"{rid}.json").read_bytes()),
            "exit_code": 0, "metric": "val_return", "value": 0.8,
            "artifacts": [{"path": "job/out.json", "sha256": sha(art.read_bytes())}]}))
        cp = self.td / "claim.json"
        cp.write_text(json.dumps({"metric": "val_return", "arms": ["cand"], "n": {"cand": 1}, "values": {"cand": {rid: 0.8}}}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = ea.main(["--plan", str(self.camp / "ledger.jsonl"), "--packets", str(self.camp / "runs"),
                            "--outcomes", str(outcomes), "--auto-ledger", str(self.camp / "budget.jsonl"),
                            "--runs-root", str(self.runs_root / "toy"), "--primary-metric", "val_return",
                            "--eval-split", "val", "--arms", "cand", "--seeds", "1", "2", "--claim", str(cp)])
        self.assertEqual(code, 1)
        self.assertIn(f"{bad['run_id']}: arm cand ran on split 'train'", " ".join(json.loads(out.getvalue())["reasons"]))

    def test_campaign_audit(self):  # F-AUTO-AUD-1
        rids = {}
        for mode, seed in (("ok", 1), ("fail", 2), ("ignore_term:60", 3)):
            code, out = self.run_job(mode, seed=seed, max_s=2 if mode.startswith("ignore") else None)
            self.assertEqual(code, 0, out)
            rids[mode] = out["run_id"]
            self.finish(out["run_id"])
        outcomes = self.td / "outcomes"
        outcomes.mkdir()
        for mode, value, ec in (("ok", 0.8, 0), ("fail", None, 3)):
            rid = rids[mode]
            packet = (self.camp / "runs" / f"{rid}.json").read_bytes()
            art = self.runs_root / "toy" / rid / "job" / "out.json"
            (outcomes / f"{rid}.json").write_text(json.dumps({
                "schema": "outcome/1", "run_id": rid, "run_sha256": sha(packet), "exit_code": ec,
                "metric": "val_return", "value": value,
                "artifacts": [{"path": "job/out.json", "sha256": sha(art.read_bytes())}]}))

        def audit(values):
            claim = {"metric": "val_return", "arms": ["cand"], "n": {"cand": len(values)}, "values": {"cand": values}}
            cp = self.td / "claim.json"
            cp.write_text(json.dumps(claim))
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = ea.main(["--plan", str(self.camp / "ledger.jsonl"), "--packets", str(self.camp / "runs"),
                                "--outcomes", str(outcomes), "--auto-ledger", str(self.camp / "budget.jsonl"),
                                "--runs-root", str(self.runs_root / "toy"), "--primary-metric", "val_return",
                                "--eval-split", "val", "--arms", "cand", "--seeds", "1", "2", "3",
                                "--claim", str(cp)])
            return code, json.loads(out.getvalue() or "{}")

        full = {rids["ok"]: 0.8, rids["fail"]: None, rids["ignore_term:60"]: None}
        code, out = audit(full)
        self.assertEqual(code, 0, out)
        code, out = audit({rids["ok"]: 0.8, rids["fail"]: None})  # the timed-out run omitted
        self.assertEqual(code, 1)
        self.assertIn("omitted", " ".join(out["reasons"]))
        rid = rids["ignore_term:60"]  # an outcome that claims a value for the timed-out run
        packet = (self.camp / "runs" / f"{rid}.json").read_bytes()
        (outcomes / f"{rid}.json").write_text(json.dumps({"schema": "outcome/1", "run_id": rid,
                                                          "run_sha256": sha(packet), "exit_code": 0,
                                                          "metric": "val_return", "value": 0.9, "artifacts": []}))
        code, out = audit(dict(full, **{rid: 0.9}))
        self.assertEqual(code, 1)
        self.assertIn("records timeout", " ".join(out["reasons"]))
        (outcomes / f"{rid}.json").unlink()
        code, out = self.run_job("ok", seed=2)  # a rerun of seed 2 after its failure: a new RUN, both counted
        self.finish(out["run_id"])
        art = self.runs_root / "toy" / out["run_id"] / "job" / "out.json"
        packet = (self.camp / "runs" / f"{out['run_id']}.json").read_bytes()
        (outcomes / f"{out['run_id']}.json").write_text(json.dumps({
            "schema": "outcome/1", "run_id": out["run_id"], "run_sha256": sha(packet), "exit_code": 0,
            "metric": "val_return", "value": 0.7, "artifacts": [{"path": "job/out.json", "sha256": sha(art.read_bytes())}]}))
        code, res = audit(dict(full, **{out["run_id"]: 0.7}))
        self.assertEqual(code, 0, res)
        with open(self.camp / "ledger.jsonl", "a") as f:  # a test-split line in the campaign
            f.write(json.dumps({"schema": "plan/1", "run_id": "R099", "arm": "x", "kind": "eval", "seed": 101,
                                "split": "test", "selected_on": "val", "run_sha256": "3" * 64}) + "\n")
        code, out = audit(full)
        self.assertEqual(code, 1)
        self.assertIn("never use the test split", " ".join(out["reasons"]))


class Exec(AutoBase):
    def test_exec_runs_in_the_sandbox(self):
        out_dir = self.td / "probe1"
        code, out = self.call("exec", "--rw", str(out_dir), "--wall-s", "20", "--",
                              "/usr/bin/python3", "-I", "-c", "open('ok','w').write('1')")
        self.assertEqual(code, 0, out)
        self.assertEqual((out["state"], out["exit_code"]), ("exited", 0))
        self.assertTrue((out_dir / "ok").exists())
        code, out = self.call("exec", "--rw", str(self.td / "probe2"), "--wall-s", "901", "--", "/bin/true")
        self.assertEqual(code, 1)


# ----------------------------------------------------------------- review_run --kind discussion
FAKE_CODEX = """#!/usr/bin/python3 -IS
import json, os, sys, uuid
a = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps({"argv": a, "inputs": sorted(os.listdir(os.path.join(os.path.dirname(os.getcwd()), "inputs")))}) + "\\n")
print(json.dumps({"type": "thread.started", "thread_id": str(uuid.uuid4())}), flush=True)
open(a[a.index("-o") + 1], "w").write(open(os.environ["FAKE_REVIEW"]).read())
"""


def discussion(commit, tree, **over):
    rec = {"schema": "discussion/1", "id": "C001-I001-r1", "iteration": "I001", "round": 1,
           "target_commit": commit, "target_tree": tree, "reviewer_family": "gpt",
           "interpretation": "the curve plateaus", "hypothesis_assessment": "inconclusive",
           "expected_vs_actual": "smaller effect", "alternative_explanations": ["seed noise"],
           "proposals": [{"kind": "experiment", "text": "more seeds"}], "next_hypotheses": ["h"],
           "disagreements": [], "evidence_used": ["00-prereg.md"]}
    rec.update(over)
    return "```json\n" + json.dumps(rec) + "\n```\nreasoning\n"


class Discussion(unittest.TestCase):  # F-AUTO-DISC-1
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        td = self.td = Path(self._td.name)
        self.repo = td / "repo"
        self.repo.mkdir()
        sh(self.repo, "init", "-q")
        (self.repo / "a.txt").write_text("a\n")
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-q", "-m", "c")
        self.commit = sh(self.repo, "rev-parse", "HEAD")
        self.tree = sh(self.repo, "rev-parse", "HEAD^{tree}")
        self.exe = td / "codex"
        self.exe.write_text(FAKE_CODEX)
        self.exe.chmod(0o755)
        self.pack = td / "pack"
        self.pack.mkdir()
        (self.pack / "00-prereg.md").write_text("hypothesis\n")
        (self.pack / "40-frames-t3.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
        (self.pack / "sub").mkdir()
        (self.pack / "sub" / "20-curves.png").write_bytes(b"\x89PNG\r\n\x1a\nfake2")
        self.req = td / "request.md"
        self.req.write_text("question\n")
        self.log = td / "log.jsonl"
        self.n = 0

    def tearDown(self):
        self._td.cleanup()

    def run_discussion(self, text):
        self.n += 1
        review = self.td / f"review{self.n}.md"
        review.write_text(text)
        out = self.td / f"I001.r{self.n}.md"
        env = {"HERDR_ENV": "0", "FAKE_LOG": str(self.log), "FAKE_REVIEW": str(review), "CODEX_HOME": str(self.td / "codexhome")}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = rr.main(["run", "--kind", "discussion", "--repo", str(self.repo), "--commit", self.commit,
                                "--tree", self.tree, "--request", str(self.req), "--out", str(out),
                                "--author-family", "claude", "--codex", str(self.exe),
                                "--evidence-dir", str(self.pack)])
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        return code, out

    def test_valid_discussion_is_published_with_images(self):
        code, out = self.run_discussion(discussion(self.commit, self.tree))
        self.assertEqual(code, 0)
        man = json.loads(out.with_name(out.name + ".run.json").read_text())
        self.assertEqual(man["kind"], "discussion")
        self.assertEqual(len(man["inputs"]["evidence"]), 3)
        call = json.loads(self.log.read_text().splitlines()[-1])
        imgs = [call["argv"][i + 1] for i, x in enumerate(call["argv"]) if x == "-i"]
        self.assertEqual(sorted(Path(p).name for p in imgs),
                         ["evidence-2-40-frames-t3.png", "evidence-3-sub__20-curves.png"])
        self.assertEqual(call["argv"][-2], "--")
        self.assertIn("discussion-procedure.md", call["inputs"])

    def test_round_and_evidence_dir_errors(self):  # F11, F12
        self.n += 1
        code, out = self.run_discussion(discussion(self.commit, self.tree, round=2))  # round 1 invoked
        self.assertEqual(code, 1)
        code, out = self.run_discussion(discussion(self.commit, self.tree, round=True))
        self.assertEqual(code, 1)
        code, out = self.run_discussion(discussion(self.commit, self.tree, iteration="../x"))
        self.assertEqual(code, 1)
        locked = self.pack / "locked"
        locked.mkdir()
        (locked / "f.txt").write_text("x")
        locked.chmod(0)
        try:
            code, out = self.run_discussion(discussion(self.commit, self.tree))
        finally:
            locked.chmod(0o755)
        self.assertEqual(code, 2)
        self.assertFalse(out.exists())

    def test_invalid_outputs_are_not_published(self):
        for text in ('```json\n{"schema": "review/1"}\n```\n', "just prose\n",
                     discussion("0" * 40, self.tree), discussion(self.commit, self.tree, hypothesis_assessment="yes"),
                     discussion(self.commit, self.tree, proposals=[{"kind": "vibes", "text": "x"}])):
            with self.subTest(text=text[:40]):
                code, out = self.run_discussion(text)
                self.assertEqual(code, 1)
                self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
