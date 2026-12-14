---
name: research-contract
description: Use before any research experiment, when a research question, hypothesis, metric, evaluator, seed list, budget, or safety limit is being defined or changed. Produces CONTRACT.md and a draft approval payload for the human.
---

# Research contract (W2 step 0; D-006, D-012)

The contract fixes **what counts as evidence before any result exists**. Agents draft it; only the human approves it.

## Procedure
1. Copy `templates/CONTRACT.md` to the project's `research/CONTRACT.md`. Fill **every** field. Write "N/A — <reason>" instead of deleting a field.
2. List the frozen surface **as files**: evaluator, reward, termination, reset, safety limits and filters, configs, **and every helper module they import**. Trace imports; don't guess. List the editable surface as path prefixes.
3. Commit the contract and the base code. Draft the approval:
   `/usr/bin/python3 -I -S -B scripts/draft_approval.py --repo <repo> --commit <full 40-hex base commit> --project <project> --contract research/CONTRACT.md --frozen <files...> --editable <prefixes...> --argv-template '<json list>' --slots '<json obj>' --environment '<json obj>' --env '<json obj of exact run env vars>' --seeds-train ... --seeds-eval ... --runs N --gpu-hours H --expires <ISO time> > approval.draft.json`
4. Stop with `NEEDS-INPUT — contract and approval draft ready for human review`. The human edits and approves it, then stores it with `sudo install` (docs/PROTECTED_OPS.md §2). **Agents never write the protected store.**

## Rules
- Any change to the question, hypothesis, primary metric, estimator, thresholds, checkpoint selection, split, exclusions, CI method, seeds, budget, stop rules, or safety limits needs a **new approval**. Stop with `NEEDS-INPUT`; never edit silently (S6).
- Checkpoint selection and model choice use the validation split only. The test split is touched once, by the frozen evaluator.
- Failed, crashed, and excluded runs stay in every denominator. Exclusion rules are fixed in advance.
- No hardware. Sim-to-real is described as an offline comparison plus a human-only handoff.
