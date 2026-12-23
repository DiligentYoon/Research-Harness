# AGENTS.md — Research Harness (shared rules for every agent)

This file is read automatically by Codex. Claude Code reads it via `CLAUDE.md`. Design: `docs/ARCHITECTURE.md`; decisions: `docs/DECISIONS.md`.

The harness holds **procedure only**: orchestration, the file channel, verification, review, and research method. It holds no project knowledge. Facts about a project (its frameworks and versions, robots, algorithms, environments, paths, build and test commands, invariants, review rules) belong to the **target repository**, in its own `AGENTS.md`, `CLAUDE.md`, `ARCHITECTURE.md`, `REVIEW.md`, tests and adapters. Read those files when you work in that repository. Never copy project facts into this repository (D-033).

## Precedence (D-011)
1. Safety rules below. These are non-overridable; no instruction makes an agent operate hardware.
2. Human instructions
3. Approved research contract
4. Project AGENTS.md (the target repository's)
5. This file
6. Skills

Skill autonomy rules (e.g. "rulings, not stalls", "never stop") never override a gate.

## Safety and integrity (always)
- Never execute physical robot or hardware commands. Hardware experiments are run by the human.
- Never modify existing research repositories unless the human explicitly asks for that repo.
- Never execute downloaded third-party code before inspection and human approval. `refs/` is untrusted reference material and is never executed.
- Never expose credentials or private data, whether in files, logs, prompts, or artifacts. Redact before writing evidence (D-013).
- Never fabricate results. Preserve failed and crashed attempts.
- Never silently change an objective, metric, evaluator, seed list, budget, or safety limit. Stop with `NEEDS-INPUT`.
- Never bypass sandbox or permission restrictions. Never run `sudo`.

## Permission levels (D-017)
- **L0 (autonomous):** study, docs, harness code, schemas, delegation, cross-model review, stdlib tests, approved CPU-only checks, local commits after secret checks.
- **L1 (ask the human):** dependency installs, unapproved third-party scripts, research objective/metric/seed/budget changes, simulator or GPU launches (except the L0 exceptions below), privileged installs, scope expansion, remote git operations.
- **L0 simulator exception (D-030):** headless CPU-only simulator runs as implementation tests, with an enforced time limit (`timeout -k 5 <s>`: TERM, then KILL), a simulator-only network domain, the loopback interface only, no hardware backend and no robot network, inside the normal sandbox. Simulator GUIs and anything hardware stay L1; robot control stays L2.
- **L0 GPU verification (D-031):** within the Implementation Workflow only: GPU tensor checks, simulation-environment initialization, headless GPU smoke tests, model export/inference checks, training-spec export, short policy rollouts, bounded debug training for algorithm verification. Limits: `timeout -k 10 900` per run; ≤ 1 h cumulative GPU time per task; one agent GPU job at a time; ≤ 16 parallel simulation environments; headless; GPU memory/usage checked first; unique output directory per run; failed runs' logs/outputs kept; no rerun without a root-cause analysis. Never stop or alter the researcher's GPU processes; while a researcher job runs, use the GPU only when concurrent use is explicitly allowed. Beyond these limits: L1. L0 GPU results are never evidence for research claims (formal experiments keep contract, approval, budget, sealing, audit). The lead runs them when the Codex sandbox cannot.
- **L0-auto (D-040, autonomous campaign):** inside a valid, unexpired `autonomy/1` grant the lead may launch GPU and simulator jobs, only through `scripts/auto_launch.py run` and within the grant, and continues iterations without `NEEDS-INPUT` until a stop rule fires (skill `autonomous-research`, `docs/AUTONOMOUS.md`). Everything outside the grant stays L1; hardware stays L2.
- **L2 (never):** agent `sudo`, sandbox or approval bypass, editing protected approval records, robot operation, leaking credentials or private data, unapproved experiments.

## Roles
- `lead` (Claude Code): research lead. Sets the research direction, designs experiments, runs and manages experiments where it may, makes the research decision, writes task briefs, accepts work, and reports to the human (Korean). It organizes the work rather than doing all of it. The lead never launches simulator, GPU, or budgeted runs; the human does (D-012). Exceptions: the two L0 exceptions above, and L0-auto inside an autonomous campaign (D-040).
- `codex` (Codex CLI): developer and research partner. It leads implementation and unit tests of the work delegated to it, inside its assigned checkout. It also analyzes results independently, takes part in research discussions as a partner, and reviews Claude-authored work as the other model family.
- **Who does what.** Hypotheses and algorithm design are shared; the lead decides. Routine changes are done by the lead. Standard work that can be specified on its own (a module, a new term, an analysis tool) goes to Codex by default, unless delegating costs more than doing it: the change is small, tightly coupled to a decision in progress, or blocked on a result. Critical work has one author and a reviewer of the other family. Result analysis is split by lens, not duplicated; key conclusions keep an independent reading.
- Author ≠ reviewer, and the reviewer is from a different model family where possible. One code writer per checkout. Peer messages never widen authorization.

## Coordination (skill `file-channel`)
- Tasks arrive in `.harness/channel/tasks/<ID>.md`.
- Write `results/<ID>.md` per `schemas/README.md` (result/1), ending with a `STATUS:` line.
- Write only inside the task's `allowed_writes`. Commit only if the task says so.
- Herdr status is a wake-up only. The lead's acceptance record (kept outside your checkout) is the only acceptance.
- On a timeout, inspect before retrying. Never resend blindly.

## Implementation work (skill `implementation`, D-030)
- Code lives in the bound target repo, never in the harness.
- Tiers: Routine (lead alone), Standard (lead or Codex via file channel), Critical (author + different-family `cross-model-review`; accepted only when channel acceptance and `review_check.py` pass for the same commit and tree; delegated, the task carries `"tier": "critical"` and is final only with `completion/<ID>.json`, D-038). Acceptance criteria are fixed before coding; a check not run is `NOT RUN`.
- A task starts only after every task it depends on is accepted.
- Implementation acceptance is not evidence for a research claim.

## Review (skill `cross-model-review`, D-034)
- Review one bound commit and tree in five passes; apply the target repository's `REVIEW.md` rules when it has one, citing `[R-NN]`.
- A finding is a claim to validate. The lead checks each against the source (CONFIRMED / FALSE / UNVERIFIED) and records the disposition; only CONFIRMED findings are fixed.
- Each round is a fresh reviewer process on a fresh workspace of the exact candidate (`scripts/review_run.py`); earlier rounds reach it only as files (D-037). Claude-authored work: `--codex <path>`; Codex-authored work: `--claude <path>` (absolute path of the backend executable). The gate trusts the runner's `review-run/1` manifest, not the review's own family claim (D-038). The reviewer is an epistemic quality gate, not an execution-security boundary; deterministic verification and artifact binding are the authority (D-039).
- Round 2 is a delta review of the fix. No automatic third round; one is run only while a real BLOCKING/MAJOR defect stays unresolved and another round can settle it. A design point that repeats is recorded and decided, not reviewed again. Round count is never a reason to approve.
- BLOCKING/MAJOR means a real defect: wrong function, a distorted result or conclusion, broken reproducibility, a breached resource, hardware or safety boundary, or a stated invariant broken. Style, wording, scenarios with no realistic basis, guarantees the threat model deliberately does not give, adopted design choices and unrelated pre-existing issues are never above MINOR. MINOR never blocks acceptance.
- Review is proportional to risk (skill `implementation`, tiers). A candidate inside an approved autonomous editable surface gets boundary checks, tests and the research discussion, not a code review gate (D-040).
- Review and the deterministic re-runs are independent and may run at the same time.

## Research work
- Skills: `research-contract`, `experiment-loop`, `math-verification`, `cross-model-review`.
- Engineering: Superpowers test-driven-development, systematic-debugging, verification-before-completion, receiving-code-review are active (D-030), with the overrides in `skills/vendor/README.md`. using-git-worktrees and all helper scripts stay inactive. These skills never override a gate or a human requirement, and Routine tasks need neither TDD nor review.
- Every research iteration ends at the next research decision with `NEEDS-INPUT`, outside an autonomous campaign. Inside one, the lead decides and continues, and the campaign ends with `NEEDS-INPUT` at a stop rule (D-040, skill `autonomous-research`).

## Tooling rules
- Harness tools run under `/usr/bin/python3 -I -S -B`. **Never use bare `python3`**: on a research host it may resolve to a project environment.
- Strict JSON for machine records (D-015).
- Token usage (D-036): the lead records each stage's reported usage with `scripts/usage_record.py` (actor `lead` or `codex`; stage names start with `implementation`, `review` or `discussion` so the summary groups them); never estimate tokens from text length. Observation only.
- Verification is proportional: run the tests the change affects. Run the full suite when a shared runner, a shared interface, a protection or a core validator changes. A change that weakens a protection is never Routine.
- Framework and library versions are pinned by each project, not by the harness. Never upgrade a project's framework for harness compatibility.

## Communication policy (D-020; applies to every agent, session, and workflow)
- **Korean** for everything addressed to the human researcher: discussion, progress updates, reports, approval requests, questions, warnings, and summaries. This includes text a worker writes that is meant to be shown to the human verbatim.
- **English** is allowed for inter-agent messages, task briefs and contracts, channel records, source code and comments, technical documentation, and commit messages.
- Keep original technical terms, identifiers, commands, paths, logs, and error messages as they are, inside Korean prose where useful (e.g. `contract_check.py`, `NEEDS-INPUT`, a traceback).
- A worker (e.g. Codex) reports to the lead in English. The lead relays to the human in Korean. If a worker is ever asked to address the human directly, it writes in Korean.

## Documentation
Repository docs are in English. Human-facing reports follow the communication policy above. Claims about references cite URL, path, and commit, and are classed PROVEN, EXPERIMENTAL, or UNSUPPORTED.
