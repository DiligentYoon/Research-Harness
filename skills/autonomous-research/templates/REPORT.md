# Campaign <C> — report

- Contract: research/CONTRACT.md @ <commit>; approval sha256 <...>; grant sha256 <...>
- Ended: <date> — <normal end: budget | expiry | max_iterations | consecutive failures | stagnation | STOP> or <boundary stop: reason>
- Status of results: **exploratory**, selected on the validation split. No held-out test evaluation was run.

## 1. Summary
<Three to six sentences: what was learned and the state of the incumbent.>

## 2. Iterations
| Iteration | Hypothesis (short) | Runs | Primary (val) vs incumbent | Verdict | Decision | Insight |
|---|---|---|---|---|---|---|

## 3. Hypothesis ledger
- Supported: <...>
- Refuted: <...>
- Inconclusive / not tested: <...>
- Open disagreements with the discussion partner, and whether each was tested: <...>

## 4. Incumbent lineage
<Baseline commit → adopted iterations → final incumbent commit, with the primary metrics and seed spread at each step.>

## 5. Accounting
- Candidates tried: <N> (best-of-N disclosed); RUNs: <total> (ok / failed / timeout / interrupted / launch-failed)
- Budget: <runs used>/<cap>, <GPU-hours used>/<cap> (from `auto_launch.py status`)
- `exp_audit.py` output (verbatim):

## 6. Campaign-level discussion
<The campaign-level discussion, or: the iteration discussion it reuses, when the claim does not span iterations.>
<File, main points, disagreements.>

## 7. Recommended next steps
- Human-directed confirmatory evaluation: <which candidate(s), which held-out split and seeds, what the contract's decision rule would test>
- Next campaign questions: <...>

NEEDS-INPUT — campaign <C> ended (<reason>).
