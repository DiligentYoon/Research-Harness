"""D-027 runtime import checks for scripts/sealed_entry.py.

The research env's editable install puts the ORIGINAL checkout on sys.path through a site .pth
line. The tests emulate that with a small launcher that inserts the original root (and, where
a case needs it, a hostile finder or a preloaded module) before calling sealed_entry.main.
Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCH = """
import sys, importlib.util, importlib.abc
sys.path.insert(0, %(scripts)r)
import sealed_entry as se
sys.path.append(%(orig)r)          # what the editable .pth line does
if %(preload)r:
    import tasks                    # a .pth line that imported research code early
if %(hostile)r:
    class F(importlib.abc.MetaPathFinder):  # an editable finder mapping a bound name elsewhere
        def find_spec(self, name, path, target=None):
            if name == "tasks":
                return importlib.util.spec_from_file_location("tasks", %(orig)r + "/tasks/__init__.py",
                    submodule_search_locations=[%(orig)r + "/tasks"])
    sys.meta_path.insert(0, F())
sys.exit(se.main(sys.argv[1:]))
"""


class SealedEntry(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        td = self.td = Path(self._td.name)
        self.snap = td / "snap"
        self.orig = td / "orig" / "src"
        self.dep = td / "dep" / "src"
        self.run_dir = td / "run"
        for root, marker in ((self.snap / "src", "sealed"), (self.orig, "original")):
            (root / "tasks").mkdir(parents=True)
            (root / "tasks" / "__init__.py").write_text(f"WHERE = {marker!r}\n")
            (root / "tasks" / "cfg.yaml").write_text(f"{marker}\n")
        (self.orig / "only_original.py").write_text("X = 1\n")
        (self.dep / "lib").mkdir(parents=True)
        (self.dep / "lib" / "__init__.py").write_text("WHERE = 'dependency'\n")
        script = self.snap / "src" / "tasks" / "train.py"
        script.write_text(
            "import sys, tasks, lib\n"
            "print(tasks.WHERE, lib.WHERE, sys.argv[1:], open('src/tasks/cfg.yaml').read().strip()"
            " if __import__('os').path.exists('src') else '-')\n")
        self.run_dir.mkdir()

    def tearDown(self):
        self._td.cleanup()

    def run_entry(self, opts, script="src/tasks/train.py", args=("--seed", "1"), preload=False, hostile=False,
                  env=None):
        code = LAUNCH % {"scripts": str(ROOT / "scripts"), "orig": str(self.orig), "preload": preload,
                         "hostile": hostile}
        e = {"PATH": "/usr/bin:/bin", "RESEARCH_SNAPSHOT": str(self.snap), "RESEARCH_RUN_DIR": str(self.run_dir),
             "RESEARCH_RUN_ID": "R001"}
        e.update(env or {})
        return subprocess.run(["/usr/bin/python3", "-I", "-c", code, *opts, "--", script, *args],
                              capture_output=True, text=True, timeout=60, cwd=self.run_dir, env=e)

    def base_opts(self):
        return ["--src", "src", "--dep", str(self.dep), "--check", "tasks", "--check", "lib"]

    def imports(self):
        return json.loads((self.run_dir / "imports.json").read_text())

    def test_sealed_code_and_approved_dependency_are_used(self):
        r = self.run_entry(self.base_opts() + ["--cwd-link", "src"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), ["sealed", "dependency", "['--seed',", "'1']", "sealed"])
        rec = self.imports()
        self.assertTrue(rec["modules"]["tasks"]["origin"].startswith(str(self.snap.resolve())))
        self.assertTrue(rec["modules"]["lib"]["origin"].startswith(str(self.dep.resolve())))
        self.assertIn(str(self.orig), rec["dropped"])            # the editable original entry is removed
        self.assertNotIn(str(self.orig), rec["sys_path"])
        self.assertEqual((rec["schema"], rec["run_id"]), ("imports/1", "R001"))

    def test_unapproved_dependency_location_refused(self):
        os.rename(self.dep / "lib", self.orig / "lib")            # lib now only exists in the original tree
        r = self.run_entry(["--src", "src", "--check", "lib"])
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("REFUSED", r.stderr)
        self.assertFalse((self.run_dir / "imports.json").exists())

    def test_preloaded_research_module_refused(self):
        r = self.run_entry(self.base_opts(), preload=True)
        self.assertEqual(r.returncode, 3)
        self.assertIn("already imported", r.stderr)

    def test_bound_name_resolving_outside_its_root_refused(self):
        r = self.run_entry(self.base_opts(), hostile=True)
        self.assertEqual(r.returncode, 3)
        self.assertIn("outside its approved root", r.stderr)

    def test_original_only_module_not_reachable(self):
        (self.snap / "src" / "tasks" / "train.py").write_text("import only_original\n")
        r = self.run_entry(self.base_opts())
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("No module named 'only_original'", r.stderr)

    def test_environment_and_paths_validated(self):
        for env, msg in (({"RESEARCH_SNAPSHOT": ""}, "RESEARCH_SNAPSHOT"),
                         ({"RESEARCH_RUN_DIR": "relative"}, "RESEARCH_RUN_DIR")):
            with self.subTest(msg=msg):
                r = self.run_entry(self.base_opts(), env=env)
                self.assertEqual(r.returncode, 3)
                self.assertIn(msg, r.stderr)
        for script in ("../orig/src/tasks/__init__.py", str(self.orig / "tasks" / "__init__.py"), "src/none.py"):
            with self.subTest(script=script):
                r = self.run_entry(self.base_opts(), script=script)
                self.assertEqual(r.returncode, 3)
        r = self.run_entry(["--src", "src", "--dep", str(self.snap / "src")])
        self.assertIn("overlaps the snapshot", r.stderr)

    def test_name_bound_by_two_roots_refused(self):
        (self.dep / "tasks").mkdir()
        r = self.run_entry(self.base_opts())
        self.assertEqual(r.returncode, 3)
        self.assertIn("provided by two roots", r.stderr)

    def test_imports_record_is_create_only(self):
        self.assertEqual(self.run_entry(self.base_opts()).returncode, 0)
        r = self.run_entry(self.base_opts())
        self.assertEqual(r.returncode, 3)
        self.assertIn("File exists", r.stderr)


if __name__ == "__main__":
    unittest.main()
