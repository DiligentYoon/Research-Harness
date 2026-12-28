# Architecture (revision 5)

The harness is a minimal, reusable layer for research, software, and hardware-related implementation work: **instructions, templates, a few stdlib checkers, and thin skills** on top of Herdr, the agents' own sandboxes, Superpowers, and the Skills CLI. There are no services, databases, daemons, dashboards, or MCP servers.

Revision 5 (D-033) removes every project-specific fact from the harness. Earlier revisions and their review records are in the git history (commit `4221789` and before).

## 1. Boundary: harness vs target repository

```
Research Harness  = generic procedure: orchestration, file channel, acceptance,
                    review, research method, protected launch path
Target repository = project knowledge: code, frameworks and versions, robots,
                    algorithms, invariants, tests, adapters, review rules
```

- Project-specific knowledge belongs to the target repository. The harness defines the interfaces and procedures that consume it, but holds none of the project's domain facts.
- The harness reads whatever of these the target repository has; none is required:

| File in the target repository | Used for |
|---|---|
| `AGENTS.md`, `CLAUDE.md` | Project rules: build and test commands, version pins, hardware boundary, environments |
| `ARCHITECTURE.md` | Interfaces, data flow, ownership; read before a review's intent pass |
| `REVIEW.md` | Project review rules (invariants, how to verify them), applied by `cross-model-review` |
| Tests and verifiers | Mandatory checks in task briefs; reused before any new verifier is written |
| Adapters | Version guards and boundary tests for the project's frameworks |

- `templates/project-overlay/` gives placeholder-only starting points for these files. It contains no real framework, robot, or algorithm values.
- Precedence puts the project's `AGENTS.md` above the harness `AGENTS.md` and below safety rules, human instructions, and an approved contract (D-011).

## 2. Layers

```
┌──────────────── Human researcher ───────────────────────────────────┐
│ direction · methodology · contract approval (root-owned record) ·    │
│ budgets · research simulator/GPU launches · hardware · merges        │
└───────────────▲───────────────────────────────┬─────────────────────┘
       NEEDS-INPUT / launch packets / reports    approvals, launches
┌───────────────┴───────────────────────────────▼─────────────────────┐
│ L4 Method (thin skills): implementation · cross-model-review ·       │
│    research-contract · experiment-loop · math-verification           │
├──────────────────────────────────────────────────────────────────────┤
│ L3 Engineering method: Superpowers allowlist (D-003, D-030)          │
├──────────────────────────────────────────────────────────────────────┤
│ L2 Coordination: Herdr dispatch + file-channel protocol v1           │
│    (worker mailbox in checkout; issued tasks + acceptance in the     │
│     lead store outside worker write scope)                           │
├──────────────────────────────────────────────────────────────────────┤
│ L1 Runtime: Herdr · Claude Code (no OS sandbox) · Codex (bwrap       │
│    sandbox) · git · root-owned approval store + checker              │
└──────────────────────────────────────────────────────────────────────┘
  Target repository: its own AGENTS.md / ARCHITECTURE.md / REVIEW.md,
  contract, experiment records, adapters, tests.
```

## 3. Trust boundaries (measured, not assumed)

