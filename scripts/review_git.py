#!/usr/bin/python3 -IS
"""The only git a reviewer without an OS sandbox may run (D-038): a fixed subset of read-only
inspection, on the review workspace's own repository, that starts no process but git.

  review_git.py SUBCOMMAND [OPTION]... [REVISION | PATH]... [-- PATH...]

Invariant: whatever the arguments, a git found on an absolute PATH entry outside the workspace runs on
<tmp>/review-run-*/workspace/.git (found from the working directory; anything else is refused) and
starts no helper: no pager, external diff,
text conversion, filter, fsmonitor, hook, credential helper, signature verifier or network
transport, whether the candidate, the user or the host configured it. That holds because
- only the subcommands and options listed in ALLOWED run; any other argument starting with "-" is
  refused, so nothing that writes a file, reads outside the repository or verifies a signature
  (--output, --no-index, --ext-diff, --textconv, --show-signature, %G formats, ...) gets through;
- git sees no global, system or caller configuration (GIT_CONFIG_GLOBAL=/dev/null,
  GIT_CONFIG_NOSYSTEM=1, a new environment); it reads no attributes (--attr-source is the empty
  tree), so the candidate's .gitattributes select no driver; and the command line turns off what the
  repository's own configuration (written by review_run.py, never by the candidate) could name.
Prints git's output; exits with git's status, or 2 when refused.
"""
import os
import re
import shutil
import subprocess
import sys

WORKSPACE = re.compile(r"/.+/review-run-[^/]+/workspace")  # review_run.WORKSPACE

# Options that take no value, and options that take a value (given as --opt=VALUE or -oVALUE, or for
# the few in SEPARATE as the next argument), per subcommand.
DIFF = {"-p", "-u", "--patch", "--no-patch", "-s", "--stat", "--shortstat", "--numstat", "--dirstat",
        "--name-only", "--name-status", "--summary", "--raw", "--check", "-w", "--ignore-all-space", "-b",
        "--ignore-space-change", "--ignore-blank-lines", "--ignore-cr-at-eol", "-M", "-C", "--find-renames",
        "--find-copies", "--no-renames", "--minimal", "--patience", "--histogram", "--no-color", "--word-diff",
        "-R", "--full-index", "--abbrev", "--no-prefix", "--relative", "--text", "-a", "--exit-code", "--quiet"}
DIFF_VALUE = re.compile(r"-U[0-9]+|--unified=[0-9]+|--stat=[0-9,]+|--diff-filter=[ACDMRTUXB*a-z]+|"
                        r"--abbrev=[0-9]+|-M[0-9]+%?|-C[0-9]+%?|--find-renames=[0-9]+%?|--color=never|"
                        r"--word-diff=(plain|porcelain|none)")
FORMATS = "oneline|short|medium|full|fuller|reference|raw"
HISTORY = DIFF | {"--oneline", "--graph", "--decorate", "--no-decorate", "--reverse", "--first-parent",
                  "--no-merges", "--merges", "--all", "--follow", "-m", "--cc", "--parents", "--children",
                  "--left-right", "--boundary", "--topo-order", "--date-order", "--abbrev-commit",
                  "--no-abbrev-commit", "--full-history", "--simplify-merges", "--ancestry-path", "-i",
                  "--regexp-ignore-case", "--pickaxe-regex", "--pickaxe-all", "--all-match", "--invert-grep",
                  "--name-only", "--no-walk"}
HISTORY_VALUE = re.compile(DIFF_VALUE.pattern + rf"|-[0-9]+|--max-count=[0-9]+|--skip=[0-9]+|"
                           rf"--(since|until|after|before)=.+|--(author|committer|grep)=.+|-S.+|-G.+|"
                           rf"--(pretty|format)=({FORMATS})|--date=(relative|local|iso|iso-strict|rfc|short|raw|unix)")
