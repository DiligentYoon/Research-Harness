# experiments/ledger.jsonl format

One JSON object per line, append-only. Never edit or delete a line; supersede it with a newer line for the same `run_id` (the last line wins).

```json
{"run_id": "R001", "arm": "baseline", "seed": 1, "split": "train", "status": "planned", "metric": null, "selected_on": null, "manifest": "experiments/runs/R001.json"}
```

Fields:
- `status`: `planned`, `launched`, `ok`, `failed`, `crashed`, `invalid`, or `ambiguous`.
- `split`: what the run *trains or evaluates on*: `train`, `val`, or `test`.
- `selected_on`: the split used to pick this checkpoint (`val`, never `test`), or null.
- `metric`: a number, or null for failed or crashed runs. **Failed and crashed runs still count in denominators.**
