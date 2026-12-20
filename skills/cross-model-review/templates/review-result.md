```json
{
  "schema": "review/1",
  "id": "<REVIEW ID>",
  "round": 1,
  "previous": null,
  "extra_round_reason": null,
  "target_commit": "<40-hex>",
  "target_tree": "<40-hex>",
  "diff_base": "<40-hex>",
  "bindings": {"task_sha256": "<hex or null>", "result_sha256": "<hex or null>", "acceptance_sha256": "<hex or null>",
               "contract_sha256": null, "approval_sha256": null, "evidence": [{"path": "<relpath>", "sha256": "<hex>"}]},
  "author_family": "<family>",
  "reviewer_family": "<family>",
  "reviewer_model": "<as reported by the reviewer's session>",
  "dimensions": ["implementation"],
  "scope": {"files_inspected": ["<path>"], "commands_run": ["<command>"], "not_inspected": ["<what and why>"]},
  "intent": {"intended_change": "<...>", "must_preserve": ["<...>"]},
  "project_rules": {"path": null, "sha256": null, "considered": []},
  "risk_surfaces": ["<interface|state|concurrency|timing|resource-lifetime|persistence|security|safety|hardware-command-path|research-integrity>"],
  "findings": [{"id": "F1", "severity": "BLOCKING|MAJOR|MINOR", "location": "<file:line>", "rule": null,
                "invariant": "<what must hold>", "scenario": "<input or state → wrong result>",
                "evidence": "<source lines read, or how to reproduce>"}],
  "coverage": [{"criterion": "AC-1", "verifier": "<check id>"}, {"criterion": "AC-2", "verifier": null}],
  "prior_findings": [],
  "reproduction": null,
  "verdict": "approve|reject"
}
```

Notes for the lead (free text). `project_rules` binds REVIEW.md as `{"path": "REVIEW.md", "sha256": "<hex>", "considered": ["R-01", ...]}` when the target has one. Round ≥ 2: `previous` = `{"review_sha256", "disposition_sha256"}`, `diff_base` = the previous target, `prior_findings` = every BLOCKING/MAJOR finding still open from any earlier round as `{"round", "id", "status": "resolved|unresolved|withdrawn"}`. `reproduction` = `{"quantity", "reported", "reproduced", "match"}`, the first three as strings.
