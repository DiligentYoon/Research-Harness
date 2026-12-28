"""F-DISC-1 (D-042): review_run.py --kind discussion, the advisory cross-family research discussion.

A fake codex backend returns a prepared final message; the runner must publish only a discussion/1
record for the exact commit and tree, bind every evidence file and pass images with -i.
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import review_run as rr  # noqa: E402

from test_contract_check import TEST_ROOT, sh  # noqa: E402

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


class Discussion(unittest.TestCase):  # F-DISC-1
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
        out = self.td / f"discussion.r{self.n}.md"
        env = {"FAKE_LOG": str(self.log), "FAKE_REVIEW": str(review), "CODEX_HOME": str(self.td / "codexhome")}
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

    def test_any_research_subject_without_a_campaign(self):
        # A design, derivation or direction discussion: a free subject label, no hypothesis under test,
        # math and direction proposals. Records written with an iteration id stay valid.
        for over in ({"id": "reward-design-r1", "iteration": "reward-design", "hypothesis_assessment": "not-applicable",
                      "expected_vs_actual": "no recorded predictions",
                      "proposals": [{"kind": "math", "text": "check the bound"},
                                    {"kind": "direction", "text": "study the failure mode first"}]},
                     {"iteration": "EXP-007"}, {"iteration": "lemma_2.v1"}, {"iteration": "campaign"}, {}):
            with self.subTest(over=over):
                code, out = self.run_discussion(discussion(self.commit, self.tree, **over))
                self.assertEqual(code, 0)
                self.assertTrue(out.exists())

    def test_round_and_evidence_dir_errors(self):  # F11, F12
        self.n += 1
        code, out = self.run_discussion(discussion(self.commit, self.tree, round=2))  # round 1 invoked
        self.assertEqual(code, 1)
        code, out = self.run_discussion(discussion(self.commit, self.tree, round=True))
        self.assertEqual(code, 1)
        for label in ("../x", "", "-x", "a" * 65, "two words"):
            code, out = self.run_discussion(discussion(self.commit, self.tree, iteration=label))
            self.assertEqual(code, 1, label)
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
