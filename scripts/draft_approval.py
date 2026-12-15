#!/usr/bin/python3 -ISB
"""draft_approval: compute an approval/1 DRAFT from a committed contract for the human to review.

The output is a draft only. It has no authority until the human reviews it and stores it
root-owned (docs/PROTECTED_OPS.md §2). Hashes are taken from git blobs at --commit, not from
the working tree.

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
import channel_accept as ca  # noqa: E402  (tree_listing / read_blobs / check_relpath)
import contract_check as cc  # noqa: E402  (validate_approval)


def build(ns) -> dict:
    listing = ca.tree_listing(ns.repo, ns.commit)
    tree = ca.git(ns.repo, "rev-parse", f"{ns.commit}^{{tree}}").decode().strip()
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
    blobs = ca.read_blobs(ns.repo, [listing[p][1] for p in frozen_paths + [ns.contract]])
    h = lambda p: hashlib.sha256(blobs[listing[p][1]]).hexdigest()
    approval = {
        "schema": "approval/1", "project": ns.project, "contract_path": ns.contract, "contract_sha256": h(ns.contract),
        "base_tree": tree, "frozen": [{"path": p, "sha256": h(p)} for p in frozen_paths],
        "editable": ns.editable,
        "command": {"argv_template": cc.loads(ns.argv_template), "slots": cc.loads(ns.slots),
                    "env": cc.loads(ns.env)},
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
