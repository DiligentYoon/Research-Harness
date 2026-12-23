"""Exercise the Codex observer with a fake Herdr CLI, real runner and a held fixture reviewer."""
import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_review_run
from test_review_run import RunnerBase
from test_auto_launch import discussion
import review_pane


FAKE_HERDR = """#!/usr/bin/python3 -ISB
import json, os, sys
from pathlib import Path
cmd = sys.argv[1:]
if cmd == ["pane", "layout", "--pane", "caller"]:
    result = {"layout": {"panes": [{"pane_id": "caller", "rect": {"width": 140, "height": 40}}]}}
elif cmd[:5] == ["pane", "split", "--pane", "caller", "--direction"] and cmd[-1] == "--no-focus":
    result = {"pane": {"pane_id": "observer"}}
elif cmd[:3] == ["pane", "run", "observer"]:
    Path(os.environ["PANE_COMMAND"]).write_text(cmd[3])
    result = {}
else:
    sys.exit(2)
print(json.dumps({"result": result}))
"""


class ReviewPane(RunnerBase):
    def fixture_run(self, kind):
        out = self.store / f"I001.r1.{kind}.md"
        if kind == "discussion":
            pack = self.td / "I001"
            pack.mkdir()
            (pack / "00-prereg.md").write_text("fixture hypothesis\n")
            kind_args = ["--kind", "discussion", "--evidence-dir", str(pack)]
            published = discussion(self.commit, self.tree)
        else:
            base = self.commit
            (self.repo / "src/a.py").write_text("x = 3\n")
            self.commit, self.tree = test_review_run.commit_all(self.repo, "fixture exceeds the limit")
            kind_args = ["--diff-base", base]  # ordinary review is the runner default
            rec = test_review_run.Prefill().rec(1, self.commit, self.tree, base, findings=[("F1", "MAJOR")])
            published = "```json\n" + json.dumps(rec, indent=2) + "\n```\n"
        answer = self.td / "answer"
        answer.write_text(published)
        release = self.td / "release"
        # Only the fixture backend emits these events. The runner still launches it exactly once.
        event = {"type": "item.completed", "item": {"type": "command_execution", "command": "cat src/a.py",
                                                    "aggregated_output": "live tool output", "exit_code": 0}}
        message = {"type": "item.completed", "item": {"type": "agent_message", "text": "Inspecting src/a.py"}}
        emit = "\n".join(f"print({json.dumps(e)!r}, flush=True)" for e in (message, event))
        src = self.codex.read_text().replace('if mode == "hold":', emit + '\nif mode == "hold":')
        self.codex.write_text(src)
        env = dict(os.environ, FAKE_MODE="hold", FAKE_RELEASE=str(release),
                   FAKE_REVIEW=str(answer), TMPDIR=str(self.work))
        args = [sys.executable, "-I", "-S", "-B", str(ROOT / "scripts/review_run.py"), "run",
                *kind_args, "--repo", str(self.repo), "--commit", self.commit, "--tree", self.tree,
                "--request", str(self.req), "--out", str(out), "--author-family", "claude", "--codex", str(self.codex)]
        return args, env, out, release, published

    def held_run(self, kind, close=False):
        args, env, out, release, published = self.fixture_run(kind)
        pane_command = self.td / "pane-command"
        cli = self.td / ".local/bin/herdr"
        cli.parent.mkdir(parents=True)
        cli.write_text(FAKE_HERDR)
        cli.chmod(0o755)
        env.update(HOME=str(self.td), HERDR_ENV="1", HERDR_PANE_ID="caller", PANE_COMMAND=str(pane_command))
        with subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as runner:
            try:
                self.wait_for_text(pane_command, "watch")
                pane = shlex.split(pane_command.read_text())
                transcript = self.td / "screen"
                with transcript.open("wb") as screen, subprocess.Popen(pane, stdout=screen, env=env) as viewer:
                    try:
                        self.wait_for_text(transcript, "live tool output")
                        self.assertIn("Inspecting src/a.py", transcript.read_text())
                        self.assertIn("cat src/a.py", transcript.read_text())
                        self.assertIn(f"{kind.title()} · Round 1 · I001", transcript.read_text())
                        self.assertIsNone(runner.poll())
                        self.assertFalse(out.exists())
                        if close:
                            viewer.terminate()
                            viewer.wait(timeout=5)
                        release.touch()
                        stdout, stderr = runner.communicate(timeout=10)
                        self.assertEqual(runner.returncode, 0, stderr)
                        viewer.wait(timeout=5)
                    finally:
                        if viewer.poll() is None:
                            viewer.kill()
            finally:
                release.touch()
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(out.read_text(), published)
        summary = json.loads(stdout)
        if kind == "review":
            self.assertTrue(summary["record_check"]["ok"], summary["record_check"])
        manifest = json.loads(Path(summary["manifest"]).read_text())
        self.assertEqual(manifest["reviewer"]["session_id"],
                         summary["session_id"])
        if close:
            # A late-opening pane still shows the bound artifact after runner cleanup.
            screen = subprocess.check_output(pane, env=env, text=True, timeout=5)
        else:
            screen = transcript.read_text()
        self.assertIn("게시된 최종 결과", screen)
        if kind == "review":
            for marker in ('"id": "F1"', '"severity": "MAJOR"', '"verdict": "reject"'):
                self.assertIn(marker, screen)
        else:
            self.assertIn(published, screen)

    def wait_for_text(self, path, needle):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if path.exists() and needle in path.read_text():
                return
            time.sleep(0.02)
        self.fail(f"timed out waiting for {needle!r} at {path}")

    def test_review_live_and_published(self):
        self.held_run("review")

    def test_discussion_live_and_pane_closed_before_publication(self):
        self.held_run("discussion", close=True)

    def test_observer_setup_failure_is_independent_of_publication(self):
        with mock.patch.dict(os.environ, HERDR_ENV="1"), mock.patch.object(review_pane, "start", side_effect=OSError):
            self.assertEqual(self.run_rr()[0], 0)
        self.assertEqual(len(self.calls()), 1)

    def test_unavailable_socket_does_not_hold_up_the_runner(self):
        cli = self.td / ".local/bin/herdr"
        cli.parent.mkdir(parents=True)
        cli.write_text("#!/bin/sh\necho offline > \"$PROBE\"\nexit 1\n")
        cli.chmod(0o755)
        probe = self.td / "socket-attempt"
        with mock.patch.dict(os.environ, HOME=str(self.td), HERDR_ENV="1", HERDR_PANE_ID="caller", PROBE=str(probe)):
            self.assertEqual(self.run_rr()[0], 0)
            self.wait_for_text(probe, "offline")
        self.assertEqual(len(self.calls()), 1)

    def test_only_public_messages_and_redacted_output(self):
        screen = io.StringIO()
        with contextlib.redirect_stdout(screen):
            for kind in ("reasoning", "agent_message"):
                event = {"type": "item.completed", "item": {"type": kind, "text": f"{kind} PASSWORD=secret123\x1b"}}
                review_pane.show_event(json.dumps(event))
            review_pane.show_event(b'bad json')
        self.assertEqual(screen.getvalue(), "agent_message PASSWORD=[REDACTED]\n")


