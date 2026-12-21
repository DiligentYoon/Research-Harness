"""review_git.py: the reviewer's git subset starts no process but git (D-038, CL2 F2).

Run: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_channel_accept import TEST_ROOT  # noqa: E402

TOOL = [sys.executable, "-I", "-S", "-B", str(ROOT / "scripts" / "review_git.py")]
HELPER = "#!/bin/sh\necho \"$0 $*\" >> {marker}\ncat >/dev/null 2>&1\necho converted\n"


def git(cwd, *args, env=None):
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


class ReviewGit(unittest.TestCase):
    def setUp(self):
        TEST_ROOT.mkdir(parents=True, exist_ok=True)
        self._td = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        td = Path(os.path.realpath(self._td.name))
        self.ws = td / "review-run-test" / "workspace"
        self.ws.mkdir(parents=True)
        self.marker = td / "helper-ran"
        self.bin = td / "bin"
        self.bin.mkdir()
        for name in ("gpg", "gpgsm", "ssh-keygen", "helper"):  # stand-ins: any run leaves a line in the marker
            (self.bin / name).write_text(HELPER.format(marker=self.marker))
            (self.bin / name).chmod(0o755)
        helper = str(self.bin / "helper")
        ident = ["-c", "user.name=t", "-c", "user.email=t@t"]
        git(self.ws, "init", "-q")
        (self.ws / "a.txt").write_text("one\n")
        (self.ws / ".gitattributes").write_text("*.txt diff=tx filter=fx\n")
        git(self.ws, "add", "-A")
        git(self.ws, *ident, "commit", "-q", "-m", "base")
        (self.ws / "a.txt").write_text("two\n")
        git(self.ws, "add", "-A")
        git(self.ws, *ident, "commit", "-q", "-m", "change")
        parent, tree = git(self.ws, "rev-parse", "HEAD"), git(self.ws, "rev-parse", "HEAD^{tree}")
        signed = (f"tree {tree}\nparent {parent}\nauthor t <t@t> 1700000000 +0000\ncommitter t <t@t> 1700000000 +0000\n"
                  "gpgsig -----BEGIN PGP SIGNATURE-----\n \n iQEzBAABCAAdFiEE\n -----END PGP SIGNATURE-----\n\nsigned\n")
        obj = td / "signed-commit"
        obj.write_text(signed)
        oid = git(self.ws, "hash-object", "-t", "commit", "-w", str(obj))
        git(self.ws, "update-ref", "HEAD", oid)
        # Helpers the host, the user and the repository's own config would start in plain git.
        for key, value in (("diff.external", helper), ("core.pager", helper), ("core.fsmonitor", helper),
                           ("diff.tx.textconv", helper), ("filter.fx.clean", helper), ("log.showSignature", "true"),
                           ("gpg.program", helper)):
            git(self.ws, "config", key, value)
        user_config = td / "user.gitconfig"
        user_config.write_text(f"[core]\n\tpager = {helper}\n[diff]\n\texternal = {helper}\n")
        (self.ws / "a.txt").write_text("three\n")  # a worktree change: status and diff look at it
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ.get('PATH', os.defpath)}", GIT_EXTERNAL_DIFF=helper,
                        GIT_PAGER=helper, GIT_CONFIG_GLOBAL=str(user_config), GIT_DIR=str(td))

    def tearDown(self):
        self._td.cleanup()

    def rg(self, *args, cwd=None):
        return subprocess.run([*TOOL, *args], cwd=cwd or self.ws, env=self.env, capture_output=True, text=True)

    def helpers_ran(self):
        return self.marker.read_text() if self.marker.exists() else ""

    def test_plain_git_starts_the_signature_verifier_the_subset_does_not(self):
        """The CL2 F2 reproduction: in plain git, --show-signature writes a temporary file and starts gpg."""
        plain = {k: v for k, v in self.env.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "-c", "gpg.program=gpg", "log", "--show-signature", "-1"], cwd=self.ws, env=plain,
                       capture_output=True, check=False)
        self.assertIn("--verify", self.helpers_ran(), "the stand-in gpg is what plain git runs")
        self.marker.unlink()
        for args in (["log", "--show-signature", "-1"], ["show", "--show-signature", "-s"],
                     ["log", "--format=%G?", "-1"], ["log", "--pretty=format:%GG", "-1"], ["show", "--format=%GK"]):
            with self.subTest(args):
                r = self.rg(*args)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("not in the reviewer's git subset", r.stderr)
        self.assertEqual(self.helpers_ran(), "")

    def test_read_only_inspection_works_and_starts_no_helper(self):
        for args in (["status", "--short"], ["status"], ["rev-parse", "HEAD"], ["log", "--oneline", "-n", "3"],
                     ["log", "-p", "-1"], ["log", "--stat", "--format=fuller", "-2"], ["show", "HEAD~1"],
                     ["show", "HEAD~1:a.txt"], ["diff"], ["diff", "HEAD~2", "HEAD", "--", "a.txt"],
                     ["diff", "--stat", "-U5", "HEAD~2"], ["ls-files", "-s"], ["ls-tree", "-r", "HEAD"],
                     ["cat-file", "-p", "HEAD"], ["blame", "-L", "1,1", "HEAD", "--", "a.txt"],
                     ["merge-base", "--is-ancestor", "HEAD~1", "HEAD"], ["rev-list", "--count", "HEAD"]):
            with self.subTest(args):
                r = self.rg(*args)
                self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.helpers_ran(), "", "no pager, diff, textconv, filter, fsmonitor or signature helper ran")
        self.assertIn("signed", self.rg("log", "-1").stdout, "log.showSignature from the repository is off too")

    def test_anything_outside_the_subset_is_refused(self):
        for args in (["grep", "-Otouch x", "x"], ["-C", "/", "log"], ["config", "--list"], ["fetch", "origin"],
                     ["diff", "--output=/tmp/x"], ["diff", "--no-index", "/etc/hostname", "a.txt"], ["diff", "--ext-diff"],
                     ["diff", "--textconv"], ["log", "--format=%H"], ["log", "-n"], ["log", "-n", "x"],
                     ["cat-file", "--textconv", "HEAD:a.txt"], ["blame", "--contents", "/etc/hostname", "a.txt"],
                     ["log", "--exec-path=/tmp"], []):
            with self.subTest(args):
                r = self.rg(*args)
                self.assertEqual((r.returncode, r.stdout), (2, ""), r.stderr)
                self.assertIn("refused", r.stderr)
        self.assertEqual(self.helpers_ran(), "")

    def test_git_is_never_resolved_inside_the_candidate(self):
        """V2C1 F1: empty or relative PATH entries, which resolve against the workspace, are ignored."""
        fake = self.ws / "git"  # what a candidate could commit
        fake.write_text(HELPER.format(marker=self.marker))
        fake.chmod(0o755)
        for path in (f":{self.env['PATH']}", f".:{self.env['PATH']}", f"./:{self.env['PATH']}"):
            with self.subTest(path):
                self.env["PATH"] = path
                r = self.rg("rev-parse", "HEAD")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertRegex(r.stdout.strip(), r"^[0-9a-f]{40}$")
        self.env["PATH"] = "."
        r = self.rg("rev-parse", "HEAD")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not on an absolute PATH entry", r.stderr)
        self.env["PATH"] = str(self.ws)
        r = self.rg("rev-parse", "HEAD")
        self.assertEqual(r.returncode, 2)
        self.assertIn("git resolves inside the review workspace", r.stderr)
        self.assertEqual(self.helpers_ran(), "")

    def test_only_the_review_workspace_repository(self):
        """Outside the workspace nothing runs; a repository-shaped directory in the candidate is ignored."""
        r = self.rg("status", cwd=self.ws.parent)
        self.assertEqual(r.returncode, 2)
        self.assertIn("run inside the review workspace", r.stderr)
        bare = self.ws / "fake"  # what a candidate could commit: a bare-repository layout with its own config
        git(bare.parent, "init", "-q", "--bare", str(bare))
        git(bare, "config", "core.fsmonitor", str(self.bin / "helper"))
        r = self.rg("status", "--short", cwd=bare)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("../a.txt", r.stdout, "git ran on the workspace: paths are shown relative to fake/")
        self.assertEqual(self.helpers_ran(), "")


if __name__ == "__main__":
    unittest.main()