ALLOWED = {
    "status": ({"-s", "--short", "--porcelain", "-b", "--branch", "--long", "-uno", "-unormal", "-uall"},
               re.compile(r"--porcelain=v[12]|--untracked-files=(no|normal|all)")),
    "rev-parse": ({"--verify", "-q", "--quiet", "--short", "--abbrev-ref", "--show-toplevel", "--symbolic-full-name"},
                  re.compile(r"--short=[0-9]+")),
    "log": (HISTORY, HISTORY_VALUE),
    "show": (HISTORY, HISTORY_VALUE),
    "diff": (DIFF | {"--cached", "--staged", "--merge-base"}, DIFF_VALUE),
    "ls-files": ({"-c", "--cached", "-o", "--others", "-m", "--modified", "-d", "--deleted", "-s", "--stage",
                  "--exclude-standard", "--directory", "--full-name", "--error-unmatch"}, None),
    "ls-tree": ({"-r", "-t", "-d", "-l", "--long", "--name-only", "--name-status", "--full-tree", "--full-name"},
                None),
    "cat-file": ({"-p", "-t", "-s", "-e"}, None),
    "blame": ({"-w", "-s", "-e", "-l", "-t", "-n", "-f", "-M", "-C", "--root", "--porcelain", "--line-porcelain",
               "--show-name", "--show-number"}, re.compile(r"-L[0-9]+(,[0-9+-]+)?|-M[0-9]+|-C[0-9]+")),
    "merge-base": ({"--is-ancestor", "--all", "--independent", "--octopus"}, None),
    "rev-list": ({"--count", "--reverse", "--first-parent", "--no-merges", "--merges", "--all", "--topo-order",
                  "--parents", "--ancestry-path"}, re.compile(r"--max-count=[0-9]+|-[0-9]+|--skip=[0-9]+")),
}
SEPARATE = {"log": {"-n"}, "show": {"-n"}, "rev-list": {"-n"}, "blame": {"-L"}}
NUMBER = re.compile(r"[0-9]+")
LINES = re.compile(r"[0-9]+(,[0-9+-]+)?")
# What the repository's own configuration could otherwise turn on; the command line wins over it.
CONFIG = ("core.fsmonitor=false", "core.hooksPath=/dev/null", "core.pager=cat", "core.sshCommand=false",
          "core.askPass=false", "credential.helper=", "safe.bareRepository=explicit", "log.showSignature=false",
          "protocol.allow=never", "color.ui=never")
NO_HELPERS = {"diff": ("--no-ext-diff", "--no-textconv"), "log": ("--no-ext-diff", "--no-textconv"),
              "show": ("--no-ext-diff", "--no-textconv"), "blame": ("--no-textconv",)}
# Attributes are read from the empty tree, not from the candidate's .gitattributes: no filter, diff or
# text-conversion driver is ever selected, whatever configuration names one (git 2.40 or later; an older
# git refuses the option, so nothing runs).
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
KEEP_ENV = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "TMPDIR")


class Refused(Exception):
    pass


def workspace(cwd: str) -> str:
    p = os.path.realpath(cwd)
    while p != "/":
        git_dir = os.path.join(p, ".git")
        if WORKSPACE.fullmatch(p) and os.path.isdir(git_dir) and not os.path.islink(git_dir):
            return p
        p = os.path.dirname(p)
    raise Refused("run inside the review workspace (<tmp>/review-run-*/workspace)")


def check(argv: list) -> list:
    if not argv or argv[0] not in ALLOWED:
        raise Refused("allowed subcommands: " + ", ".join(ALLOWED))
    sub, (flags, valued) = argv[0], ALLOWED[argv[0]]
    args, i, paths = argv[1:], 0, False
    while i < len(args):
        a = args[i]
        if paths or not a.startswith("-"):
            pass  # a revision or a path: git reads it, runs nothing
        elif a == "--":
            paths = True
        elif a in SEPARATE.get(sub, ()):
            if i + 1 >= len(args) or not (NUMBER if a == "-n" else LINES).fullmatch(args[i + 1]):
                raise Refused(f"{a} needs a value")
            i += 1
        elif a not in flags and not (valued and valued.fullmatch(a)):
            raise Refused(f"git {sub} {a} is not in the reviewer's git subset")
        i += 1
    return [sub, *NO_HELPERS.get(sub, ()), *args]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        ws = workspace(os.getcwd())
        args = check(argv)
        path = ":".join(p for p in os.environ.get("PATH", os.defpath).split(":") if os.path.isabs(p))
        exe = shutil.which("git", path=path)  # absolute PATH entries only: never a git from the candidate
        if exe is None:
            raise Refused("git is not on an absolute PATH entry")
        real = os.path.realpath(exe)
        if real == ws or real.startswith(ws + os.sep):
            raise Refused("git resolves inside the review workspace")
    except Refused as e:
        print(f"review_git.py: refused: {e}", file=sys.stderr)
        return 2
    env = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
    env["PATH"] = path
    env.update(GIT_DIR=os.path.join(ws, ".git"), GIT_WORK_TREE=ws, GIT_CONFIG_GLOBAL="/dev/null",
               GIT_CONFIG_NOSYSTEM="1", GIT_ATTR_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_NO_REPLACE_OBJECTS="1", GIT_PAGER="cat", PAGER="cat")
    cmd = [exe, "--no-pager", "--no-optional-locks", f"--attr-source={EMPTY_TREE}",
           *(x for c in CONFIG for x in ("-c", c)), *args]
    return subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
