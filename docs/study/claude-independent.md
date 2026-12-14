# Independent Reference Study — Claude Code (lead)

Status: independent pass, written before any exchange with Codex. Do not edit after the exchange; disagreements go into `docs/REFERENCE_STUDY.md`.

Date: 2026-12-14. All clones are shallow, under the git-ignored `refs/`, and were not executed.

| Repo | Commit | Last commit | License |
|---|---|---|---|
| herdrdev/herdr | fc0f99a5c54e | 2026-12-05 | Apache-2.0 |
| obra/superpowers (v7.1.0) | 522986dabe61 | 2026-12-11 | MIT |
| aimpact-inc/repo-harness (v0.43.0) | a39d0755a256 | 2026-12-14 | MIT |
| openai/symphony | be10a1b79df7 | 2026-09-15 | Apache-2.0 |
| NVlabs/ENPIRE (v0.1.0) | 99ee90acf65b | 2026-09-09 | Apache-2.0 (+ third-party notices) |
| karpathy/autoresearch | 228791fb499a | 2026-03-25 | MIT (stated in README; no LICENSE file) |
| codegrande/openresearch (alphaXiv OpenResearch) | 69768ff1b053 | 2026-09-17 | MIT |
| SakanaAI/AI-Scientist-v2 | e248f3b4cc49 | 2026-12-09 | AI Scientist Source Code License v1.0 (RAIL-derived, use restrictions) |
| isaac-sim/IsaacLab (main, sparse: skills only) | 0d045b5406a5 | 2026-12-14 | BSD-3-Clause (+ Apache-2.0 for mimic) |
| arXiv 2603.27416 (Khandelwal & Gupta) | — | 2026-03-28 | paper; no code link |

## Per-reference findings

### herdr (runtime)
- Installed 0.9.5 equals upstream `Cargo.toml` version, so there's no client/server skew (`herdr status`).
- Primitives: workspace/tab/pane, `agent start|prompt|wait|read|send-keys`, `worktree create|open|remove`, `integration install <agent>` (state hooks), `session` (persist and resume layouts and agent sessions).
- Lifecycle states are `idle|working|blocked|done|unknown`. `agent prompt --wait` gives synchronous delegation. `skills/herdr/SKILL.md` is the agent-facing contract.
- **Verdict: ADOPT** as the only orchestration and transport layer.

### superpowers (general engineering skills)
- 15 skills (`skills/*/SKILL.md`): brainstorming, writing-plans, executing-plans, subagent-driven-development (SDD), dispatching-parallel-agents, test-driven-development, systematic-debugging, verification-before-completion, requesting/receiving-code-review, using-git-worktrees, finishing-a-development-branch, writing-skills, using-superpowers, diagnosing-superpowers.
- Ships official plugins for both Claude Code (`.claude-plugin/`) and Codex (`.codex-plugin/`), so the same skills load in both agents.
- SessionStart hook (`hooks/session-start`) injects `using-superpowers` on startup, clear, and compact.
- SDD keeps a plan-scoped ledger at `.superpowers/sdd/<plan>/progress.md` (`scripts/sdd-workspace`), with resume rules in `references/resuming.md`. That covers task state and session recovery for code tasks.
- `verification-before-completion` provides the evidence-before-claims "Iron Law".
- Gap: reviewers are same-model subagents. `task-reviewer-prompt.md` says "never spawn another reviewer for a second opinion", so there's no cross-model review.
- Conflict risk: SDD's "continuous execution, rulings not stalls" philosophy conflicts with human approval gates for research decisions. We need an override: research-contract changes are a stop condition.
- **Verdict: ADOPT** (install the plugin in both agents), with a small project-level override on stop conditions.

