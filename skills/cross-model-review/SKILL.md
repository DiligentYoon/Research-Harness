---
name: cross-model-review
description: Use when an accepted change, a derivation, an experiment result, or a research claim needs independent review by an agent of a different model family before it is relied upon.
---

# Cross-model review (W4, D-034)

The author never reviews their own work. The reviewer is from a **different model family**; the review gate refuses any other relation. A review is a structured record bound to one immutable candidate (commit and tree). Its findings are **claims to validate**, not facts: the lead checks each one against the source before anything is fixed.

Review and deterministic verification (channel acceptance re-runs, D-035) both bind the same candidate and do not depend on each other; they can run at the same time. The final gate needs both.

## 1. Request (lead)
Fill `templates/review-request.md` and send it as a file-channel task whose `allowed_writes` covers only the review file. It names:
- the target commit and tree, and the diff base (round 1: the change's base, the same commit the gate gets as `--change-base`);
- the bound digests: task, result, acceptance, contract and approval (research), evidence paths with sha256;
- the intended change, the behavior that must not change, and the acceptance criteria;
- the dimensions: `implementation`, plus `research-integrity` and/or `math` when they apply (§4);
- the project's `REVIEW.md` if the target tree has one. The harness defines only its format (`templates/project-overlay/REVIEW.md`): rules are the `R-NN | scope | invariant | how to verify` lines between the `HARNESS-REVIEW-RULES` begin and end markers, and nothing outside that region is a rule. The rules belong to the project. No `REVIEW.md` is normal.

## 2. Five passes (reviewer)
1. **Scope and risk.** Read the diff first: changed files, changed interfaces, affected components. Name the risk surfaces that apply: `interface`, `state`, `concurrency`, `timing`, `resource-lifetime`, `persistence`, `security`, `safety`, `hardware-command-path`, `research-integrity`. Pick the applicable `REVIEW.md` rules. The tier (Routine, Standard, Critical) comes from the lead; there is no numeric risk score.
2. **Intent and architecture.** Before any line-level judgement, state what the change is meant to do, what must stay unchanged, which dataflow, interface, ownership or state transition it touches. A review that misreads the intent is not a review.
3. **Correctness and safety.** Generic dimensions; project invariants come from `REVIEW.md`, never from the harness:
   - correctness: state transitions, boundaries, invalid input, error handling, resource lifetime;
   - interfaces: compatibility, units, dimensions and shapes, serialization, ownership;
   - concurrency and timing: races, deadlocks, ordering, blocking, deadlines;
   - safety: unsafe fallback, bounds and saturation, initialization, shutdown, stale or invalid state, failure propagation;
   - architecture: dependency direction, duplicated responsibility, hidden global state, coupling.
4. **Verification adequacy.** Map each acceptance criterion to the check that covers it, or `NOT COVERED`. The question is whether that check would fail on a real defect, not whether it was run (the lead re-runs checks).
5. **Findings.** Each finding has an ID (`F1`, `F2`, ...), a severity, `file:line`, the violated invariant or rule (`[R-03]` when a `REVIEW.md` rule applies), a concrete failing scenario, and the evidence or a way to reproduce it. BLOCKING and MAJOR need a failing scenario; taste and formatting are never above MINOR. No findings is a valid result.

Write the result as `templates/review-result.md`: a `review/1` record (schemas/README.md) followed by free text. It records what the reviewer actually inspected, the commands run, and what it could not inspect.

## 3. Finding validation (lead)
For every finding, check the source or reproduce it, then write a `disposition/1` record (`templates/finding-disposition.md`) bound to the review file's sha256:
- **CONFIRMED**: seen in the source or reproduced. Action `fixed` or `open` (a MINOR may be a `limitation`).
- **FALSE**: counter-evidence shows it is wrong. Action `no-action`; the counter-evidence goes to the reviewer in the next round.
- **UNVERIFIED**: cannot be decided with the current environment or evidence. Action `open`, or `limitation` with a note saying why it cannot be verified and why the risk is acceptable.

Only CONFIRMED findings are fixed. "The reviewer said so" is never a reason to change code.

## 4. Research integrity and math
- `research-integrity`: objective or hypothesis drift, evaluator or metric changes, baseline comparability, seeds, run exclusion, train/validation/test leakage, failure denominators, claim-to-evidence traceability. Reproduce one reported number from raw logs or the sealed snapshot; a mismatch blocks.
- `math`: every step a claim depends on is VERIFIED in the derivation ledger (`math-verification`).

## 5. Rounds
- **Round 1** is comprehensive: its diff base is the change base.
- After CONFIRMED BLOCKING/MAJOR findings are fixed, **round 2** is a delta review: its diff base is round 1's target; its inputs are the previous findings, their dispositions, the fix diff, the surrounding context, and the relevant rules. It does not re-review the whole repository. It states, for every BLOCKING/MAJOR finding still open from any earlier round (`{"round", "id"}`), whether it is `resolved` (fixed, on a changed tree), `withdrawn` (the lead found it FALSE or UNVERIFIED and the reviewer accepts that) or `unresolved` (carried to the next round).
- Stop when a round has no new CONFIRMED BLOCKING/MAJOR finding. MINOR findings do not block.
- A third round is never automatic; its record must give `extra_round_reason`.

## 6. Gate
```
/usr/bin/python3 -I -S -B scripts/review_check.py check --repo <checkout> --change-base <sha> --target-commit <sha> \
  --round <review.md> <disposition.md> [--round ...] [--require research-integrity] [--require math] \
  [--acceptance <store>/acceptance/<ID>.json --mailbox <checkout>/.harness/channel] \
  [--contract <CONTRACT.md> --approval <approval.json>] [--store ~/.research-harness/<project> --subject <ID>]
```
It passes only if: the records are valid and chained by digest; round 1 starts at the change base; the reviewer is of a different family; the project's `REVIEW.md` (if any) is bound and its cited rules exist; every finding has a disposition; every BLOCKING/MAJOR finding was carried until closed; and the final round reviews the target with verdict `approve`, no CONFIRMED or open BLOCKING/MAJOR finding, no unresolved earlier BLOCKING/MAJOR finding, no failed reproduction, and bindings that still hold: evidence re-hashed from the target; task, result and acceptance digests compared with `--acceptance`, which must itself pass the channel's stale check; contract and approval compared with `--contract`/`--approval` (the manual research route) or the acceptance; a file given with `--contract`/`--approval` must be bound, and `--require research-integrity` needs both bound. The acceptance and the supplied files are checked again after evaluation; any change refuses the gate. With `--acceptance`, the acceptance must also name the same commit and tree. With `--store`, the decision is kept create-only in `reviews/`.

Any change to a bound digest invalidates the review: request a new round.
