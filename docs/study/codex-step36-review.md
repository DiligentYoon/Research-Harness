# T019 — Independent step 3.6 review

Reviewer gpt-6.2-sol (Codex, GPT family), author Claude family. Reviewed `2b8fb68..aa8b96260519adb995abd497512051d8485a3cf3` at merge `b094a55` against T011 §B, ARCHITECTURE §§6–10 and D-022. The scoped source at the merge matches the target. The path-scoped diff against `f6176f0` is empty for the checker, launcher, checker tests and protected operations instructions.

## T011 dispositions

| ID | Disposition | Evidence |
|---|---|---|
| B1 | PARTIAL | `scripts/exp_audit.py:196–231` rejects omitted required arms, altered values and scored crashes, and checks seed coverage. It does not restrict which kinds or splits can fill that coverage. |
| B2 | PARTIAL | `scripts/exp_audit.py:122–156` reconciles unclassified reserves, releases and missing receipts without mutations. The CLI uses a generic reader for the protected ledger and omits its interrupted-tail check. |
| B3 | RESOLVED | `scripts/exp_audit.py:84–90,189–193` separates declared split from checkpoint selection. Held-out eval selected on val passes, while train/test and selection on test fail. |
| B4 | PARTIAL | `scripts/redact.py:26–35,60–69` handles the previous text cases and masks structured field values. `scripts/draft_approval.py:29–36` screens drafts but echoes the refused value. The saved-record test uses a constructed receipt, not actual launcher output (`tests/test_experiment_tools.py:224–235`). |
| B5 | PARTIAL | `skills/experiment-loop/SKILL.md:15–23,44` keeps the packet immutable, separates outcomes and decisions, and calls for human job-state reconciliation. `scripts/exp_audit.py:145–174` still accepts an invalid failure marker and does not enforce physical artifact containment. |
| B6 | PARTIAL | `skills/research-contract/SKILL.md:14` and `skills/experiment-loop/SKILL.md:26–28` show the required flags and no obsolete option. `tests/test_experiment_tools.py:289–310` checks option sets without running the documented commands on fixtures. |
| B7 | RESOLVED | `scripts/draft_approval.py:39–55` resolves once and uses verified Git objects. The checker refuses unsigned and accepts signed-off fixture drafts (`tests/test_experiment_tools.py:255–273`), and the contract template keeps approval status outside the hashed contract. |
| B8 | PARTIAL | `skills/file-channel/SKILL.md:33–40` routes research to manual acceptance, and `skills/experiment-loop/SKILL.md:37–44` adds paired evaluation, intervals and independent reconstruction. The manual route still lacks an explicit positive, current review gate, and W3 appears after implementation in the numbered procedure. |

## Open findings

| Severity | Location and scenario | Fix |
|---|---|---|
| BLOCKING | `scripts/exp_audit.py:189–193,202–231`. A reserved train/train run with the primary metric and expected seed can satisfy a held-out claim. The same filter admits validation-only eval rows into held-out counts. Split validation alone cannot enforce the evaluation denominator. | For the documented held-out audit, count only contract-eligible eval runs on the required split. Keep preparation, smoke and training runs accounted for separately and reject their inclusion as evaluation evidence. |
| BLOCKING | `scripts/exp_audit.py:97–104,182–188,244–251`. The CLI accepts any readable file as the protected ledger. It also accepts a syntactically complete final ledger row missing its newline. An editable ledger can omit a reservation, and a ledger the checker holds for reconciliation can produce an admissible claim. | Apply the checker’s canonical protected-path, basename, owner and mode checks at the CLI boundary, and require a newline on a nonempty ledger before replay. Keep the in-memory audit entry point for fixtures. |
| MAJOR | `scripts/draft_approval.py:34–36,95–98`. The rejection puts the first 40 characters of a detected value into stderr. A synthetic recognizable token was emitted in full by the error message, creating a new disclosure path through captured logs. | Identify the field or argument index without printing its value. Assert the CLI’s failure output omits the synthetic value. |
| MAJOR | `scripts/exp_audit.py:145–152`. Any readable bytes at `launch_failed.json` count as a failure. A malformed sidecar beside a valid outcome can override it and produce an admissible null score. | Parse the launch and failure receipt shapes that the existing launcher emits and hold malformed or contradictory records for the human. |
| MAJOR | `scripts/exp_audit.py:97–100,164–174`, `schemas/README.md:131–133`. Lexically relative artifact paths may resolve outside the run directory through a symbolic link, so a digest match does not establish the documented evidence location. | Use directory-relative, no-follow reads of regular files through validated components under the run directory. |
| MAJOR | `skills/file-channel/SKILL.md:35–40`, `skills/experiment-loop/SKILL.md:11–15`, `docs/ARCHITECTURE.md:141–149,260–264`. The manual route can be read as allowing closure after any review because it never requires a positive current verdict tied to the same snapshot and evidence. W3 is placed after implementation and offline checks. | Require the positive review and exact acceptance bindings from §6 and put applicable W3 before implementation. |
| MINOR | `scripts/exp_audit.py:84–90,198–214`. An array used as the split, or mixed types in claim arms, can raise a traceback instead of a structured input error. Boolean or decimal denominators can compare equal to integers. | Validate types before membership, sorting and equality. Require integer denominators and exactly the expected keys in the arm maps. |
| MINOR | `tests/test_experiment_tools.py:289–310`. Option-name scanning can pass despite invalid values or shell argument structure in a documented command. | Exercise the examples with concrete fixture substitutions and assert the expected exit codes. |

## Verification

In-memory synthetic probes refused a changed score, held a reserve without a launch receipt, accepted holdout evaluation selected on val, and rejected train/test and selection on test. The text redactor removed both a JSON value and a quoted multiword password. Additional probes observed train/train admitted as evaluation, a malformed failure marker admitted as a null outcome, and the draft diagnostic including the detected synthetic value. The requested suite discovered 120 tests and passed 115. Five nested sandbox channel failures are excluded per T019.

Open BLOCKING: 2
Open MAJOR: 4