### repo-harness (Herdr-based multi-agent harness)
- Very large (≈2.7k files, Bun ≥1.4, TypeScript CLI `rh`). It requires herdr-core `hc` and `herdr-app`; neither is installed, and our CLI is `herdr` 0.9.5.
- Its source of truth is GitHub issues and PRs (`rh board ...`), with typed hooks guarding tool calls and OAR review receipts.
- Valuable patterns (`assets/reference-configs/herdr-notify.md`):
  - A task assignment states goal, file scope, verification command, and forbidden areas.
  - "Submission and lifecycle status are not task ACK or acceptance."
  - One writer per file, and peer messages never widen authorization.
  - Inspect scrollback before resending after a timeout.
  - Cross-model review is recorded as `model_relation: different-family`.
  - Orchestrator does not implement.
- **Verdict: ADAPT (patterns only); DEFER the tool.** Its runtime dependencies (hc, Bun, GitHub-as-SSOT, OAR) conflict with "minimal complexity" and with our herdr CLI. Adopting it would add a second orchestration layer.

### symphony (tracker-driven orchestrator spec)
- `SPEC.md` (2.3k lines) plus an Elixir reference implementation. It polls Linear, keeps per-issue workspaces, and runs Codex app-server with `approval_policy: never`. Labelled an "engineering preview".
- Useful ideas:
  - A repo-owned `WORKFLOW.md` contract with YAML front matter (§5).
  - Workspace safety invariants (§9.5): cwd == workspace; workspace inside the root; sanitized keys.
  - Restart recovery from tracker and filesystem without a database (§2.1).
- **Verdict: DEFER** (it duplicates Herdr orchestration and depends on Linear). **ADAPT** the safety invariants and the "repo-owned workflow contract" idea.

### ENPIRE (robotics auto-research, NVIDIA)
- `enpire/policy/autoresearch_instruction.md` is the closest existing **research contract**:
  - The agent may change policy/training code only; environment, reset, verifier, safety limits, eval seeds, and artifact schema are frozen.
  - Loop: falsifiable hypothesis → smallest change → unit tests + offline eval → approved trial budget → inspect result.json/events/video → keep only if success and regression gates pass.
  - Preserve failed trials.
  - The experiment record holds: hypothesis, diff, source commit, resolved config, data/ckpt refs, trial budget, results, decision.
- `AGENTS.md` implementation rules:
  - Pin source provenance.
  - Write characterization tests before refactoring.
  - `import` must stay hardware-free.
  - `hardware` pytest marker; real motion is opt-in with preflight.
  - Policy code must not modify reset, verification, or safety code.
- Code:
  - `enpire/env/forge/loop.py`: `TrialRunner`, reset → act → verify, writes `result.json` and `events.jsonl`.
  - `artifacts.py`: `ArtifactStore` with a path-escape guard.
  - `security.py`: key-based redaction.
- **Verdict: ADAPT** the contract text, the experiment-record fields, and the artifact layout and redaction rules into domain-neutral harness templates. Don't depend on the package (it's real-robot-station-specific).

### karpathy/autoresearch
- `program.md` is a minimal autonomous loop. The editable surface is one file (`train.py`); `prepare.py` and the metric are read-only; the time budget is fixed; every experiment is committed; `results.tsv` has keep/discard/crash; there's a simplicity criterion; it says "NEVER STOP".
- **Verdict: ADAPT** the editable-surface vs frozen-evaluation split, the results ledger, and the simplicity criterion. **Reject** "NEVER STOP" in favour of human-approved budgets.

### OpenResearch (`orx`)
- Rust CLI, local SQLite, dashboard at 127.0.0.1:4791, telemetry on by default (opt-out), optional cloud account.
- Cardinal rules (`SKILL.md`):
  - A node is frozen once a run answers it.
  - The run command and environment are an identical contract across nodes.
  - Vary code and config, not environment variables or command knobs.
  - Grow the experiment tree downward.
- `agent-skills/orx-evidence`: the run must print its own evidence; validate the log before claiming; truncated output is not evidence of absence.
- **Verdict: DEFER** the tool (database, dashboard, telemetry). **ADAPT** the cardinal rules and the evidence rules into our experiment skill.