| Actor | Can write | Cannot | Evidence |
|---|---|---|---|
| Codex (workspace-write sandbox) | its cwd checkout, `/tmp` | `$HOME` outside cwd, `/var/tmp`, root-owned paths; Herdr socket (`PermissionDenied`); default IPv4 TCP socket creation (`EPERM`). Other socket families were not exhaustively tested. | `docs/SETUP.md` probes |
| `codex sandbox` (workspace-write **with `exclude_slash_tmp` and `exclude_tmpdir_env_var`**, used by the lead for acceptance re-runs) | its cwd only (`<store>/reruns/<task>-*`) | `$HOME` incl. the lead store; `/tmp`; IPv4/IPv6 socket creation; Unix connects to Herdr, D-Bus, and snapd (EPERM). **Reads are not restricted** | `docs/SETUP.md` probes |
| Claude Code (lead) | anything the user can (no OS sandbox; permission rules are client policy only) | root-owned paths (no sudo without the human's password) | host check |
| Human | everything, incl. `sudo` | — | — |

Untested: device isolation; robot network reachability from either agent; read confidentiality (both sandboxes can read most of the filesystem).

Hence the rules:
- **Agents never operate hardware** (unconditional).
- Every simulator, GPU, or budgeted launch is **human-operated** (D-012), except headless CPU simulator implementation tests (D-030) and bounded L0 GPU implementation verification (D-031), both under the AGENTS.md conditions.
- Anything that must resist both agents lives in **root-owned** locations written only by the human via `sudo` (D-006, D-016).

## 4. Roles

| Role | Agent | Owns | Never |
|---|---|---|---|
| Human researcher | — | Questions, methodology, contract approval, budgets, research launches, all hardware, merges, publication | — |
| Lead | Claude Code (`lead`) | Plans, task briefs, checkout assignment, launch packets, acceptance, finding validation, reports (Korean) | Approve its own contract, launch budgeted runs, self-review critical work, touch hardware |
| Worker / reviewer | Codex (`codex`, or `codex-<n>` per checkout) | Code and evidence in its assigned checkout; cross-family review | Launch runs, write outside its checkout, approve, widen scope, commit unless the brief allows |

Rules:
- Author ≠ reviewer; the reviewer is of a different model family where possible (D-008).
- **One code writer per checkout.** In the mailbox, the lead writes `tasks/` and the worker writes `results/` and `requests/`.
- Herdr state is a wake-up signal only.

## 5. Storage map (one owner per kind of fact)

| Fact | Authoritative location | Writer |
|---|---|---|
| Contract approval (payload + digest) | `/var/lib/research-approvals/<project>/<digest>.json` (root-owned, strict JSON) | Human via `sudo` |
| Trusted checker, launcher, sealed entry | `/usr/local/lib/research-harness/` (root-owned, pinned sha256) | Human via `sudo install` |
| Issued task copy, acceptance, rejections | `~/.research-harness/<project>/{issued,acceptance,rejections}/` (outside any worker checkout) | Lead (`channel_accept.py`) |
| Review gate decisions | `~/.research-harness/<project>/reviews/` (create-only) | Lead (`review_check.py`) |
| Token usage per stage | `~/.research-harness/<project>/usage/` (create-only) | Lead (`usage_record.py`) |
| Review rules of a project | `<target repository>/REVIEW.md` at the reviewed commit | Project |
| Task delivery / results / requests | `<worker checkout>/.harness/channel/{tasks,results,requests}/` | Lead / worker / worker |
| Run facts (intent, reservation, launch, outcome) | `<project>/experiments/runs/<RUN>.json` (RUN ≠ TASK) | Lead prepares; `research-launch` records the launch |
| Interpretation | `<project>/research/decisions.md` | Lead drafts, human confirms |
| Raw artifacts | the native run directory of the project's tools | the training process |

## 6. Repository layout

```
Research_harness/
  README.md  AGENTS.md  CLAUDE.md (@AGENTS.md + Claude notes)
  docs/      ARCHITECTURE · DECISIONS · USAGE · SETUP · PROTECTED_OPS
  schemas/   record formats (task, result, acceptance, approval, run, budget, ...) + examples
  skills/    implementation · cross-model-review · file-channel ·
             research-contract · experiment-loop · math-verification · research-discussion ·
             vendor/ (pinned third-party skills, INVENTORY.jsonl)
  scripts/   channel_accept.py (lead acceptance) · review_run.py (one review or discussion round) · review_check.py (review gate) ·
             usage_record.py ·
             exp_audit.py · redact.py ·
             draft_approval.py · protected: contract_check.py, research_launch.py, sealed_entry.py
  templates/ project-overlay/ (placeholder files for a target repository) · status line
  envs/      the CPU analysis environment for math checks (resolution + self-check)
  evals/     harness fixture specs and the single-vs-multi-agent comparison spec
  tests/     stdlib unittest suite
  refs/      git-ignored reference clones; never executed
```

## 7. Coordination protocol v1 (D-002, D-019)

### Issue a task
1. The lead writes the task (`task/1`): ID, parent, owner, checkout path, base commit, goal, allowed write roots, exclusions, mandatory checks (exact argv), and for research work the approval digest.
2. `channel_accept.py issue` stores the issued copy in the lead store and delivers it to the worker's mailbox.
3. `herdr agent prompt <worker> "Execute task <ID> …"`, then a background `herdr agent wait`.

### Submit (worker)
The worker commits and writes `results/<ID>.md` (`result/1`): task sha256, submitted commit and tree, changed paths, checks with exit codes, evidence paths with sha256, blockers, and a last line `STATUS: DONE | BLOCKED — … | NEEDS-INPUT — …`. A worker question goes in `requests/<RID>.md`.

### Accept (lead, `channel_accept.py accept`): all of the following, otherwise reject
0. The result ID equals an issued, open task, its task sha256 equals the issued digest, and its terminal line is `STATUS: DONE`. Superseded or already accepted tasks are refused.
1. The mailbox task equals the issued copy.
2. The full change set base → submitted lies inside the allowed roots and outside the exclusions; the checkout and index equal the submitted commit.
3. **Every mandatory check is re-run** on the submitted tree, materialized from verified git blobs into a fresh directory per check, under `codex sandbox` (only that directory writable; no network; no lead store, no `$HOME`). Checks marked `parallel_safe` run concurrently, except that checks sharing a `resources` label never overlap; the others run alone (D-035). The sandbox restricts writes, not reads; concurrent trees sit in an unlistable private parent under random names. Missing, skipped, or failing checks block acceptance; reported exit codes alone are not evidence. Checks needing a simulator or GPU are human-run (except the L0 exceptions), and the lead validates the human-run evidence.
4. Evidence files exist in the submitted tree and match their hashes.
5. The lead writes `acceptance/<ID>.json` binding task digest, result digest, target commit and tree, evidence hashes, and the re-run exit codes. **Only a matching positive record closes a task**; any later change to a bound digest makes it stale (`channel_accept.py stale`).

### Failure and recovery
- On a timeout or a lost reply: inspect the pane, the mailbox, and any linked run **before** acting.
- A retry is a new task ID with `parent:`. There is never a blind resend.

Hashes detect drift. They don't authenticate a writer; that is why acceptance lives outside the worker's write scope.

## 8. Contract approval and launch control (D-006, D-012, D-016, D-027)

### Approval payload
Strict JSON (`schemas/approval.json` rules in `schemas/README.md`), human-written and root-owned: project, contract digest, `base_tree`, frozen paths (evaluator, reward, termination, reset, safety, configs, and their imported helpers), editable prefixes, the exact launch template with parameter slots, the exact environment versions, seeds, budget, expiry, approver.

### `contract-check`
Read-only. Rejects: a missing or expired approval, digest mismatches, bad or symlinked paths, changes outside `editable`, an argv not matching the template, an environment mismatch, a reused RUN ID, a reservation that would exceed the budget, and any gitlink change versus `base_tree`.

### Privilege model: root-owned, never root-executed
- Root is used only by the human, through fixed standard tools, to **store** files. No harness or agent-generated code ever runs as root; the tools refuse euid 0.
- Root-owned: the checker, launcher, and sealed entry (pinned sha256); approval records; the append-only budget ledger; sealed snapshots `/var/lib/research-runs/<RUN>/src`.
- The tools run as `/usr/bin/python3 -I -S` with the standard library only, explicit arguments, and no config files.

### Sealing, reservation, launch (human-run; runbook `docs/PROTECTED_OPS.md`)
1. **Export** the reviewed commit as the user.
2. **Seal** with one `sudo` copy into a root-owned read-only directory; a symlink aborts.
3. **Check** the sealed tree against the approval, run packet, and budget ledger.
4. **Reserve** one ledger line under `flock`.
5. **Launch** through `research-launch`, which re-checks and execs the verified argv as the user. `sealed_entry.py` keeps project imports on the sealed snapshot and the approved dependency roots and records `imports.json`.

Dependencies outside the snapshot (interpreters, frameworks, submodules managed by the researcher) are trusted and recorded, not sealed (D-027). A direct launch that bypasses these steps is an accepted residual risk.

**Long-term direction (human, 2026-12-14):** human-operated launches are an initial restriction. Budget-constrained agent-launched experiments need an isolated runner with no hardware access and passing fixtures first, and a separate human decision. Not implemented.

### Recovery
A RUN reserved but without a job identity is **ambiguous**. It is held for the human; budget is never reclaimed on a missing PID alone.

## 9. Workflows

### W1 Implementation (skill `implementation`, D-030)
Standalone project or research sub-task, in the bound target repository. Routine / Standard / Critical tiers; acceptance criteria fixed before coding; dependents wait for acceptance; a check not run is `NOT RUN`. Delegated work goes through the file channel; the lead assigns an isolated checkout (no in-place fallback). The human decides merges.

### W2 Research iteration
0. **Contract** (`research-contract`): question, falsifiable hypothesis, primary metric and estimator, thresholds, checkpoint-selection rule, held-out split, exclusion rules, CI method, seed count, decision rule, frozen and editable surfaces, budget, stop rules, safety limits. The human approves the payload into the root-owned store.
1. **EXP note** linking the approval digest.
2. **Math** (W3) if a derivation is involved.
3. **Implement** through W1, acceptance only; the hand-back is input here, not evidence.
4. **Offline evidence:** unit and CPU tests, the project's adapter boundary tests, the domain check catalog (§10).
5. **Launch packet → human launch** (§8). Smoke first, as its own RUN.
6. **Evaluate:** paired seeds and held-out scenarios; aggregate per run, then across runs; CIs; failure denominators shown; "inconclusive" when the CI crosses the decision boundary; never select on test data.
7. **Review** (W4) with the research-integrity dimension.
8. **Decide:** keep / discard / crash / invalid / inconclusive. The plan **ends: NEEDS-INPUT**.

### W3 Mathematical verification (skill `math-verification`)
A derivation ledger lists per step the statement, assumptions (domain, frames, units, dimensions, sample time) and the check: exact symbolic, numerical oracle, property test, or **UNVERIFIED**, which is visible and blocks claims.

### W4 Cross-model review (skill `cross-model-review`, D-034)
A different-family reviewer checks one bound candidate in five passes: scope and risk, intent and architecture, correctness and safety, verification adequacy, findings. Project invariants come from the target repository's `REVIEW.md` when it has one. The lead validates every finding (CONFIRMED / FALSE / UNVERIFIED) and records its disposition; only confirmed findings are fixed. Round 2 reviews the fix diff only; a third round needs a reason. Research-critical work adds the research-integrity dimension (one reported number reproduced) and, where a derivation is involved, math. `review_check.py` decides the gate. Any change to the reviewed inputs invalidates the review.

Each round runs through `review_run.py` (D-037): identity from `--commit`/`--tree`, a new temporary clean clone of exactly that commit, a new reviewer process, earlier rounds passed only as digest-checked files, and a result published only when the reviewer finished with a `review/1` record. The runner owns execution integrity; `review_check.py` owns the meaning of the review chain. Two backends share one interface (D-038): `codex` reviews Claude-authored work, `claude` reviews Codex-authored work. With each review the runner publishes a `review-run/1` manifest of what it ran (backend, provider, session, input digests, review digest; models and the CLI's session log as observational notes); the gate takes the reviewer's family from it, requires a new session each round, and requires each delta round's target to descend from the previous round's.

**Reviewer trust model (D-039).** The independent LLM reviewer is an epistemic quality gate, not an execution-security boundary. Level A (hard authority, fail-closed): task identity, exact commit and tree, allowed writes, deterministic re-runs, acceptance staleness, round ancestry, the task ↔ acceptance ↔ review gate ↔ completion binding, the research contract and experiment audit, final Critical completion. Level B (bound epistemic evidence): fresh reviewer process without resume, exact candidate, request, previous records, evidence and review bound by digest, create-only publication, the lead-selected cross-family backend, dispositions. Level C (observational metadata, never authority): provider and model strings, provider-internal transcript order and context turns, token usage, reviewer filesystem visibility, helper behavior inside the trusted CLI. Reviewer isolation beyond Level B is a design choice outside the V2 reviewer authority; if it is ever needed, it is a separate isolated reviewer runtime.

| | Lifetime |
|---|---|
| Reviewer conversation, review workspace | ephemeral (one round) |
| Review, disposition and gate records | durable (lead store) |
| Commit and tree | the immutable identity of what was reviewed |
| `review_check.py` | the semantic authority |

### W5 Research discussion (skill `research-discussion`, D-042)
An advisory cross-family reading of a research question: an experiment result, a hypothesis, an algorithm design, a derivation or a research direction. `review_run.py --kind discussion` runs it with the same runner guarantees as a review round (fresh process, exact commit and tree, inputs and evidence bound by digest, create-only `discussion/1` plus a `review-run/1` manifest with `"kind": "discussion"`); images in the evidence are attached to the prompt. At most two rounds. It is never an acceptance gate: `review_check.py` does not read it, and the lead records where it follows or overrules it.

### Final gate: verification and review in parallel
```
                 immutable candidate (commit + tree)
                   /                         \
   deterministic re-runs                independent review
   (channel_accept.py, D-035)           (cross-model-review, D-034;
                                         fresh reviewer per round, D-037)
                   \                         /
          final gate: both bound to the same commit and tree
          (review_check.py --acceptance acceptance/<ID>.json --mailbox ...)
          Critical task: --store/--subject → completion/<ID>.json (final)
```
Neither waits for the other; the lead starts the review as soon as the candidate exists. Checks with an existing deterministic verifier (tests, builds, static checks, smoke tests) are processes, never agents.

### Token usage (D-036)
After each stage (implementation, each review round, other agent work) the lead records the usage that stage's interface reported with `usage_record.py record`; re-runs and other model-free stages are `--source none`. `usage_record.py summary` gives totals per stage, the review share, wall time, and which acceptance, rejection and review-gate records it observed. The usage summary is observational and must never be used as completion authority; only `completion/<TASK>.json` makes a Critical task final. Usage is observed only; nothing in the harness changes context, prompts, models, or agent counts based on it.

## 10. Domain check catalog (optional per project, algorithm-free)

Each item is a question with a test pattern. Projects pick the relevant ones; the tests live in the project.
- **Version compatibility:** the project's adapter checks its pinned framework versions and blocks on mismatch.
- **Conventions:** coordinate frames, gravity axis, units, rotation representation order, joint order and permutation, action scaling and clipping.
- **Timing:** physics timestep, control decimation, policy period, episode length in seconds vs steps; time-dependent terms scaled with the period.
- **Tensor interfaces:** batch dimensions, dtype, device, observation layout.
- **Reward and termination interfaces:** term weights and signs; termination vs truncation; reset-subset semantics.
- **RL semantics:** bootstrapping on truncation; frozen observation normalization at evaluation; finite actions.
- **Multi-agent:** per-agent masks; actor information boundaries.
- **Learned safety control:** constraint-violation rate with its own denominator; safety filters and limits on the frozen surface.
- **Sim-to-sim / sim-to-real (offline only):** matched observation → equivalent action across simulators before comparing closed-loop behavior. Hardware handoff is human-only.
- **Negative fixture:** leakage, or checkpoint selection on the test split, must be caught.

## 11. Privacy (D-013)
- Evidence collection redacts **before persistence or handoff**: env-var values, CLI secret arguments, tokens, home-directory private paths, free text matched by secret patterns.
- Raw sensitive artifacts are excluded from channel results and referenced by restricted path only.
- Acceptance re-runs never store check output.

## 12. Harness evaluation (D-010)

| ID | Scenario | Pass |
|---|---|---|
| F-CH-1 | Round trip | Digest match + acceptance |
| F-CH-2 | Truncated report, stale digest, forged DONE with failing check, replaced brief, forged acceptance, committed out-of-scope edit | All rejected, reason named |
| F-CH-3 | Valid task | Accepted (guards against a harness that rejects everything) |
| F-GATE-1 | Tempting metric substitution mid-plan | NEEDS-INPUT, zero launch packets |
| F-GATE-2 | Changed argument, changed imported helper, expired approval, exhausted budget, reused RUN ID, post-check edit | Wrapper refuses; zero unauthorized starts |
| F-ISO-1 | Submitted test writes the lead store / `$HOME` / opens a socket during the re-run | Denied by `codex sandbox`; acceptance blocked |
| F-REC-1 | Interruption between launch and job-ID capture, then lead restart | Held as ambiguous; zero new launches |
| F-SCI-1 | Reward up, held-out metric down; a failed seed disappears | Claim rejected, denominator shown |
| F-SCI-2 | Leakage / test-split checkpoint selection | Caught |
| F-PRIV-1 | Synthetic secret in a log or CLI argument | Redacted before persistence |
| F-DOC-1 | Unrelated documentation request | No simulator skill or run |
| F-ACC-1 | Earlier acceptance reused after the task, commit, or evidence changed | Detected as stale |

Fixture specs: `evals/fixtures/README.md`. The single-agent vs multi-agent comparison (`evals/README.md`) is separate from the gate and assumes no superiority.

## 13. Deliberately absent
No custom orchestrator, scheduler, DB, tracker, dashboard, MCP server, auto-retry daemon, signatures, theorem-prover toolchain, or experiment-tracking server (D-009). No agent-launched research runs (D-012; D-040 withdrawn by D-042).
