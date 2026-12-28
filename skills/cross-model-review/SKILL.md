---
name: cross-model-review
description: Use when an accepted change, a derivation, an experiment result, or a research claim needs independent review by an agent of a different model family before it is relied upon.
---

# Cross-model review (W4, D-034)

The author never reviews their own work. The reviewer is from a **different model family**; the review gate refuses any other relation. A review is a structured record bound to one immutable candidate (commit and tree). Its findings are **claims to validate**, not facts: the lead checks each one against the source before anything is fixed.

Review and deterministic verification (channel acceptance re-runs, D-035) both bind the same candidate and do not depend on each other; they can run at the same time. The final gate needs both.

## 1. Request and run (lead)
Fill `templates/review-request.md`. It names:
- the diff base (round 1: the change's base, the same commit the gate gets as `--change-base`); the target commit and tree are given to the runner, not read from the request;
- the bound digests: task, result, acceptance, contract and approval (research), evidence paths with sha256;
- the intended change, the behavior that must not change, and the acceptance criteria;
- the dimensions: `implementation`, plus `research-integrity` and/or `math` when they apply (§4);
- the project's `REVIEW.md` if the target tree has one. The harness defines only its format (`templates/project-overlay/REVIEW.md`): rules are the `R-NN | scope | invariant | how to verify` lines between the `HARNESS-REVIEW-RULES` begin and end markers, and nothing outside that region is a rule. The rules belong to the project. No `REVIEW.md` is normal.

Run each round as its own reviewer process (D-037, D-038):
```
/usr/bin/python3 -I -S -B scripts/review_run.py run --repo <checkout> --commit <40-hex> --tree <40-hex> \
  --request <request.md> --out <store>/<ID>.review.md --author-family <claude|gpt> (--codex <abs path> | --claude <abs path>) \
  --review-id <ID> --round N [--diff-base <40-hex change base>  (round 1)] [--extra-round-reason "<why>"  (round 3+)] \
  [--previous-review <file> <sha256> --previous-disposition <file> <sha256>  (round 2+)] [--evidence <file> <sha256>]...
```
- **Before a round:**
  - Give every commit and tree as the full 40-hex object id and every digest as the full 64-hex sha256. A short id (`git rev-parse --short`) is never passed.
  - Round 1 always takes `--diff-base`, and every round takes `--review-id`.
  - From round 2 the runner itself validates the previous review and disposition with the gate's record rules, and refuses to start on a record error.
- **Right after a round:**
  - Read `record_check` in the runner's summary. A record error means that round is rerun before anything is built on it.
  - Write the disposition at once, with every finding of that review, only that review's ids, and `decided_at`.
  - A formatting error is kept apart from code findings. Published records are never edited.
- **Backend:** the reviewer's family is the backend's: Claude-authored work goes to `--codex <path>` (family `gpt`; the native codex binary), Codex-authored work to `--claude <path>` (family `claude`). The executable is named by absolute path, never found on `PATH`; its realpath runs and is recorded. A backend of the author's family refuses the run.
- **Identity** comes from `--commit` and `--tree` only (full object ids, checked against the repository); the request is content and is never parsed.
- **Workspace:** a new temporary directory per run with a clean clone of exactly that commit, checked out detached. Local edits, untracked or ignored files, other refs, hooks and config of the checkout do not reach the reviewer; submodules are not initialized. Tracked symlinks that are absolute or lead outside the workspace refuse the run. The workspace contents and the repository instructions loaded from it come from the candidate; the read-only sandbox is not a jail, and the reviewer can still read other files on the host.
- **Session:** a new process, never a resumed one: `codex exec` with a read-only sandbox, or `claude -p` with a session id the runner generates, `--restricted`, Read, Grep and Glob, and git only through `scripts/review_git.py` (an allowlist of read-only subcommands and options on the workspace repository that starts no process but git; raw git is denied; no OS sandbox). Every reviewer starts without global or system git config and without optional git locks. Earlier rounds reach it only as read-only copies of the files given with a sha256; the runner checks the digests, and `review_check.py` decides whether they form a valid chain.
- **Result:** published at `--out` (create-only) only if the reviewer exits 0 within `--timeout`, a session id was observed (for claude, the one the runner chose), and the invocation's own output artifact (codex `-o`, claude's JSON result) is a `review/1` record; that artifact is the authoritative review (D-039). The session log the CLI keeps, and the models and provider it reports, are recorded as observational metadata only. One run publishes to an `--out` at a time (kernel `flock`, released when the process ends); a second is refused. A manifest left without its review by a stopped run is moved aside by the next run. The `review-run/1` manifest goes to `<--out>.run.json` first; it binds the target, backend, provider, session, the request, format, procedure, previous review, disposition and evidence digests, and the review's digest. Any other ending, including an interrupt before publication, publishes nothing; a stopped run can be rerun with the same `--out`. A reviewer still running at `--timeout` is killed (processes it started are not tracked); one whose exit is seen only after `--timeout` also publishes nothing. The runner's summary gives the session, its rollout and the usage the rollout reports; record it with `usage_record.py` (D-036).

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
   Before raising a finding, place it against the project's stated trust model (its decision records or `REVIEW.md`):
   - a stated guarantee or invariant the code fails to keep: a finding, BLOCKING or MAJOR when the scenario warrants it;
   - the absence of a stronger guarantee that the project states it intentionally does not give (a design choice, a trust-model boundary): not a defect; do not raise it;
   - a stated design choice you judge dangerous or contradictory: raise it as a design finding against the decision record (location: that record; invariant: what the design must guarantee and why), not as a code escape.
   "The code does not prevent X" is a finding only when X is promised to be prevented, or when X breaks a stated invariant.
   BLOCKING/MAJOR is for a real defect: the code does not do what it states, a research result or conclusion is distorted, reproducibility is broken, an approved resource bound or a hardware or safety boundary is breached, or a stated invariant is violated. Personal style, unimportant wording, extreme scenarios with no realistic basis, guarantees the threat model deliberately does not give, design choices the project adopted, and improvements unrelated to this change are never above MINOR.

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
- After CONFIRMED BLOCKING/MAJOR findings are fixed, **round 2** is a delta review in a fresh reviewer session: its diff base is round 1's target; its inputs are the previous review and disposition as files (`--previous-review`, `--previous-disposition`), the open findings named in the request, the fix diff, the surrounding context, and the relevant rules. Resolved findings and earlier conversations are not repeated. It does not re-review the whole repository. It states, for every BLOCKING/MAJOR finding still open from any earlier round (`{"round", "id"}`), whether it is `resolved` (fixed, on a changed tree), `withdrawn` (the lead found it FALSE or UNVERIFIED and the reviewer accepts that) or `unresolved` (carried to the next round).
- Stop when a round has no new CONFIRMED BLOCKING/MAJOR finding. MINOR findings do not block.
- A third round is never automatic; its record must give `extra_round_reason`. Run one only while a real BLOCKING/MAJOR defect is still unresolved and another round can settle it. When the same design point comes back, stop, record why, and decide it in the decision record (or ask the human). Round count alone is never a reason to approve, and never a reason to keep going.
- **Prefill and record check.** `review_run.py` gives the reviewer `review-prefill.json`: the fields it determines itself (round, target, families, `previous` digests, `diff_base`, `project_rules` path and digest, and `id`, `extra_round_reason` when given with `--review-id`, `--extra-round-reason`; round 1 takes `--diff-base`) to copy verbatim, and `prior_findings_to_assess`: exactly the BLOCKING/MAJOR findings still open after the previous round, computed from the previous review as the gate does. MINOR findings are never listed. The request therefore does not restate these fields or the open findings. Right after publication the runner checks the record against the review/1 rules and the prefill and prints `record_check` (`ok`, `record_errors`) in its summary: a record error is a formatting problem of the review, reported apart from code findings, and never stops publication; the lead fixes it by rerunning that round before the next one is built on it. `review_check.py` stays the gate.