def lead_smoke(kind):
    """Explicit interactive-environment smoke using only the temporary candidate and fixture reviewer."""
    managed = os.environ.get("HERDR_ENV", "0")
    case = ReviewPane("test_review_live_and_published")
    case.setUp()
    try:
        args, env, out, release, published = case.fixture_run(kind)
        env["HERDR_ENV"] = managed
        with subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as runner:
            try:
                case.wait_for_text(case.log, "argv")
                print(f"{kind} 모의 Reviewer 실행 중 · 15초 후 결과 게시", flush=True)
                time.sleep(15)
            finally:
                release.touch()
            stdout, stderr = runner.communicate(timeout=10)
        case.assertEqual(runner.returncode, 0, stderr)
        summary = json.loads(stdout)
        manifest = json.loads(Path(summary["manifest"]).read_text())
        case.assertEqual(manifest["review_sha256"], review_pane.ca.sha256(out.read_bytes()))
        case.assertEqual(out.read_text(), published)
        case.assertEqual(len(case.calls()), 1)
        print("PASS · Reviewer 1회 실행, 결과와 Manifest digest 일치", flush=True)
        time.sleep(3)  # allow the pane to drain the fixture artifact before teardown
    finally:
        case.tearDown()


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--lead-smoke" or sys.argv[2] not in ("review", "discussion"):
        sys.exit("usage: test_review_pane.py --lead-smoke review|discussion")
    lead_smoke(sys.argv[2])
