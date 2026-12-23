#!/usr/bin/python3 -ISB
"""draft_approval: compute an approval/1 DRAFT from a committed contract for the human to review.

The output is a draft only. It has no authority until the human reviews it and stores it
root-owned (docs/PROTECTED_OPS.md §2). --commit is resolved once to a full commit; every hash is
taken from verified git objects of that commit's tree, not from the working tree. Secret-looking
flags, values, or environment names in the command are refused (launch records persist them).

  draft_approval.py --repo R --commit C --project P --contract research/CONTRACT.md
      --frozen F [F ...] --editable E [E ...] --argv-template JSON --slots JSON
      --environment JSON --seeds-train N [N ...] --seeds-eval N [N ...]
      --runs N --gpu-hours H --expires ISO
Frozen entries may name directories; they are expanded to every file under them at --commit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import channel_accept as ca  # noqa: E402  (check_relpath)
import contract_check as cc  # noqa: E402  (verified git enumeration, validate_approval)
import redact as rd  # noqa: E402  (secret detection)
import sealed_entry as se  # noqa: E402  (its own argument rules, for the preflight below)


def check_entry(argv_template: list, listing: dict) -> None:
    """Preflight of the operational path: when the command goes through sealed_entry, render it the way
    the launchers do ({snapshot} and {run_dir} become absolute paths; slots stay placeholders) and apply
    sealed_entry's own argument rules, so a template it would refuse at the first run is refused here.
    The script and the --src / --cwd-link roots must exist in the commit."""
    at = [n for n, a in enumerate(argv_template) if os.path.basename(a) == "sealed_entry.py"]
    if not at:
        return
    def render(a: str) -> str:  # a leading builtin becomes an absolute path, as at run time
        b = next((x for x in cc.BUILTIN if a.startswith(x)), None)
        return a if b is None else "/run-time/" + b.strip("{}") + a[len(b):]
    rendered = [render(a) for a in argv_template[at[0] + 1:]]
    try:
        opts, rest = se.parse(rendered)
        roots = [se.relpath(r, k) for k in ("--src", "--cwd-link") for r in opts[k]]
        script = se.relpath(rest[0], "script")
    except se.Refuse as e:
        raise ca.Reject(f"sealed_entry would refuse this command at run time: {e}") from None
    dirs = {p.rsplit("/", 1)[0] for p in listing if "/" in p}
    dirs |= {d.rsplit("/", i)[0] for d in list(dirs) for i in range(1, d.count("/") + 1)}
    for r in roots:
        if r.rstrip("/") not in dirs and r not in listing:
            raise ca.Reject(f"sealed_entry root {r!r} is not in the commit")
    if not cc.SLOT.search(script) and script not in listing:
        raise ca.Reject(f"sealed_entry script {script!r} is not a file in the commit")


def refuse_secrets(argv_template, slots, env) -> None:
    """Launch records persist argv and env names verbatim, so secrets must never be approved inputs."""
    # Diagnostics name the field and position only, never the value (no new disclosure path).
    for i, k in enumerate(env):
        if rd.NAME_RX.match(k):
            raise ca.Reject(f"secret-looking environment variable name in --env (entry {i})")
    fields = ([("--argv-template", i, v) for i, v in enumerate(argv_template)]
              + [("--slots name", i, k) for i, k in enumerate(slots)]
              + [("--slots pattern", i, v) for i, v in enumerate(slots.values())]
              + [("--env value", i, v) for i, v in enumerate(env.values())])
    for field, i, v in fields:
        if isinstance(v, str) and (rd.redact(v, env={}, home="") != v or rd.NAME_RX.match(v.lstrip("-"))):
            raise ca.Reject(f"secret-looking flag or value in {field} (index {i}); value not shown")


def build(ns) -> dict:
    commit = cc.git(ns.repo, "rev-parse", "--verify", "--end-of-options", f"{ns.commit}^{{commit}}").decode().strip()
    tree = cc.commit_tree(ns.repo, commit)  # resolved once; every read below uses this verified tree
    files = cc.tree_files(ns.repo, tree, gitlinks=True)  # gitlinks: dependencies, never frozen files (D-027)
    listing = {p: (mode, oid.hex()) for p, (mode, oid) in files.items() if mode != cc.GITLINK}
    frozen_paths = []
    for f in ns.frozen:
        ca.check_relpath(f, "frozen")
        hits = [p for p in listing if p == f.rstrip("/") or p.startswith(f.rstrip("/") + "/")]
        if not hits:
            raise ca.Reject(f"frozen path not in commit: {f}")
        frozen_paths += hits
    frozen_paths = sorted(set(frozen_paths))
    if ns.contract not in listing:
        raise ca.Reject("contract not in commit")
    blobs = cc.read_objects(ns.repo, [listing[p][1] for p in frozen_paths + [ns.contract]], "blob")
    h = lambda p: hashlib.sha256(blobs[listing[p][1]]).hexdigest()
    argv_template, slots, env = cc.loads(ns.argv_template), cc.loads(ns.slots), cc.loads(ns.env)
    if not isinstance(argv_template, list) or not isinstance(slots, dict) or not isinstance(env, dict):
        raise ca.Reject("argv-template must be a JSON list; slots and env JSON objects")
    refuse_secrets(argv_template, slots, env)
    check_entry(argv_template, listing)
    approval = {
        "schema": "approval/1", "project": ns.project, "contract_path": ns.contract, "contract_sha256": h(ns.contract),
        "base_tree": tree, "frozen": [{"path": p, "sha256": h(p)} for p in frozen_paths],
        "editable": ns.editable,
        "command": {"argv_template": argv_template, "slots": slots, "env": env},
        "environment": cc.loads(ns.environment),
        "seeds": {"train": ns.seeds_train, "eval": ns.seeds_eval},
        "budget": {"runs": ns.runs, "gpu_hours": cc.hours_out(cc.units(ns.gpu_hours, "draft budget"))},
        "expires": ns.expires,
        "approved_by": "PENDING-HUMAN", "approved_at": "1970-01-01T00:00:00+00:00"}
    cc.validate_approval(approval)
    overlap = [p for p in frozen_paths if cc.under(p, ns.editable)]
    if overlap:
        raise ca.Reject(f"frozen files inside the editable surface: {overlap}")
    return approval


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--repo", "--commit", "--project", "--contract", "--argv-template", "--slots", "--environment",
              "--expires"):
        ap.add_argument(k, required=True)
    ap.add_argument("--env", default="{}", help="JSON object: exact environment variables for the run")
    ap.add_argument("--frozen", nargs="+", required=True)
    ap.add_argument("--editable", nargs="+", required=True)
    ap.add_argument("--seeds-train", nargs="+", type=int, required=True)
    ap.add_argument("--seeds-eval", nargs="+", type=int, required=True)
    ap.add_argument("--runs", type=int, required=True)
    ap.add_argument("--gpu-hours", type=cc.hours_arg, required=True, help="e.g. 2.5 (at most 3 decimals)")
    return ap


def main(argv=None) -> int:
    ns = parser().parse_args(argv)
    try:
        print(json.dumps(build(ns), indent=2))
    except (ca.Reject, cc.Reject) as e:
        print(f"draft_approval: {e}", file=sys.stderr)
        return 1
    print("DRAFT: set approved_by/approved_at, review every field, then store per PROTECTED_OPS §2.",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
