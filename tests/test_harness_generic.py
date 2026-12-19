"""D-033: the harness holds generic procedure only; project knowledge lives in the target repository.

Checks every tracked file except vendored third-party skills and the installed protected tools
(those change only through a human source review and reinstall, PROTECTED_OPS):
- no path into this host's home directory and no `~/Repos/` checkout path;
- project overlay templates carry placeholders, not real values;
- the harness tools start with no project environment on PATH;
- optionally, no term from the lead-local list ~/.research-harness/forbidden-terms.txt
  (one case-insensitive regex per line; the list stays outside this repository so the harness
  does not name the projects it must not know). Without the file that part is skipped, not passed.

Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "PATH": "/usr/bin:/bin", "LANG": "C"}
PROTECTED = {"scripts/contract_check.py", "scripts/research_launch.py", "scripts/sealed_entry.py"}
TERMS_FILE = Path.home() / ".research-harness" / "forbidden-terms.txt"
PERSONAL_PATH = re.compile(re.escape(str(Path.home())) + r"/|~/Repos/")  # this host's home; synthetic /home/alice stays


def tracked_files():
    out = subprocess.run(["/usr/bin/git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True,
                         env=GIT_ENV, check=True).stdout
    paths = [p.decode() for p in out.split(b"\0") if p]
    return [p for p in paths if not p.startswith("skills/vendor/") and p not in PROTECTED
            and p != "tests/test_harness_generic.py" and (ROOT / p).is_file()]


def text(path):
    try:
        return (ROOT / path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return ""


def forbidden_terms():
    lines = TERMS_FILE.read_text(encoding="utf-8").splitlines()
    return [re.compile(l, re.I) for l in (x.strip() for x in lines) if l and not l.startswith("#")]


class GenericHarness(unittest.TestCase):
    def test_no_personal_or_machine_paths(self):
        hits = [f"{p}:{n}" for p in tracked_files() for n, line in enumerate(text(p).splitlines(), 1)
                if PERSONAL_PATH.search(line)]
        self.assertEqual(hits, [])

    @unittest.skipUnless(TERMS_FILE.is_file(), "PENDING: no lead-local forbidden-terms list")
    def test_no_project_specific_terms(self):
        terms = forbidden_terms()
        self.assertTrue(terms, "the forbidden-terms list is empty")
        hits = [f"{p}:{n}: {t.pattern}" for p in tracked_files() for n, line in enumerate(text(p).splitlines(), 1)
                for t in terms if t.search(line)]
        self.assertEqual(hits, [])

    def test_detector_catches_a_planted_term_and_path(self):
        # Positive control for both scans: they must flag what they are meant to flag.
        self.assertTrue(PERSONAL_PATH.search(f"see {Path.home()}/notes"))
        self.assertFalse(PERSONAL_PATH.search("fixture /home/alice/x"))
        self.assertTrue(PERSONAL_PATH.search("cd ~/Repos/project"))
        self.assertFalse(PERSONAL_PATH.search("~/.research-harness/<project>/"))
        if TERMS_FILE.is_file():
            planted = TERMS_FILE.read_text(encoding="utf-8").splitlines()
            sample = next(l for l in planted if l.strip() and not l.startswith("#"))
            self.assertTrue(any(t.pattern == sample.strip() for t in forbidden_terms()))

    def test_overlay_templates_are_placeholders_only(self):
        tdir = ROOT / "templates" / "project-overlay"
        files = sorted(p for p in tdir.rglob("*") if p.is_file())
        self.assertTrue(files)
        version = re.compile(r"\bv?\d+\.\d+\.\d+\b")
        for p in files:
            s = p.read_text(encoding="utf-8")
            self.assertIsNone(version.search(s), f"{p.relative_to(ROOT)} pins a version")
            self.assertNotIn(".py", p.suffix, f"{p.relative_to(ROOT)}: executable project code in a template")
        self.assertIn("<FRAMEWORK>", (tdir / "AGENTS.section.md").read_text(encoding="utf-8"))

    def test_tools_start_without_a_project_environment(self):
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        for tool, args in (("channel_accept.py", ["--help"]), ("exp_audit.py", ["--help"]),
                           ("draft_approval.py", ["--help"]), ("redact.py", [])):  # redact filters stdin
            r = subprocess.run(["/usr/bin/python3", "-I", "-S", "-B", str(ROOT / "scripts" / tool), *args],
                               capture_output=True, env=env, cwd="/", stdin=subprocess.DEVNULL, timeout=60)
            self.assertEqual(r.returncode, 0, f"{tool}: {r.stderr.decode()[-300:]}")


if __name__ == "__main__":
    unittest.main()