### AI-Scientist-v2
- Best-first tree search over experiments (`ai_scientist/treesearch/`), staged (`bfts_config.yaml` stage1–4), with LLM paper writing and NeurIPS-style LLM review (`perform_llm_review.py`).
- Executes LLM-written code; the README demands a container sandbox.
- License restricts uses and **requires disclosure of machine-generated manuscripts** (§3.2.e).
- **Verdict: DEFER.** End-to-end paper generation is out of scope for a human-directed harness, and the license constraints would propagate to derivatives. The staged tree-search idea and the review rubric are reference only.

### Isaac Lab official agent skills (discovered)
- `skills/user/*` (Isaac Lab main, 2026-12-14) includes: train-rl-agents, debug-rl-training, create-environments, domain-randomization-events, train-multi-gpu, isaaclab-transferring-policies-sim-to-sim (PhysX↔Newton), use-sensors-actuators, migrate-2x-to-3x, and more. Each has `evaluations.md`. Loaded via `AGENTS.md`/`CLAUDE.md`.
- `debug-rl-training` already encodes good research hygiene: one variable per run, reward ≠ task success, checkpoint selection by task metric.
- **Compatibility issue:** the local `~/Repos/IsaacLab` is at **v2.3.2** (tag, 2026-01-29) and has none of these skills. Upstream skills target 3.x APIs. Load only the version-agnostic skills (debug-rl-training) or the 2.x-to-3.x migration skill, after human review.
- **Verdict: ADOPT per project** (a project-level skill source, not baked into the shared harness).

### arXiv 2603.27416 — Agent-driven autonomous RL research (quadruped, Isaac Lab)
- Case study, no code. A human gives directives; the agent ran more than 70 experiments in 14 waves, diagnosed PhysX deadlocks, ported reward terms, and pivoted strategy; the best result was reproduced 5× on different GPUs.
- Requirements it implies:
  - Wave-structured experiment campaigns.
  - Hung-run detection and termination.
  - Small-env diagnosis mode.
  - Multi-seed and multi-GPU reproduction before a claim.
  - Explicit human direction of the agenda.
- **Verdict: requirements evidence**, not a component.

### Other discoveries (not yet source-inspected)
- K-Dense `scientific-agent-skills` (`sympy` and others) is a candidate for symbolic verification. Reviews note there are no enforced validation checkpoints. Needs an inspection pass.
- "math" skills (continuous-claude etc.) use a SymPy → Z3 → Lean routing pattern. No control-theory or Lyapunov-specific skill was found, so **mathematical verification is a real gap → DEVELOP** a thin skill.
- MuJoCo Playground: no official SKILL.md (an `AGENT_PROMPT.md` for tabletop_v0 only); simrig is third-party, unverified → DEFER.

## Cross-cutting conclusions (pre-exchange)
1. Orchestration: Herdr only. Don't add Symphony, repo-harness `rh`, or OpenResearch `orx` (each would be a second orchestrator or a database).
2. Engineering methodology: Superpowers in both agents.
3. Research methodology is the real gap. Write a small set of **research skills plus a research-contract template**, synthesized from ENPIRE, autoresearch, OpenResearch, and Isaac Lab debug-rl-training.
4. Cross-model review: Superpowers lacks it. Add a thin Herdr-based "cross-review" skill: the lead prompts Codex with a review package and a file-based result.
5. Domain skills (Isaac Lab, MuJoCo) are project-level, version-pinned, and never part of the shared harness core.
6. Environment blocker: the Codex Linux sandbox (bubblewrap) fails on Ubuntu 24.04 because `kernel.apparmor_restrict_unprivileged_userns=1`. Fixed by a scoped AppArmor profile for `/usr/bin/bwrap` (human-approved).

## Addendum A — second pass on discovered references (2026-12-14, still pre-exchange)

Evidence classes: **PROVEN** = verified in source or reproduced locally; **EXPERIMENTAL** = prototype, preview, or research code; **UNSUPPORTED** = claim not verifiable from source.

