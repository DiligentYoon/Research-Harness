"""D-036: token usage is recorded only as reported, per stage (scripts/usage_record.py).

Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import usage_record as ur  # noqa: E402
from test_channel_accept import TEST_ROOT  # noqa: E402


def codex_line(rid, t, model="model-o", **usage):
    u = {"input_tokens": 100, "cached_input_tokens": 60, "cache_write_input_tokens": 0, "output_tokens": 10,
         "reasoning_output_tokens": 4, "total_tokens": 110}
    u.update(usage)
    u = {k: v for k, v in u.items() if v is not ...}
    return json.dumps({"timestamp": t, "type": "token_usage_record",
                       "payload": {"response_id": rid, "model": model, "usage": u}})


def claude_line(mid, t, model="model-c", **usage):
    u = {"input_tokens": 5, "cache_creation_input_tokens": 200, "cache_read_input_tokens": 1000,
         "output_tokens": 50, "output_tokens_details": {"thinking_tokens": 20}}
    u.update(usage)
    u = {k: v for k, v in u.items() if v is not ...}
    return json.dumps({"type": "assistant", "timestamp": t, "message": {"id": mid, "model": model, "usage": u}})


class Usage(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.td = Path(self._td.name)
        self.store = self.td / "store"

    def tearDown(self):
        self._td.cleanup()

    def log(self, *ls, name="log.jsonl"):
        p = self.td / name
        p.write_text("\n".join(ls) + "\n")
        return p

    def record(self, source, path=None, stage="implementation", subject="T300", actor="codex", **kw):
        args = ["record", "--store", str(self.store), "--subject", subject, "--stage", stage, "--actor", actor,
                "--source", source]
        if path is not None:
            args += ["--file", str(path)]
        for k, v in kw.items():
            args += [f"--{k}", v]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            code = ur.main(args)
        return code, (json.loads(buf.getvalue()) if code == 0 else None)

    def summary(self, subject="T300"):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(ur.main(["summary", "--store", str(self.store), "--subject", subject]), 0)
        return json.loads(buf.getvalue())

    def test_codex_usage_is_summed_exactly_and_deduplicated(self):
        p = self.log(codex_line("r1", "2026-12-19T01:00:00Z"),
                     json.dumps({"type": "event_msg", "payload": {"type": "token_count"}}),
                     codex_line("r2", "2026-12-19T01:00:05Z", input_tokens=200, total_tokens=210),
                     codex_line("r2", "2026-12-19T01:00:05Z", input_tokens=200, total_tokens=210),
                     codex_line("r3", "2026-12-19T02:00:00Z"))
        code, r = self.record("codex-rollout", p, since="2026-12-19T10:00:00+09:00", until="2026-12-19T10:30:00+09:00")
        self.assertEqual(code, 0)
        self.assertTrue(r["usage_available"])
        self.assertEqual((r["responses"], r["input_tokens"], r["cached_input_tokens"], r["output_tokens"],
                          r["reasoning_output_tokens"], r["total_tokens"]), (2, 300, 120, 20, 8, 320))
        self.assertEqual((r["models"], r["provider"], r["derived"]), (["model-o"], "openai", []))
        self.assertEqual(r["window"]["wall_seconds"], 1800.0)
        self.assertEqual(len(list((self.store / "usage").glob("T300.implementation.*.json"))), 1)

    def test_claude_transcript_dedupes_by_message_and_marks_derived_fields(self):
        p = self.log(claude_line("m1", "2026-12-19T01:00:00Z", output_tokens=1),
                     claude_line("m1", "2026-12-19T01:00:01Z"),  # streamed update: last entry wins
                     claude_line("m2", "2026-12-19T01:00:02Z"),
                     json.dumps({"type": "user", "timestamp": "2026-12-19T01:00:03Z", "message": {"content": "x"}}))
        _, r = self.record("claude-transcript", p)
        self.assertEqual((r["responses"], r["input_tokens"], r["cached_input_tokens"], r["cache_write_input_tokens"],
                          r["output_tokens"], r["reasoning_output_tokens"], r["total_tokens"]),
                         (2, 2410, 2000, 400, 100, 40, 2510))
        self.assertEqual(r["reported"], {"cache_creation_input_tokens": 400, "cache_read_input_tokens": 2000,
                                         "input_tokens": 10, "output_tokens": 100})
        self.assertEqual(sorted(r["derived"]), ["input_tokens", "total_tokens"])

    def test_claude_print_json(self):
        p = self.td / "out.json"
        p.write_text(json.dumps({"type": "result", "usage": {"input_tokens": 3, "cache_creation_input_tokens": 7,
                                                             "cache_read_input_tokens": 90, "output_tokens": 12},
                                 "modelUsage": {"model-c": {}}}))
        _, r = self.record("claude-print-json", p)
        self.assertEqual((r["input_tokens"], r["output_tokens"], r["total_tokens"], r["reasoning_output_tokens"],
                          r["models"]), (100, 12, 112, None, ["model-c"]))

    def test_missing_field_is_null_not_guessed(self):
        p = self.log(codex_line("r1", "2026-12-19T01:00:00Z"),
                     codex_line("r2", "2026-12-19T01:00:01Z", reasoning_output_tokens=...))
        _, r = self.record("codex-rollout", p)
        self.assertTrue(r["usage_available"])
        self.assertIsNone(r["reasoning_output_tokens"])
        self.assertEqual(r["input_tokens"], 200)
        p = self.log(claude_line("m1", "2026-12-19T01:00:00Z", cache_read_input_tokens=...), name="c.jsonl")
        _, r = self.record("claude-transcript", p)
        self.assertEqual((r["input_tokens"], r["total_tokens"], r["output_tokens"]), (None, None, 50))
        self.assertEqual(r["derived"], [])

    def test_absent_usage_does_not_fail_the_workflow(self):
        p = self.log(json.dumps({"type": "event_msg", "timestamp": "2026-12-19T01:00:00Z", "payload": {}}))
        code, r = self.record("codex-rollout", p)
        self.assertEqual(code, 0)
        self.assertEqual((r["usage_available"], r["reason"], r["total_tokens"]),
                         (False, "no usage entries in the window", None))
        code, r = self.record("codex-rollout", self.td / "missing.jsonl")
        self.assertEqual(code, 0)
        self.assertFalse(r["usage_available"])
        self.assertIn("unreadable", r["reason"])
        code, r = self.record("none", stage="rerun")
        self.assertEqual((code, r["reason"], r["provider"]), (0, "LLM usage: none", None))

    def test_malformed_usage_yields_no_metric(self):
        cases = [codex_line("r1", "2026-12-19T01:00:00Z", output_tokens="10"),
                 codex_line("r1", "2026-12-19T01:00:00Z", output_tokens=-1),
                 codex_line("r1", "2026-12-19T01:00:00Z", output_tokens=True),
                 codex_line("r1", "2026-12-19T01:00:00Z", output_tokens=1.5),
                 codex_line("r1", "not a time"),
                 '{"type": "token_usage_record", "payload": {"response_id": "r1", "usage": {"output_tokens": 1}',
                 codex_line("r1", "2026-12-19T01:00:00Z").replace('"output_tokens": 10', '"output_tokens": 10, "output_tokens": 11')]
        for i, bad in enumerate(cases):
            p = self.log(codex_line("r0", "2026-12-19T01:00:00Z"), bad, name=f"bad{i}.jsonl")
            code, r = self.record("codex-rollout", p)
            self.assertEqual(code, 0)
            self.assertFalse(r["usage_available"], bad)
            self.assertTrue(r["reason"].startswith("malformed usage"), r["reason"])
            self.assertTrue(all(r[k] is None for k in ur.FIELDS), bad)

    def test_malformed_claude_usage_yields_no_metric(self):
        for i, bad in enumerate(["many", 7, ["x"]]):
            p = self.log(claude_line("m1", "2026-12-19T01:00:00Z", output_tokens_details=bad), name=f"c{i}.jsonl")
            _, r = self.record("claude-transcript", p)
            self.assertFalse(r["usage_available"], bad)
            self.assertTrue(all(r[k] is None for k in ur.FIELDS))
        p = self.log(claude_line("m1", "2026-12-19T01:00:00Z", output_tokens_details={"thinking_tokens": "3"}),
                     name="c9.jsonl")
        self.assertFalse(self.record("claude-transcript", p)[1]["usage_available"])

    def test_usage_errors_exit_2(self):
        self.assertEqual(self.record("codex-rollout")[0], 2)  # no --file
        self.assertEqual(self.record("none", self.td / "x")[0], 2)  # --file with none
        self.assertEqual(self.record("none", stage="Review Round")[0], 2)
        self.assertEqual(self.record("none", since="2026-12-19T01:00:00")[0], 2)  # no offset
        out = self.td / "o.json"
        out.write_text("{}")
        self.assertEqual(self.record("claude-print-json", out, since="2026-12-19T01:00:00Z")[0], 2)  # no window

    def test_summary_per_stage_with_outcome_links(self):
        impl = self.log(codex_line("r1", "2026-12-19T01:00:00Z", total_tokens=300), name="impl.jsonl")
        rev1 = self.log(claude_line("m1", "2026-12-19T02:00:00Z"), name="rev1.jsonl")
        self.record("codex-rollout", impl, stage="implementation", tier="critical",
                    since="2026-12-19T01:00:00Z", until="2026-12-19T01:10:00Z")
        self.record("claude-transcript", rev1, stage="review-round-1",
                    since="2026-12-19T02:00:00Z", until="2026-12-19T02:05:00Z")
        self.record("none", stage="rerun", since="2026-12-19T03:00:00Z", until="2026-12-19T03:01:00Z")
        (self.store / "acceptance").mkdir()
        acc = {"schema": "acceptance/1", "task_id": "T300", "task_sha256": "1" * 64, "result_sha256": "2" * 64,
               "target_commit": "3" * 40, "target_tree": "4" * 40, "contract_sha256": None, "approval_sha256": None,
               "evidence": [], "reruns": [], "review": None, "verdict": "accepted", "reasons": [],
               "decided_at": "2026-12-19T03:00:00+09:00"}  # written before D-038: deterministic only
        (self.store / "acceptance" / "T300.json").write_text(json.dumps(acc))
        (self.store / "reviews").mkdir()
        (self.store / "reviews" / "T300.r1.20261219T020500.abcdef.json").write_text(
            json.dumps({"gate": "pass", "findings": {"total": 2, "confirmed": 1, "false": 1, "unverified": 0}}))
        s = self.summary()
        self.assertEqual(s["stages"]["implementation"]["total_tokens"], 300)
        self.assertEqual(s["stages"]["review-round-1"]["total_tokens"], 1255)
        self.assertEqual(s["stages"]["rerun"], {"records": 1, "llm_usage": "none"})
        self.assertEqual(s["total"]["total_tokens"], 1555)
        self.assertEqual(s["review_share_percent"], round(100 * 1255 / 1555, 1))
        self.assertEqual((s["tiers"], s["wall_seconds"]), (["critical"], 960.0))
        self.assertEqual(s["observed"], {"acceptance_record": True, "rejection_records": 0, "latest_review_gate": "pass",
                                         "latest_review_findings": {"total": 2, "confirmed": 1, "false": 1, "unverified": 0}})

    def test_summary_per_actor_and_kind(self):
        impl = self.log(codex_line("r1", "2026-12-19T01:00:00Z", total_tokens=300), name="impl.jsonl")
        rev = self.log(claude_line("m1", "2026-12-19T02:00:00Z"), name="rev.jsonl")
        disc = self.log(codex_line("r2", "2026-12-19T04:00:00Z", total_tokens=500), name="disc.jsonl")
        self.record("codex-rollout", impl, stage="implementation", since="2026-12-19T01:00:00Z",
                    until="2026-12-19T01:10:00Z")
        self.record("claude-transcript", rev, stage="review-round-1", actor="lead", since="2026-12-19T02:00:00Z",
                    until="2026-12-19T02:05:00Z")
        self.record("codex-rollout", disc, stage="discussion-i002", since="2026-12-19T04:00:00Z",
                    until="2026-12-19T04:02:00Z")
        self.record("none", stage="rerun", actor="lead", since="2026-12-19T03:00:00Z", until="2026-12-19T03:01:00Z")
        s = self.summary()
        self.assertEqual({a: (v["records"], v["providers"], v["total_tokens"], v["wall_seconds"])
                          for a, v in s["by_actor"].items()},
                         {"codex": (2, ["openai"], 800, 720.0), "lead": (2, ["anthropic"], 1255, 360.0)})
        self.assertEqual({k: (v["records"], v["model_records"], v["total_tokens"]) for k, v in s["by_kind"].items()},
                         {"implementation": (1, 1, 300), "review": (1, 1, 1255), "discussion": (1, 1, 500),
                          "other": (1, 0, 0)})
        self.assertEqual(ur.kind_of("reviewer-notes"), "other", "a prefix counts only as a whole word")

    def test_the_summary_is_never_completion_authority(self):
        """V2F1 F4: the summary observes records; it never reports accepted, final or complete, whatever
        the store holds (a completion record, a Critical acceptance, a missing issued task)."""
        self.record("none", stage="rerun", since="2026-12-19T03:00:00Z", until="2026-12-19T03:01:00Z")
        (self.store / "acceptance").mkdir(parents=True)
        (self.store / "acceptance" / "T300.json").write_text(json.dumps({"tier": "critical"}))
        (self.store / "completion").mkdir()
        (self.store / "completion" / "T300.json").write_text(json.dumps({"schema": "completion/1"}))
        s = self.summary()
        self.assertNotIn("outcome", s)
        flat = json.dumps(s)
        for word in ('"final"', '"accepted"', '"completed"', '"complete"'):
            self.assertNotIn(word, flat)
        self.assertEqual(s["observed"]["acceptance_record"], True)

    def test_summary_total_is_null_when_any_stage_is_unavailable(self):
        self.record("codex-rollout", self.log(codex_line("r1", "2026-12-19T01:00:00Z")))
        self.record("codex-rollout", self.td / "missing.jsonl", stage="review-round-1")
        s = self.summary()
        self.assertEqual(s["stages"]["implementation"]["total_tokens"], 110)
        self.assertEqual(s["stages"]["review-round-1"]["unavailable"], 1)
        self.assertIsNone(s["total"]["total_tokens"])
        self.assertIsNone(s["review_share_percent"])

    def test_no_estimation_code_path(self):
        src = (ROOT / "scripts" / "usage_record.py").read_text()
        self.assertNotIn("len(", src.split("def aggregate")[0].split("def lines")[0])
        self.assertNotRegex(src, r"tiktoken|tokenizer|/ *4\b|chars")


if __name__ == "__main__":
    unittest.main()
