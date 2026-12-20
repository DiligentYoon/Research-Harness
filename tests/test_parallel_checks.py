"""D-035: independent mandatory checks run concurrently during acceptance.

Pure tests replace the sandbox launcher with an in-process fake, so concurrency is shown with
barriers and counters (no wall-clock assertions). Integration tests use the real `codex sandbox`
and are skipped (pending, not passed) when the codex CLI is absent.
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import channel_accept as ca  # noqa: E402
from test_channel_accept import CHECK, CODEX, Base  # noqa: E402

PY = ["/usr/bin/python3", "-EsSB", "check.py"]


def chk(cid, *, parallel=None, resources=None, timeout=None, argv=None):
    c = {"id": cid, "argv": argv or PY, "runs_in": "codex-sandbox"}
    if parallel is not None:
        c["parallel_safe"] = parallel
    if resources is not None:
        c["resources"] = resources
    if timeout is not None:
        c["timeout_s"] = timeout
    return c


class Recorder:
    """Fake sandbox_run: records calls and the number of checks running at once."""

    def __init__(self, behave=None):
        self.lock = threading.Lock()
        self.active, self.max_active = 0, 0
        self.calls = []  # (check id, workdir, timeout, active count at entry)
        self.behave = behave or (lambda cid, rec: 0)

    def __call__(self, codex, workdir, argv, timeout=900):
        cid = Path(workdir).name.split("-")[1]
        with self.lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            entry_active = self.active
            snapshot = {str(p.relative_to(workdir)): p.read_bytes() for p in Path(workdir).rglob("*") if p.is_file()}
            self.calls.append((cid, str(workdir), timeout, entry_active, snapshot))
        try:
            return self.behave(cid, self)
        finally:
            with self.lock:
                self.active -= 1


class ParallelChecks(Base):
    def run_accept(self, checks, behave=None):
        rec = Recorder(behave)
        s = self.e.issue(checks=checks)
        self.e.fix(True)
        c = self.e.commit()
        self.e.result("T101", s, c, checks=[{"id": x["id"], "exit_code": 0, "skipped_reason": None} for x in checks])
        with mock.patch.object(ca, "sandbox_preflight", lambda codex, scratch: None), \
                mock.patch.object(ca, "sandbox_run", rec):
            code, why = self.e.accept()
        return code, why, rec

    def test_independent_checks_run_at_the_same_time(self):
        barrier = threading.Barrier(3, timeout=10)

        def meet(cid, rec):
            try:
                barrier.wait()  # only passes if all three are running at once
                return 0
            except threading.BrokenBarrierError:
                return 99
        code, why, rec = self.run_accept([chk(f"u{i}", parallel=True) for i in range(3)], meet)
        self.assertEqual((code, why), (0, ""))
        self.assertEqual(rec.max_active, 3)

    def test_one_failing_check_rejects_and_every_check_still_runs(self):
        code, why, rec = self.run_accept([chk("ok1", parallel=True), chk("bad", parallel=True), chk("ok2", parallel=True)],
                                         lambda cid, rec: 1 if cid == "bad" else 0)
        self.assertEqual(code, 1)
        self.assertIn("mandatory check failed on re-run: bad (exit 1)", why)
        self.assertNotIn("ok1", why)
        self.assertEqual(sorted(c[0] for c in rec.calls), ["bad", "ok1", "ok2"])

    def test_timeout_is_per_check_and_defaults_to_900(self):
        code, _, rec = self.run_accept([chk("fast", parallel=True, timeout=30), chk("dflt", parallel=True)])
        self.assertEqual(code, 0)
        self.assertEqual({c[0]: c[2] for c in rec.calls}, {"fast": 30, "dflt": 900})

    def test_a_timed_out_check_rejects(self):
        code, why, _ = self.run_accept([chk("slow", parallel=True), chk("ok", parallel=True)],
                                       lambda cid, rec: 124 if cid == "slow" else 0)
        self.assertEqual(code, 1)
        self.assertIn("slow (exit 124)", why)

    def test_each_check_gets_its_own_complete_fresh_tree(self):
        barrier = threading.Barrier(2, timeout=10)
        code, _, rec = self.run_accept([chk("a", parallel=True), chk("b", parallel=True)],
                                       lambda cid, rec: (barrier.wait(), 0)[1])
        self.assertEqual(code, 0)
        dirs = [c[1] for c in rec.calls]
        self.assertEqual(len(set(dirs)), 2)
        for _, d, _, _, files in rec.calls:
            self.assertEqual(files["check.py"], CHECK.encode())
            self.assertFalse(any(k == ".git" or k.startswith(".git/") for k in files), "no git metadata")
            self.assertFalse(os.path.exists(d), "tree must be removed after the check")

    def test_a_check_cannot_list_concurrent_trees(self):
        barrier = threading.Barrier(2, timeout=10)
        seen = {}

        def behave(cid, rec):
            barrier.wait()  # both trees exist now
            work = [c[1] for c in rec.calls if c[0] == cid][0]
            try:
                seen[cid] = os.listdir(os.path.dirname(work))
            except PermissionError:
                seen[cid] = "denied"
            return 0
        code, _, _ = self.run_accept([chk("a", parallel=True), chk("b", parallel=True)], behave)
        self.assertEqual(code, 0)
        self.assertEqual(seen, {"a": "denied", "b": "denied"})
        self.assertEqual(list((self.e.store / "reruns").iterdir()), [], "private parent removed afterwards")

    def test_thread_start_failure_is_a_recorded_rejection(self):
        class NoThreads:
            def __init__(self, *a, **k):
                raise RuntimeError("can't start new thread")
        with mock.patch.object(ca, "ThreadPoolExecutor", NoThreads):
            code, why, _ = self.run_accept([chk("a", parallel=True), chk("b", parallel=True)])
        self.assertEqual(code, 1)
        self.assertIn("re-run scheduling failed", why)

    def test_infrastructure_error_cancels_checks_not_yet_started(self):
        def behave(cid, rec):
            raise OSError(5, "disk gone")
        with mock.patch.object(ca.os, "cpu_count", lambda: 1):
            code, why, rec = self.run_accept([chk(f"u{i}", parallel=True) for i in range(4)], behave)
        self.assertEqual(code, 1)
        self.assertIn("I/O error", why)
        self.assertEqual(len(rec.calls), 1, "queued checks must not start after an infrastructure error")

    def test_submit_failure_stops_checks_waiting_for_a_resource(self):
        # ga and gb share the gpu label; either may win it. The third submit fails once both wrappers
        # have started and the winner is inside its check, so the loser is waiting for the label
        # (or has not reached it yet). Neither ordering may let the loser run after the failure.
        real = ca.ThreadPoolExecutor
        started = {"ga": threading.Event(), "gb": threading.Event()}
        holding, released = threading.Event(), threading.Event()
        holder = []

        class FailThirdSubmit(real):
            submitted = 0

            def submit(self, fn, c):
                if self.submitted == 2:
                    for e in (*started.values(), holding):
                        if not e.wait(10):
                            raise AssertionError("check threads never started")
                    raise RuntimeError("can't start new thread")
                self.submitted += 1

                def wrapper():
                    started[c["id"]].set()
                    return fn(c)
                return super().submit(wrapper)

            def shutdown(self, wait=True, *, cancel_futures=False):
                if cancel_futures:  # the runner sets its failure flag before this call
                    released.set()
                super().shutdown(wait=wait, cancel_futures=cancel_futures)

        def hold(cid, rec):
            holder.append(cid)
            holding.set()
            released.wait(10)  # keep the gpu label until the failure has been flagged
            return 0
        with mock.patch.object(ca, "ThreadPoolExecutor", FailThirdSubmit), \
                mock.patch.object(ca.os, "cpu_count", lambda: 2):
            code, why, rec = self.run_accept([chk("ga", parallel=True, resources=["gpu"]),
                                              chk("gb", parallel=True, resources=["gpu"]),
                                              chk("c", parallel=True)], hold)
        self.assertEqual(code, 1)
        self.assertIn("re-run scheduling failed", why)
        self.assertEqual(len(holder), 1)
        self.assertEqual([c[0] for c in rec.calls], holder)

    def test_checks_sharing_a_resource_never_overlap(self):
        def hold(cid, rec):
            # Wait briefly for a second holder; with correct locking none can arrive.
            threading.Event().wait(0.2)
            return 0
        code, _, rec = self.run_accept([chk("gpu1", parallel=True, resources=["gpu"]),
                                        chk("gpu2", parallel=True, resources=["gpu"])], hold)
        self.assertEqual(code, 0)
        self.assertEqual(rec.max_active, 1)

    def test_a_resource_conflict_does_not_serialize_unrelated_checks(self):
        barrier = threading.Barrier(2, timeout=10)

        def behave(cid, rec):
            barrier.wait()  # both must be running at once
            return 0
        code, _, rec = self.run_accept([chk("gpua", parallel=True, resources=["gpu", "port"]),
                                        chk("free", parallel=True)], behave)
        self.assertEqual(code, 0)
        self.assertEqual(rec.max_active, 2)

    def test_serial_checks_run_alone(self):
        barrier = threading.Barrier(2, timeout=10)

        seen_by_serial = {}

        def behave(cid, rec):
            if cid.startswith("par"):
                barrier.wait()
            else:
                threading.Event().wait(0.3)  # give any wrongly concurrent check time to start
                with rec.lock:
                    seen_by_serial[cid] = rec.active
            return 0
        code, _, rec = self.run_accept([chk("ser1"), chk("par1", parallel=True), chk("par2", parallel=True),
                                        chk("ser2", parallel=False)], behave)
        self.assertEqual(code, 0)
        self.assertEqual(seen_by_serial, {"ser1": 1, "ser2": 1})
        self.assertEqual(rec.max_active, 2)

    def test_tasks_without_the_new_fields_keep_serial_behaviour(self):
        code, _, rec = self.run_accept([chk("u1"), chk("u2"), chk("u3")])
        self.assertEqual(code, 0)
        self.assertEqual(rec.max_active, 1)
        acc = __import__("json").loads((self.e.store / "acceptance" / "T101.json").read_text())
        self.assertEqual([r["id"] for r in acc["reruns"]], ["u1", "u2", "u3"])  # task order


class CheckMetadataValidation(Base):
    def refused(self, check, expect):
        p = self.e.task(checks=[check])
        with self.assertRaises(ca.Reject) as cm:
            ca.cmd_issue(self.e.store, self.e.mailbox, p)
        self.assertIn(expect, str(cm.exception))

    def test_invalid_metadata_is_refused_at_issue(self):
        self.refused(dict(chk("u"), parallel_safe="yes"), "parallel_safe")
        self.refused(dict(chk("u"), resources="gpu"), "resources")
        self.refused(dict(chk("u"), resources=["gpu", "gpu"]), "resources")
        self.refused(dict(chk("u"), resources=["GPU!"]), "resources")
        self.refused(dict(chk("u"), timeout_s=0), "timeout_s")
        self.refused(dict(chk("u"), timeout_s=ca.MAX_TIMEOUT_S + 1), "timeout_s")
        self.refused(dict(chk("u"), timeout_s=True), "timeout_s")
        self.refused(dict(chk("u"), priority=1), "fields mismatch")

    def test_valid_metadata_is_accepted_at_issue(self):
        p = self.e.task(checks=[chk("u", parallel=True, resources=["cpu"], timeout=60)])
        self.assertEqual(ca.cmd_issue(self.e.store, self.e.mailbox, p), 0)


@unittest.skipUnless(CODEX, "PENDING: codex CLI absent; sandboxed parallel re-runs not exercised")
class ParallelInRealSandbox(Base):
    def go(self, checks):
        s = self.e.issue(checks=checks)
        self.e.fix(True)
        self.e.write("policy/escape.py", "import sys\ntry:\n    open('../escaped', 'w').write('x')\nexcept OSError:\n"
                                  "    sys.exit(3)\nsys.exit(0)\n")
        c = self.e.commit()
        self.e.result("T101", s, c, checks=[{"id": x["id"], "exit_code": 0, "skipped_reason": None} for x in checks])
        return self.e.accept(codex=CODEX)

    def test_parallel_checks_pass_in_the_real_sandbox(self):
        code, why = self.go([chk("u1", parallel=True), chk("u2", parallel=True)])
        self.assertEqual((code, why), (0, ""))

    def test_parallel_check_cannot_write_outside_its_tree(self):
        code, why = self.go([chk("u1", parallel=True),
                             chk("esc", parallel=True, argv=["/usr/bin/python3", "-EsSB", "policy/escape.py"])])
        self.assertEqual(code, 1)
        self.assertIn("esc (exit 3)", why)
        self.assertFalse((self.e.store / "reruns" / "escaped").exists())


if __name__ == "__main__":
    unittest.main()
