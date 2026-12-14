```json
{
  "schema": "task/1",
  "id": "T101",
  "parent": null,
  "project": "toy",
  "owner": "lead",
  "worker": "codex",
  "checkout": "/home/user/work/toy",
  "base_commit": "0123456789abcdef0123456789abcdef01234567",
  "goal": "Add a unit-tested clipping helper.",
  "allowed_writes": ["policy/", "tests/"],
  "exclusions": ["eval/"],
  "mandatory_checks": [{"id": "unit", "argv": ["/usr/bin/python3", "-I", "-S", "-B", "-m", "unittest", "discover", "-s", "tests"], "runs_in": "codex-sandbox"}],
  "research": null,
  "issued_at": "2026-12-14T23:00:00+09:00"
}
```

Free-text notes for the worker may follow the JSON block.
