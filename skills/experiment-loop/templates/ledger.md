# experiments/ledger.jsonl format (plan/1)

The ledger is the **plan index**: one line per RUN, written when the launch packet is prepared, append-only. A RUN's identity (arm, kind, seed, split, packet digest) never changes. A changed plan is a new RUN ID.

```json
{"schema": "plan/1", "run_id": "R001", "arm": "baseline", "kind": "train", "seed": 1, "split": "train", "selected_on": null, "run_sha256": "<sha256 of experiments/runs/R001.json>"}
```

Fields:
- `kind`: `train` or `eval`, equal to the packet's `kind`. `seed` equals the packet's single seed.
- `split`: the data the run trains or evaluates on: `train`, `val`, or `test`. A `train` run never uses `test`.
- `selected_on`: the split used to pick the evaluated checkpoint: `val` or null, never `test`. An `eval` run on `test` with `selected_on: "val"` is the authorized held-out evaluation.

**Status is not written here. It is derived from evidence** by `scripts/exp_audit.py`:
- the protected budget ledger;
- launch receipts;
- `experiments/outcomes/<RUN>.json` (`outcome/1`, `schemas/README.md`).

Failed, crashed, and launch-failed runs count in every denominator.
