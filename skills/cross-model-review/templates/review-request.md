# Review request — <REVIEW ID>, round <N>

- Subject: <task / claim / derivation>
- Diff base: <40-hex> (round 1: the change's base; round ≥ 2: the previous round's target). The target commit and tree are review_run.py's --commit and --tree, named in the launch prompt.
- Bound digests: task <sha256>, result <sha256>, acceptance <sha256>, contract <sha256 or none>, approval <sha256 or none>
- Evidence: <path> <sha256> (one per line)
- Author family: <family>. Reviewer family must differ.
- Dimensions: implementation [+ research-integrity] [+ math]
- Project rules: REVIEW.md at the target (sha256 <...>) | none
- Intended change: <one paragraph>
- Must not change: <behavior, interfaces, numbers>
- Acceptance criteria: AC-1 <...>; AC-2 <...>
- Number to reproduce (research-integrity): <quantity, raw log or snapshot path>
- Round ≥ 2 only: the previous review and disposition are input files (see the launch prompt); fix diff <base>..<target>; review the fix and the findings listed in review-prefill.json, not the whole repository. Optionally a line per open finding with the lead's note on the fix.

Write `review/1` per schemas/README.md as the first ```json block of the result file, then free text. Copy the fields in review-prefill.json verbatim; MINOR findings alone give verdict `approve`. Follow the five passes in skills/cross-model-review/SKILL.md §2. Do not request approval for any command.
