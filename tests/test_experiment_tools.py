"""F-SCI-1, F-SCI-2, F-REC-1 (exp_audit), F-PRIV-1 (redact), and draft_approval -> contract_check.
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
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
import draft_approval as da  # noqa: E402
import exp_audit as ea  # noqa: E402
import redact as rd  # noqa: E402

GITENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost", "GIT_COMMITTER_NAME": "t",
          "GIT_COMMITTER_EMAIL": "t@localhost", "GIT_CONFIG_GLOBAL": "/dev/null",
          "GIT_CONFIG_NOSYSTEM": "1", "PATH": "/usr/bin:/bin"}


def line(rid, arm, status, metric, split="train", selected_on="val", seed=1):
    return json.dumps({"run_id": rid, "arm": arm, "seed": seed, "split": split, "status": status,
                       "metric": metric, "selected_on": selected_on, "manifest": f"experiments/runs/{rid}.json"})


LEDGER = "\n".join([
    line("R001", "base", "planned", None), line("R001", "base", "ok", 0.50),
    line("R002", "base", "ok", 0.52, seed=2),
    line("R003", "new", "ok", 0.61), line("R004", "new", "crashed", None, seed=2),
    line("R005", "new", "planned", None, seed=3),
])


def claim(**over):
    c = {"metric": "heldout_success", "arms": ["base", "new"], "n": {"base": 2, "new": 2},
         "values": {"base": [0.50, 0.52], "new": [0.61, None]}, "runs": {"base": ["R001", "R002"], "new": ["R003", "R004"]}}
    c.update(over)
    return c


class ExpAudit(unittest.TestCase):
    def test_admissible_claim_counts_crashed_run(self):
        self.assertEqual(ea.audit(LEDGER, claim(), "heldout_success"), [])

    def test_F_SCI_1_omitted_failed_seed_and_wrong_metric(self):
        c = claim(n={"base": 2, "new": 1}, values={"base": [0.5, 0.52], "new": [0.61]},
                  runs={"base": ["R001", "R002"], "new": ["R003"]})
        r = ea.audit(LEDGER, c, "heldout_success")
        self.assertTrue(any("runs omitted ['R004']" in x for x in r), r)
        self.assertTrue(any("n=1 but 2" in x for x in r), r)
        r = ea.audit(LEDGER, claim(metric="train_reward"), "heldout_success")
        self.assertTrue(any("not the contract primary metric" in x for x in r), r)

    def test_F_SCI_2_selection_on_test(self):
        led = LEDGER + "\n" + line("R003", "new", "ok", 0.70, selected_on="test")
        r = ea.audit(led, claim(), "heldout_success")
        self.assertTrue(any("R003: selection on test data" in x for x in r), r)

    def test_F_REC_1_ambiguous_or_launched_blocks(self):
        for st in ("ambiguous", "launched"):
            led = LEDGER + "\n" + line("R005", "new", st, None, seed=3)
            r = ea.audit(led, claim(), "heldout_success")
            self.assertTrue(any(f"R005 is {st}" in x for x in r), r)

    def test_ledger_rejects_nan_and_duplicates(self):
        with self.assertRaises(ea.Bad):
            ea.latest(line("R1", "a", "ok", 1.0).replace("1.0", "NaN"))
        with self.assertRaises(ea.Bad):
            ea.latest('{"run_id": "R1", "run_id": "R2"}')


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
        self.assertIn("PATH=/usr/bin", out)  # non-secret names are kept

    def test_check_mode(self):
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as f:
            f.write("token=hf_ABCDEFGHIJKLMNOP\n")
        try:
            self.assertEqual(rd.main(["--check", f.name]), 1)
        finally:
            os.unlink(f.name)


class DraftApproval(unittest.TestCase):
    def test_draft_from_commit_and_unsigned_draft_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "r"
            repo.mkdir()
            run = lambda *a: subprocess.run(["/usr/bin/git", "-C", str(repo), *a], check=True,
                                            capture_output=True, env=GITENV).stdout.decode().strip()
            run("init", "-q")
            for k, v in {"research/CONTRACT.md": "c\n", "eval/a.py": "a\n", "eval/sub/b.py": "b\n",
                         "policy/p.py": "p\n"}.items():
                (repo / k).parent.mkdir(parents=True, exist_ok=True)
                (repo / k).write_text(v)
            run("add", "-A")
            run("commit", "-qm", "base")
            args = ["--repo", str(repo), "--commit", "HEAD", "--project", "toy", "--contract", "research/CONTRACT.md",
                    "--frozen", "eval/", "--editable", "policy/", "--argv-template", '["/usr/bin/python3", "{seed}"]',
                    "--slots", '{"seed": "[0-9]+"}', "--environment", '{"isaaclab": "2.3.2"}',
                    "--seeds-train", "1", "2", "--seeds-eval", "9", "--runs", "2", "--gpu-hours", "1.0",
                    "--expires", "2027-01-01T00:00:00+09:00"]
            a = da.build(self._ns(args))
            self.assertEqual([f["path"] for f in a["frozen"]], ["eval/a.py", "eval/sub/b.py"])
            self.assertEqual(a["base_tree"], run("rev-parse", "HEAD^{tree}"))
            self.assertEqual(a["approved_by"], "PENDING-HUMAN")
            bad = list(args)
            bad[bad.index("policy/")] = "eval/"
            with self.assertRaises(Exception):
                da.build(self._ns(bad))

    @staticmethod
    def _ns(args):
        ns = da.parser().parse_args(args)
        ns.repo = Path(ns.repo)
        return ns

if __name__ == "__main__":
    unittest.main()
