# T017 — Final independent review of the post-T016 fixes

Reviewer gpt-6.2-sol (Codex, GPT family). Author Claude family. Different-family review. The test delta is `5179585bd1128ee977b97fda332add6ac088dbd8..2bc132b8d5a2c6ee79424b55742984504acd249b`. The package delta is `156c45b64c81c1f818ed03f82fe452873b0d0808..5df86a013d3f1ecc999487d7117f81a1765e043c`. The target package SHA-256 is `dbe6df75e4109d4a010314ff7039072899fb43182a8df15bebc2ba993e3d4bed`.

## A. Final-gate test — resolved

`tests/test_contract_check.py:639–647` now explicitly sets `a.py` to 0666 before running the seal. The final assertions require 0644 on that file and 0700 on the RUN directory when the simulated final inspection reports an entry. On umask 022 the real fixture passed, and an in-memory negative control that omitted the non-executable-file chmod failed the 0644 assertion. The result depends on normalization even when the host would normally create that file at 0644.

The one-line change leaves the documented-text extraction at `tests/test_contract_check.py:565–576` intact. The fixture still uses the type gate through publication from `docs/PROTECTED_OPS.md:99–109`. It strips the privilege prefix, maps the owner test to the local user, omits chown, and substitutes a reporting command at the final find. Earlier checks and chmod passes still execute the extracted commands.

## B. Package diagram and anchors — resolved

`docs/review/GATE1_REVIEW.md:59–61` identifies the shared `ARGS` for reservation and launch. `docs/PROTECTED_OPS.md:112–113,125,128` defines the array with the digest, task and commit flags and passes it to both commands. The revised anchors at package lines 110 and 113, repeated in the history at line 244, match the exclusive mkdir at `scripts/research_launch.py:69` and the base environment plus overlays at `scripts/research_launch.py:86–88`. The reservation and environment descriptions remain within the controls shown at those locations.

The target test inventory row at package line 13 matches the Git blob at both target commits. It has 801 lines, SHA-256 `3f6addf68c5b1cd3ed794fcfcad1bca90799aec50a19c16ed2600b926f19159c`, and blob `48900bf709c5c2109f840a6207dbe861cfbd322f`. The source pin and history identify the one-line test follow-up and the separate package edit. T016's three resolved T015 findings, two MINOR items and human source review verdict agree with its report. The review-status entry records the state when the package was written. This report supplies the independent follow-up.

The requested path-scoped `git diff --stat` from `5179585` to `5df86a0` was empty. Direct byte comparisons also matched for `scripts/contract_check.py`, `scripts/research_launch.py` and `docs/PROTECTED_OPS.md`. Among the four files listed in the package inventory, only the test file changed. All five reviewed paths, including the package, at the test checkout match `5df86a0`.

## C. New findings

**MINOR — Ambiguous option shorthand in the diagram.** `docs/review/GATE1_REVIEW.md:60` abbreviates two flags as `-task` and `-commit` in the slash-separated label. Readers treating those as literal arguments would receive an argument error. Expand the label to `--expect-run-sha256`, `--expect-task` and `--expect-commit`, or keep only the unambiguous `ARGS` reference. The diagram now refers to the complete shared array and the runbook uses the correct spellings, so this does not reopen T016 or block source review.

No new code or fixture error was found in the scoped delta.

## Tests

The requested discovery run found 108 tests. All 65 checker and launcher cases passed, and 103 cases passed overall. The five failures were nested-sandbox channel cases with the nested launcher unavailable, excluded per T017. The final-gate negative control was run in memory against an unprivileged fixture.

Post-T016 fixes resolved: YES
Ready for human source review: YES
