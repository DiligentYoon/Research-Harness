#!/usr/bin/python3 -ISB
"""research-launch: re-check a reserved run packet, then exec exactly the verified argv as the user.

Run ONLY by the human, as the ordinary user (D-012, D-016):
  /usr/bin/python3 -I -S -B research_launch.py --approval A.json --run RUN.json \\
      --budget budget.jsonl --snapshot /var/lib/research-runs/<P>/<RUN>/src --repo GITREPO \\
      --expect-run-sha256 HEX --expect-task T### --expect-commit SHA [--runs-root ~/research-runs]

1. contract_check phase=launch. The packet is read ONCE; the validated spec is what runs.
2. Create <runs-root>/<project>/<RUN> exclusively (the user-level launch claim; becomes the cwd).
3. Write launch.json (create-only): run id, packet and approval digests, snapshot commit/tree,
   user-managed dependencies checked at their gitlinks (D-027), resolved argv, env NAMES, pid, host, time, state "exec". If exec fails, write
   launch_failed.json and exit 127.
4. exec. `{snapshot}` / `{run_dir}` are expanded only in argv positions where the approved
   template declares them (as one leading builtin); slot values are never expanded.

Environment is minimal and deterministic: PATH=/usr/bin:/bin, HOME, USER, LANG=C.UTF-8, the
approved command env, and RESEARCH_RUN_ID / RESEARCH_RUN_DIR / RESEARCH_SNAPSHOT / RESEARCH_DEPENDENCIES
(the dependency checkouts the checker verified; sealed_entry binds --dep roots to them). Nothing else
is inherited. Limitations (ARCHITECTURE §7, PROTECTED_OPS §4): code imported from outside the
sealed snapshot is not sealed; the claim directory is user-writable (it prevents accidental
relaunch, not a determined operator); budgets cap declared, not actual, GPU time.
"""
import os
import sys

if os.geteuid() == 0:  # before importing anything from this directory
    print("refusing to run as root (D-016)", file=sys.stderr)
    sys.exit(2)

import argparse  # noqa: E402
import datetime as _dt  # noqa: E402
import json  # noqa: E402
import pwd  # noqa: E402
import socket  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract_check as cc  # noqa: E402


def resolve(argv: list[str], template: list[str], snapshot: str, run_dir: str) -> list[str]:
    """Expand builtins ONLY where the approved template element declares them; slot values
    (user-chosen) are never expanded."""
    out = []
    for a, t in zip(argv, template):
        if t.startswith("{snapshot}") and a == t:
            a = snapshot + a[len("{snapshot}"):]
        elif t.startswith("{run_dir}") and a == t:
            a = run_dir + a[len("{run_dir}"):]
        out.append(a)
    return out


def prepare(ns, trusted_uid: int):
    spec = cc.check("launch", Path(ns.approval), Path(ns.run), Path(ns.budget), Path(ns.snapshot),
                    Path(ns.repo), trusted_uid=trusted_uid, expect_run_sha256=ns.expect_run_sha256,
                    expect_task=ns.expect_task, expect_commit=ns.expect_commit)
    run = spec["run"]  # validated values only; the packet file is never re-read
    snapshot = spec["snapshot"]
    root = Path(os.path.abspath(os.path.expanduser(ns.runs_root)))
    proj = root / run["project"]
    for d in (root, proj):
        if not d.exists():
            os.mkdir(d, 0o755)
    cc.trusted_chain(proj, os.getuid(), root, "runs root")
    run_dir = proj / run["run_id"]
    if Path(snapshot) in run_dir.parents or run_dir == Path(snapshot):
        raise cc.Reject("run dir must be outside the sealed snapshot")
    os.mkdir(run_dir, 0o755)  # exclusive within this runs root: one RUN, one directory
    # Hold the directory by descriptor: the receipt and the working directory are the directory
    # opened here even if its path is renamed afterwards. (Between mkdir and this open, a
    # same-user process could swap the directory; that interval is a documented assumption.)
    dfd = os.open(run_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        return _finish(run, spec, snapshot, run_dir, dfd)
    except BaseException:
        os.close(dfd)
        raise


def _finish(run, spec, snapshot, run_dir, dfd):
    argv = resolve(run["argv"], spec["argv_template"], snapshot, str(run_dir))
    if not argv[0].startswith("/"):
        raise cc.Reject("resolved argv[0] must be absolute")
    user = pwd.getpwuid(os.getuid())
    env = {"PATH": "/usr/bin:/bin", "HOME": user.pw_dir, "USER": user.pw_name, "LANG": "C.UTF-8"}
    env.update(run["env"])
    env.update({"RESEARCH_RUN_ID": run["run_id"], "RESEARCH_RUN_DIR": str(run_dir), "RESEARCH_SNAPSHOT": snapshot,
                "RESEARCH_DEPENDENCIES": json.dumps(spec["dependencies"], separators=(",", ":"))})
    record = {"schema": "launch/1", "state": "exec", "run_id": run["run_id"], "task_id": run["task_id"],
              "run_sha256": spec["run_sha256"], "approval_sha256": spec["approval_sha256"],
              "snapshot_commit": run["snapshot_commit"], "snapshot_tree": run["snapshot_tree"],
              "dependencies": spec["dependencies"], "argv": argv, "env_names": sorted(env), "pid": os.getpid(), "host": socket.gethostname(),
              "started_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    write_new(dfd, "launch.json", record)
    return argv, env, run_dir, dfd


def write_new(dfd: int, name: str, obj: dict) -> None:
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(obj, indent=2) + "\n")
        f.flush()
        os.fsync(f.fileno())


def main(argv=None, trusted_uid: int = 0) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--approval", "--run", "--budget", "--snapshot", "--repo"):
        ap.add_argument(k, required=True)
    ap.add_argument("--expect-run-sha256", required=True, type=cc.sha_arg)
    ap.add_argument("--expect-task", required=True, type=cc.task_arg)
    ap.add_argument("--expect-commit", required=True, type=cc.commit_arg)
    ap.add_argument("--runs-root", default="~/research-runs")
    ns = ap.parse_args(argv)
    try:
        cmd, env, run_dir, dfd = prepare(ns, trusted_uid)
    except (cc.Reject, OSError, UnicodeDecodeError, ArithmeticError, ValueError) as e:
        print(f"research-launch: REFUSED: {e}", file=sys.stderr)
        return 1
    try:  # the fd is owned from here on; every later step is inside this cleanup scope
        try:
            print(f"research-launch: {run_dir.name} pid {os.getpid()} cwd {run_dir}", file=sys.stderr)
            sys.stderr.flush()
            os.fchdir(dfd)
            os.execve(cmd[0], cmd, env)
        except OSError as e:
            print(f"research-launch: exec failed: {e.strerror or e}", file=sys.stderr)  # reported first
            try:
                write_new(dfd, "launch_failed.json", {"schema": "launch/1", "state": "exec-failed",
                                                      "error": e.strerror or str(e)})
            except OSError as e2:
                print(f"research-launch: could not record launch_failed.json: {e2}", file=sys.stderr)
            return 127
    finally:
        os.close(dfd)  # reached only if exec did not replace the process
    return 127  # not reached


if __name__ == "__main__":
    sys.exit(main())
