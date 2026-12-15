# T020 — Step 3.6 re-review

Reviewer gpt-6.2-sol (Codex, GPT family), author Claude family. Reviewed `aa8b962..a085adae2b1b0faa00e0b14e020b70378a0e2bfa` within D-022. The path-scoped diff against `f6176f0` is empty for both Gate 1 tools, their test file and PROTECTED_OPS.

## T019 findings

| Finding | Disposition | Evidence |
|---|---|---|
| BLOCKING — ineligible evaluation rows fill the denominator | PARTIAL | `scripts/exp_audit.py:273–283` excludes all training-kind rows and off-split eval rows. Lines 255–260 and 335–337 still permit a claim on the training split or on the same validation split used for selection. In-memory CLI calls accepted both. Require a held-out split and refuse an eligible row whose selection split equals its evaluation split. |
| BLOCKING — unprotected or interrupted ledger inputs | RESOLVED | `scripts/exp_audit.py:317–330,342–344` checks production location, name and trusted ownership/mode. Lines 247–252 reject a nonempty unterminated ledger before replay. |
| MAJOR — secret echoed in refusal diagnostic | RESOLVED | `scripts/draft_approval.py:29–41,101–103` reports field and position. A recognizable synthetic value triggered refusal without appearing in the diagnostic. |
| MAJOR — malformed failure receipt can replace an outcome | PARTIAL | `scripts/exp_audit.py:197–212` holds invalid JSON and simultaneous outcome and failure records. It checks the error key's presence but accepts `error: null` as a valid failed execution, admitting a synthetic null claim. Require a nonempty string, as emitted by `scripts/research_launch.py:128–130`. |
| MAJOR — artifacts can resolve outside the run dir through links | RESOLVED | `scripts/exp_audit.py:112–141,225–238` walks components with directory descriptors and no-follow flags, and checks final file type. The real symlink fixture is at `tests/test_experiment_tools.py:230–241`. |
| MAJOR — missing positive and current review gate, and late W3 | RESOLVED | `skills/file-channel/SKILL.md:35–41` requires a positive current review bound to the cited digests. `skills/experiment-loop/SKILL.md:11–14` places W3 before implementation. |
| MINOR — loose record types | RESOLVED | `scripts/exp_audit.py:88–97,264–286` validates split and arm types before set/sort operations, checks arm-map keys and requires integer counts. |
| MINOR — examples checked only as flag sets | PARTIAL | `tests/test_experiment_tools.py:394–428` fills and executes the documented audit arguments through `main`. The draft example still has only the flag-set check at 430–431. |

## T011 partial items

| ID | Disposition | Evidence |
|---|---|---|
| B1 | PARTIAL | `scripts/exp_audit.py:255–299` binds metric values and seed coverage to the selected evaluation subset. The same-split eligibility gap above remains. |
| B2 | RESOLVED | `scripts/exp_audit.py:170–196,247–252,317–330` reconciles protected reservations and holds an ambiguous launch or interrupted ledger. The quality of failure evidence is tracked under B5. |
| B4 | PARTIAL | `scripts/draft_approval.py:29–41` removes the diagnostic disclosure, and `tests/test_experiment_tools.py:356–365` exercises it via the CLI. The original persisted-record test at 299–310 still constructs a receipt and does not exercise collection of launcher output. |
| B5 | PARTIAL | `scripts/exp_audit.py:160–168,197–238` preserves packet and artifact linkage and detects contradictory receipts. The failure error type remains unchecked. |
| B6 | PARTIAL | The documented audit invocation now executes on a fixture (`tests/test_experiment_tools.py:394–428)). The draft invocation is still checked only for its flags. |
| B8 | RESOLVED | `skills/file-channel/SKILL.md:33–41` and `skills/experiment-loop/SKILL.md:11–14,37–44` cover manual routing, pre-implementation math, paired and interval-based evaluation, and independent reconstruction. |

No separate new BLOCKING or MAJOR finding beyond the residual gaps above. The open counts include those carried findings.

In-memory probes refused train/train as evidence for a test claim, refused an unterminated ledger, held malformed failure JSON, rejected an artifact after a synthetic link refusal, and confirmed the refusal diagnostic did not echo the synthetic secret. The requested suite ran 128 tests and passed 123. The five expected nested-sandbox channel failures are excluded.

Open BLOCKING: 1
Open MAJOR: 1
