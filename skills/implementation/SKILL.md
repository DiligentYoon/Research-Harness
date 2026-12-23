---
name: implementation
description: Use when implementing software in a bound target repository, either as a standalone implementation project (e.g. a deployment framework) or as the implementation sub-task of a research iteration (W2 step 3). Covers the 7-step procedure, Routine/Standard/Critical tiers, acceptance before dependents, and the hand-back to research (D-030).
---

# Implementation workflow (W1, generalized; D-030)

Procedure only. Code, build files, configs, and tests live in the **target repo**, never in the harness. Gates in AGENTS.md (D-017) always win over this skill.

## Target repo
- **Standalone:** the project's own repo. Its `AGENTS.md` names build/test commands, reference pins, and the hardware boundary; its `ARCHITECTURE.md` and `REVIEW.md`, when present, give interfaces and review rules. The harness never copies these facts.
- **Research sub-task:** the research repo itself. No new repo.
- Lead store: `~/.research-harness/<project>/`. No remote creation or push without approval.

## Spec file
`impl/<UNIT>/IMPL.md` from `templates/IMPL.md`: one file per project or independent unit (several task rows in one file). A Routine task needs no file **only if** it is standalone, has no dependents, and is not part of a W2 sub-task; its commit message then records the checks run and their result as `Acceptance: <checks> PASS`. Otherwise it gets a task row like any other.

## Procedure
1. **Requirements.** Inputs, human-fixed decisions, out of scope.
2. **References.** Official or existing code first. URL + commit + path. Link prior studies; do not redo them.
3. **Design & spec.** Interfaces, units, frames, timing, failure behavior: only what the task needs.
4. **Decompose.** Task table rows: ID, scope, tier, depends-on, **acceptance criteria and verification method, fixed before coding**. Changing them afterwards is recorded with a reason; changing a human-fixed criterion is `NEEDS-INPUT`.
5. **Implement.** TDD where testable (Standard/Critical). One code writer per checkout: while a delegated task is open, the lead does not commit to that checkout (IMPL.md status included); record status after acceptance. Codex's sandbox keeps `.git` read-only, so its `git add`/`commit` ask for human approval in its pane.
6. **Verify & review.** Record command, exit code, and commit for each check. A check not run is `NOT RUN`, never PASS. When a test is the main evidence, show it fails on a seeded defect (mutant) or without the change.
7. **Accept & integrate.** Per tier below. Set the row's status: `ACCEPTED <commit>`, `FAILED`, or `BLOCKED`. A Critical row is `ACCEPTED` only when channel acceptance (if delegated) **and** `review_check.py` (`cross-model-review` §6) both pass for the same commit and tree. Delegated, issue the task with `"tier": "critical"`: its acceptance then lists `required_gates` and is not final by itself, and `channel_accept.py stale` reports `final: true` only after the review gate wrote `completion/<ID>.json` (D-038). The two are independent: start the review as soon as the candidate commit exists; it does not wait for the re-runs.

**Dependency rule:** a task starts only when every task in its depends-on column is `ACCEPTED`. A failed task is fixed and re-verified before any dependent starts:
- lead work: same row ID, new commit;
- delegated, rejected by `channel_accept.py`: new task ID with `parent` = the rejected one (supersession);
- delegated, channel-accepted but the review rejects: the row is `FAILED`; the fix is a new task ID with `parent: null` that cites the earlier ID in `goal` (a channel-accepted task cannot be superseded), followed by a fresh review of the new commit.

## Tiers
| Tier | Typical | Who | Acceptance |
|---|---|---|---|
| Routine | build fix, rename, docs, small config | lead alone | declared checks pass, recorded |
| Standard | module with a clear spec | Codex via `file-channel` by default; the lead when delegating costs more | declared checks pass; delegated → `channel_accept.py accept` exit 0 |
| Critical | algorithm math, core interface, concurrency, real-time loop, hardware command path, safety limit, data mapping a trained model depends on | author + **different-family** reviewer | Standard acceptance **and** a passing review gate (`review_check.py`, with `--acceptance` and `--mailbox` when delegated) on the same commit/tree; every finding validated CONFIRMED / FALSE / UNVERIFIED; dependent math steps VERIFIED (`math-verification`) |

**Research-critical surfaces** (frozen surface, metric, evaluator, run, claim) are never Routine or Standard: route them at intake by the `file-channel` research-critical rule (manual acceptance with contract and frozen-file checks and a current cross-family review).

The lead sets the tier. Raising it is free; lowering a Critical item needs a written reason in IMPL.md. TDD and independent review are not required for Routine tasks.

**Who implements.** The lead does Routine work itself. Standard work that can be specified on its own goes to Codex. The lead keeps it when delegating would cost more than doing it: a few lines, tightly coupled to a decision in progress, or waiting on a result. Critical work has one author and a reviewer of the other family, whichever agent writes it.

**Verification by risk.**

| Change | Verification |
|---|---|
| Docs, a parameter or weight | the related checks, read by the author |
| An ordinary implementation change | the affected unit tests; an independent check where it helps |
| Core algorithm or math | cross-model review |
| Evaluator, dataset, primary metric | strict cross-model review (research-critical routing) |
| Hardware command path, safety boundary | the full Critical gate |
| A candidate inside an approved autonomous editable surface | boundary check, tests, research discussion (D-040) |

Run the full suite only when a shared runner, a shared interface, a protection or a core validator changed.

## Execution limits (D-017 as amended by D-030, D-031)
- L0: builds, unit tests, CPU model inference, and **headless CPU simulator** runs with an **enforced** time limit (`timeout -k 5 <s>` around the command, so a process that ignores TERM is killed 5 s later, or a hard limit inside the test that kills it), a simulator-only network domain, loopback interface only, no hardware backend, no robot network, inside the normal sandbox. Delegated, such checks are ordinary `runs_in: "codex-sandbox"` mandatory checks.
- L0 GPU verification (D-031): the AGENTS.md list and limits (900 s per run, 1 h per task, one job, ≤ 16 parallel environments, headless, unique output dir, no blind reruns, researcher GPU jobs untouched, concurrency only when allowed). Run by the lead if the Codex sandbox cannot; results are implementation evidence only.
- L1 (ask): dependency downloads/installs, simulator GUIs, GPU runs beyond D-031, anything hardware-related.
- L2 (never): acquiring robot control or sending commands to a robot. The human does that.

## Hand-back to research (W2 step 3)
Fill IMPL.md §Hand-back: changed sources (commit, files) and the reason for each, checks with results (incl. `NOT RUN`), review gate result and relation, finding dispositions, acceptance status, limitations. Record each stage's reported token usage (`usage_record.py record`, D-036). Implementation acceptance is **not** evidence for a research claim: performance and hypotheses are judged in W2 (contract, sealed runs). Research-critical surfaces follow the `file-channel` routing rule.
