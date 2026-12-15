# T021 — Final step 3.6 review

Reviewer gpt-6.2-sol (Codex, GPT family). Reviewed `a085ada..f6812e3ca3dee2f2a4e37f89f3eb9d64066f2354` against the T020 findings within D-022.

| T020 item | Disposition | Evidence |
|---|---|---|
| BLOCKING — evaluation split | RESOLVED | `scripts/exp_audit.py:275–277,340–344` holds same-split selection and rejects `--eval-split train` at the CLI boundary. In-memory controls rejected both cases and accepted an independently held-out val result. |
| MAJOR — null failure receipt error | RESOLVED | `scripts/exp_audit.py:205–214` requires nonblank string error text. In memory, a null error held the claim. |
| B4 — real launcher record | RESOLVED | `tests/test_experiment_tools.py:395–411` invokes the actual launcher on a CPU fixture, then checks its saved receipt with `redact --check` and asserts the digest and receipt fields used by the audit. |
| B6 — documented draft on a fixture | RESOLVED | `tests/test_experiment_tools.py:413–437` fills the documented arguments, calls the draft CLI handler on a fixture and checks the resulting base tree. |

No new BLOCKING or MAJOR findings. Both Gate 1 tools, the Gate 1 test file and PROTECTED_OPS are unchanged versus `f6176f0`. The requested suite ran 132 tests. 127 passed and the five expected nested sandbox channel failures were excluded.

Open BLOCKING: 0
Open MAJOR: 0