| Reference | Commit | License | Finding | Class | Verdict |
|---|---|---|---|---|---|
| K-Dense-AI/scientific-agent-skills | 157fc7be3a4b (2026-12-14) | MIT (skill-level licenses vary) | 177 skills. Relevant: `sympy` (408 lines; "Solve and Verify" pattern, explicit assumptions; reviewed against SymPy 1.14.0), `hypothesis-generation` (stdlib-only validators: `validate_hypothesis_schema.py`, `check_falsification_controls.py`, `lint_causal_claims.py`), `experimental-design` (numpy and pandas DOE and randomization), `statistical-power` / `statistical-analysis` (statsmodels), `peer-review` (`audit_statistics_reproducibility.py`, `validate_claim_evidence.py`), `pufferlib` (RL, version-aware, `repro_plan.py`) | Skill text PROVEN present; script correctness EXPERIMENTAL (not run) | **ADOPT selectively**, pinned by commit, each skill inspected before install |
| parcadei/continuous-claude-v3 | d07ff4b06b62 (2026-01-26) | MIT | `.claude/skills/math*` routes to `opc/scripts/cc_math/{sympy_compute,z3_solve,math_scratchpad}.py`, plus Lean proof scratch files. One maintainer, 114 skills, Docker and Braintrust hooks; stale for 11 months | EXPERIMENTAL | **DEFER** the package; **ADAPT** the SymPy → Z3 → (Lean) routing idea |
| google-deepmind/mujoco_playground | f94196458d65 (2026-12-14) | Apache-2.0 | `AGENTS.md` holds repo conventions (uv, absl, pyink, `MUJOCO_GL=osmesa`). `tasks/agentic/tabletop_v0/AGENT_PROMPT.md` uses the agent as the policy (VLM teleop), which isn't harness material | PROVEN | Project-level context only; **DEFER** |
| ai-boost/awesome-harness-engineering | d502c4e5cd77 | CC0/MIT (list) | Discovery index. Harness-eval candidates: Inspect AI (evaluates Claude Code/Codex as black boxes), Terminal-Bench, EvalShift | — | Inspect AI → **DEFER** until the harness eval needs automation |
| Isaac Lab 2.3.2 (local, read-only) | v2.3.2 tag 37ddf626 | BSD-3 | `scripts/reinforcement_learning/rsl_rl/train.py`: timestamped `log_dir`, `params/env.yaml` + `params/agent.yaml` (`dump_yaml`, L213–214), `runner.add_git_repo_to_log` (L205), seed handling (L124–143) | PROVEN | **ADOPT** the native run directory as the experiment artifact; the harness adds only a run manifest that points at it |

### Isaac Lab version separation (constraint: stay on 2.3.2)
- **Version-independent (methodology):** `debug-rl-training` workflow and validation checklist (one variable per run, reward ≠ task metric, checkpoint by task metric), `plan-manipulation-tasks` phase-gate idea.
- **Version-specific (API):** create-environments, train-rl-agents (uv entry points), use-presets, select-backends (Newton/OvPhysX), sim-to-sim PhysX↔Newton, prepare-assets-for-newton, migrate-2x-to-3x. All assume 3.x.
- **Harness rule:** shared skills hold methodology only. API instructions live in a per-project overlay pinned to `isaaclab==2.3.2` and are generated from that version's docs and source, never from upstream main.

### Project context observed (read-only)
`~/Repos/AISL-RL/CLAUDE.md` (62 lines, Korean) already describes the env, agent, model, and train-loop architecture. Downstream repos already carry project context, so the harness provides a project-overlay template and must not overwrite existing files.

### File channel: persistent or workaround? (lead's independent view)
Verified 2026-12-14: Codex's workspace-write sandbox runs commands but `herdr` fails with `PermissionDenied` (sandbox seccomp blocks the socket). T000 round trip passed (sha256 match, R000 request delivered).
Leaning **persistent**:
- It's sandbox-agnostic and model-agnostic.
- The task and result files are durable research records, which serves traceability.
- It survives agent crashes and context compaction, which supports session recovery.
- Superpowers SDD already uses report files.
- repo-harness separates lifecycle status from acceptance in the same way.

Herdr stays the wake-up and lifecycle transport; files are the payload and acceptance evidence.