## 6. Gate
```
/usr/bin/python3 -I -S -B scripts/review_check.py check --repo <checkout> --change-base <sha> --target-commit <sha> \
  --round <review.md> <disposition.md> <review.md.run.json> [--round ...] [--require research-integrity] [--require math] \
  [--acceptance <store>/acceptance/<ID>.json --mailbox <checkout>/.harness/channel] \
  [--contract <CONTRACT.md> --approval <approval.json>] [--store ~/.research-harness/<project> --subject <ID>]
```
It passes only if: the records are valid and chained by digest; every round's `review-run/1` manifest binds its review, target and previous records, and records a fresh session (a new one each round) of a backend whose family the review states; each later round's target descends from the previous round's target; round 1 starts at the change base; the reviewer is of a different family; the project's `REVIEW.md` (if any) is bound and its cited rules exist; every finding has a disposition; every BLOCKING/MAJOR finding was carried until closed; and the final round reviews the target with verdict `approve`, no CONFIRMED or open BLOCKING/MAJOR finding, no unresolved earlier BLOCKING/MAJOR finding, no failed reproduction, and bindings that still hold: evidence re-hashed from the target; task, result and acceptance digests compared with `--acceptance`, which must itself pass the channel's stale check; contract and approval compared with `--contract`/`--approval` (the manual research route) or the acceptance; a file given with `--contract`/`--approval` must be bound, and `--require research-integrity` needs both bound. The acceptance and the supplied files are checked again after evaluation; any change refuses the gate. With `--acceptance`, the acceptance must also name the same commit and tree. With `--store`, the decision is kept create-only in `reviews/`. For a Critical task (`required_gates` in its acceptance), give `--store` its own lead store, `--subject` its task and `--change-base` its issued `base_commit`, and bind the task and result digests in the final round: a pass then writes `completion/<task>.json`, the only record that makes it final.

Any change to a bound digest invalidates the review: request a new round.
