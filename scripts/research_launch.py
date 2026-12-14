#!/usr/bin/python3 -ISB
"""research-launch: re-check a reserved run packet, then exec its verified argv as the user.

Run ONLY by the human, as the ordinary user (D-012, D-016):
  /usr/bin/python3 -I -S -B research_launch.py --approval A.json --run RUN.json \\
      --budget budget.jsonl --snapshot /var/lib/research-runs/<RUN>/src --repo GITREPO --run-dir DIR

1. contract_check phase=launch (the RUN must already be reserved exactly once).
2. Create --run-dir (must not exist; user-owned output location; becomes the cwd).
3. Write <run-dir>/launch.json (create-only): run id, pid, host, start time, digests,
   resolved argv, and the NAMES (not values) of environment variables (D-013).
4. exec the argv. Placeholders `{snapshot}` and `{run_dir}` are substituted only as the
   leading part of an argv element. The process keeps this pid, so launch.json identifies it.

Environment: the human's environment minus loader/interpreter injection variables, plus the
packet's `env`, plus RESEARCH_RUN_ID / RESEARCH_RUN_DIR / RESEARCH_SNAPSHOT.
Limitation (documented in ARCHITECTURE §7): code imported from outside the sealed snapshot,
e.g. packages installed in editable mode that point at a live checkout, is NOT sealed.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contract_check as cc  # noqa: E402

STRIP_ENV = ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONUSERBASE",
             "LD_PRELOAD", "LD_AUDIT", "BASH_ENV", "ENV")


def resolve(argv: list[str], snapshot: str, run_dir: str) -> list[str]:
    out = []
    for a in argv:
        if a.startswith("{snapshot}"):
            a = snapshot + a[len("{snapshot}"):]
        elif a.startswith("{run_dir}"):
            a = run_dir + a[len("{run_dir}"):]
        out.append(a)
    return out


def prepare(ns, trusted_uid: int) -> tuple[list[str], dict, Path]:
    result = cc.check("launch", Path(ns.approval), Path(ns.run), Path(ns.budget), Path(ns.snapshot),
                      Path(ns.repo), trusted_uid=trusted_uid)
    run = cc.loads(cc.read_plain(Path(ns.run), "run packet").decode("utf-8"))
    snapshot = os.path.abspath(ns.snapshot)
    run_dir = Path(os.path.abspath(ns.run_dir))
    if run_dir == Path(snapshot) or Path(snapshot) in run_dir.parents:
        raise cc.Reject("run dir must be outside the sealed snapshot")
    parent = run_dir.parent
    if not parent.is_dir() or parent.is_symlink():
        raise cc.Reject("run dir parent must be an existing real directory")
    os.mkdir(run_dir, 0o755)  # fails if it exists: one run, one directory
    argv = resolve(run["argv"], snapshot, str(run_dir))
    env = {k: v for k, v in os.environ.items() if k not in STRIP_ENV}
    env.update(run["env"])
    env.update({"RESEARCH_RUN_ID": run["run_id"], "RESEARCH_RUN_DIR": str(run_dir),
                "RESEARCH_SNAPSHOT": snapshot})
    record = {"schema": "launch/1", "run_id": run["run_id"], "pid": os.getpid(), "host": socket.gethostname(),
              "started_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
              "approval_sha256": result["approval_sha256"], "snapshot_tree": result["snapshot_tree"],
              "argv": argv, "env_names": sorted(env)}
    fd = os.open(run_dir / "launch.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(record, indent=2) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return argv, env, run_dir


def main(argv=None, trusted_uid: int = 0) -> int:
    if os.geteuid() == 0:
        print("refusing to run as root (D-016)", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--approval", "--run", "--budget", "--snapshot", "--repo", "--run-dir"):
        ap.add_argument(k, required=True)
    ns = ap.parse_args(argv)
    try:
        cmd, env, run_dir = prepare(ns, trusted_uid)
    except (cc.Reject, OSError, UnicodeDecodeError) as e:
        print(f"research-launch: REFUSED: {e}", file=sys.stderr)
        return 1
    print(f"research-launch: {json.loads((run_dir / 'launch.json').read_text())['run_id']} pid {os.getpid()}",
          file=sys.stderr)
    sys.stderr.flush()
    os.chdir(run_dir)
    os.execve(cmd[0], cmd, env)
    return 127  # not reached


if __name__ == "__main__":
    sys.exit(main())
