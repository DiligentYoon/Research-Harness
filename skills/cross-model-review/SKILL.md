---
name: cross-model-review
description: Use when an accepted change, a derivation, an experiment result, or a research claim needs independent review by an agent of a different model family before it is relied upon.
---

# Cross-model review (W4)

The author never reviews their own work. Prefer a reviewer from a **different model family**. Record the relation either way.

## Request (author or lead)
Fill `templates/review-request.md`, binding exact digests:
- task, result, and acceptance digests;
- target commit and tree;
- contract and approval digests (research);
- evidence paths with sha256.

Send it as a file-channel task. The reviewer's `allowed_writes` covers only the review file.

## Review order
1. **Spec and science first:**
   - Does the change or claim match the contract?
   - Are the frozen evaluator, baseline, splits, and seeds untouched?
   - Are failures counted in the denominators?
   - Is there selection on test data?
2. **Reproduce one number:** recompute one reported value from raw logs or the sealed snapshot. A mismatch is BLOCKING.
3. **Math:** every step a claim depends on is VERIFIED in the derivation ledger.
4. **Code:** correctness, edge cases, tests that would fail without the change, and silent changes to objectives.

## Result
Fill `templates/review-result.md`. Findings are BLOCKING, MAJOR, or MINOR, each with file:line and a concrete failing scenario. The verdict is `approve` or `reject`.

The result records:
- the reviewer's model as **reported by its session**, and its family;
- the author family;
- the relation: `different-family`, `same-family`, or `unknown`.

Any change to a bound digest invalidates the review. Re-request it.
