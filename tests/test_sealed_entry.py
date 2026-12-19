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
import sys, importlib.util, importlib.abc, importlib.machinery
sys.path.insert(0, %(scripts)r)
import sealed_entry as se
sys.path.append(%(orig)r)          # what the editable .pth line does
if %(preload)r:
    import tasks                    # a .pth line that imported research code early
if %(hostile)r:
    class F(importlib.abc.MetaPathFinder):  # an editable finder mapping a bound name elsewhere
        def find_spec(self, name, path, target=None):
            if name == "nsp2":              # a namespace split across two approved roots
                spec = importlib.machinery.ModuleSpec("nsp2", None, is_package=True)
                spec.submodule_search_locations = [%(td)r + "/a/nsp2", %(td)r + "/b/nsp2"]
                return spec
            if name == "nsp":               # a namespace split across an approved and another root
                spec = importlib.machinery.ModuleSpec("nsp", None, is_package=True)
                spec.submodule_search_locations = [%(dep)r + "/nsp", %(orig)r + "/nsp"]
                return spec
            if name == "__helper__":         # an easily-missed name supplied from elsewhere
                return importlib.util.spec_from_file_location(name, %(orig)r + "/only_original.py")
            if name == "extra":              # approved location at preflight, elsewhere afterwards
                self.n = getattr(self, "n", 0) + 1
                where = %(allow)r + "/extra.py" if self.n == 1 else %(orig)r + "/only_original.py"
                return importlib.util.spec_from_file_location(name, where)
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
        code = LAUNCH % {"scripts": str(ROOT / "scripts"), "orig": str(self.orig), "dep": str(self.dep),
                         "allow": str(self.td / "allow"), "td": str(self.td),
                         "preload": preload,
                         "hostile": hostile}
        e = {"PATH": "/usr/bin:/bin", "RESEARCH_SNAPSHOT": str(self.snap), "RESEARCH_RUN_DIR": str(self.run_dir),
             "RESEARCH_RUN_ID": "R001",
             "RESEARCH_DEPENDENCIES": json.dumps([{"path": "dep", "checkout": str(self.dep.parent),
                                                   "gitlink": "a" * 40, "head": "a" * 40, "clean": True}])}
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
        self.assertEqual(rec["modules"]["tasks"]["source"], "snapshot")
        self.assertEqual((rec["modules"]["lib"]["source"], rec["modules"]["lib"]["gitlink"]), ("dependency", "a" * 40))

    def test_dep_must_be_the_checkout_the_checker_verified(self):
        other = self.td / "other" / "src"
        (other / "lib").mkdir(parents=True)
        (other / "lib" / "__init__.py").write_text("WHERE = 'other checkout'\n")
        for env in ({}, {"RESEARCH_DEPENDENCIES": "[]"}, {"RESEARCH_DEPENDENCIES": "{bad"}):
            with self.subTest(env=env):
                opts = ["--src", "src", "--dep", str(other), "--check", "lib"]
                r = self.run_entry(opts, env=env)
                self.assertEqual(r.returncode, 3, r.stderr)
        r = self.run_entry(self.base_opts(), env={"RESEARCH_DEPENDENCIES": json.dumps(
            [{"path": "dep", "checkout": str(self.dep.parent), "gitlink": "a" * 40, "clean": False}])})
        self.assertEqual(r.returncode, 3)
        self.assertIn("not inside a dependency checkout verified", r.stderr)

    def test_extension_module_and_script_dir_names_are_bound(self):
        (self.snap / "src" / "fastops.cpython-311-x86_64-linux-gnu.so").write_bytes(b"")
        (self.orig / "fastops.py").write_text("X = 1\n")
        (self.snap / "src" / "tasks" / "train.py").write_text("import fastops\n")
        r = self.run_entry(["--src", "src"], env={"RESEARCH_DEPENDENCIES": "[]"})
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stdout)
        self.assertRegex(r.stderr, "ImportError|not found under its approved root|invalid ELF|too short")

    def test_namespace_check_covers_every_location(self):
        for root in (self.dep, self.orig):
            (root / "nsp" / "part").mkdir(parents=True)
        r = self.run_entry(["--src", "src", "--allow", str(self.dep), "--check", "nsp"], hostile=True, env={"RESEARCH_DEPENDENCIES": "[]"})
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("unapproved location", r.stderr)

    def test_verified_dependency_must_be_bound_by_dep(self):
        other = self.td / "other" / "src"
        (other / "lib").mkdir(parents=True)
        (other / "lib" / "__init__.py").write_text("WHERE = 'other'\n")
        r = self.run_entry(["--src", "src", "--allow", str(other), "--check", "lib"])
        self.assertEqual(r.returncode, 3)
        self.assertIn("no --dep names its checkout", r.stderr)

    def test_dunder_module_name_is_bound_to_the_snapshot(self):
        (self.snap / "src" / "__helper__.py").write_text("WHERE = 'sealed'\n")
        (self.snap / "src" / "tasks" / "train.py").write_text("import __helper__\nprint(__helper__.WHERE)\n")
        r = self.run_entry(["--src", "src"], hostile=True, env={"RESEARCH_DEPENDENCIES": "[]"})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("outside its approved root", r.stderr)

    def test_check_only_name_stays_bound_for_later_imports(self):
        (self.td / "allow").mkdir()
        (self.td / "allow" / "extra.py").write_text("X = 1\n")
        (self.snap / "src" / "tasks" / "train.py").write_text("import extra\n")
        # preflight resolves `extra` under the --allow root; a finder then supplies it from elsewhere
        r = self.run_entry(["--src", "src", "--dep", str(self.dep), "--allow", str(self.td / "allow"),
                            "--check", "extra"], hostile=True)
        rec = self.imports()
        self.assertTrue(rec["modules"]["extra"]["origin"].startswith(str((self.td / "allow").resolve())))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("outside its approved root", r.stderr)

    def test_dependency_names_cannot_come_from_another_copy(self):
        """--dep names only a subdirectory of the verified checkout; `lib` from a second copy via --allow is refused."""
        (self.dep.parent / "assets").mkdir()
        (self.dep.parent / "assets" / "meshes.py").write_text("M = 1\n")
        other = self.td / "other" / "src"
        (other / "lib").mkdir(parents=True)
        (other / "lib" / "__init__.py").write_text("WHERE = 'other'\n")
        (self.dep.parent / "assets" / "meshes.py").unlink()  # a data directory: provides no import name
        (self.dep.parent / "assets" / "robot.urdf").write_text("<robot/>\n")
        r = self.run_entry(["--src", "src", "--dep", str(self.dep.parent / "assets"), "--allow", str(other),
                            "--check", "lib"])
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("provides no importable top-level name", r.stderr)

    def test_inert_files_elsewhere_in_the_checkout_do_not_matter(self):
        (self.dep.parent / "docs").mkdir()
        (self.dep.parent / "docs" / "json.py").write_text("# example\n")  # T030 control: must not refuse
        r = self.run_entry(self.base_opts())
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_namespace_across_two_approved_roots_is_refused_cleanly(self):
        for root in (self.td / "a", self.td / "b"):
            (root / "nsp2").mkdir(parents=True)
        r = self.run_entry(["--src", "src", "--allow", str(self.td / "a"), "--allow", str(self.td / "b"),
                            "--check", "nsp2"], hostile=True, env={"RESEARCH_DEPENDENCIES": "[]"})
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("spanning several approved roots", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_run_dir_must_be_the_cwd(self):
        other = self.td / "run2"
        other.mkdir()
        r = self.run_entry(self.base_opts(), env={"RESEARCH_RUN_DIR": str(other)})
        self.assertEqual(r.returncode, 3)
        self.assertIn("not the current working directory", r.stderr)
        r = self.run_entry(self.base_opts() + ["--cwd-link", "src/tasks"])
        self.assertIn("one top-level name", r.stderr)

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
        r = self.run_entry(["--src", "src", "--allow", str(self.snap / "src")], env={"RESEARCH_DEPENDENCIES": "[]"})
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
