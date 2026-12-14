```json
{
  "schema": "result/1",
  "id": "T101",
  "task_sha256": "1111111111111111111111111111111111111111111111111111111111111111",
  "submitted_commit": null,
  "submitted_tree": "4444444444444444444444444444444444444444",
  "changed_paths": ["policy/clip.py", "tests/test_clip.py"],
  "checks": [{"id": "unit", "exit_code": 0, "skipped_reason": null}],
  "evidence": [{"path": "tests/out.txt", "sha256": "5555555555555555555555555555555555555555555555555555555555555555"}],
  "runs": [],
  "blockers": []
}
```

Implemented `clip()` with tests for bounds and NaN input.
STATUS: DONE
