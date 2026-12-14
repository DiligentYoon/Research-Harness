# Reference Study (consolidated)

Method:
- Claude Code (lead) and Codex studied the references **independently**: `docs/study/claude-independent.md` and `docs/study/codex-independent.md` (Codex task T001).
- They then critiqued each other: `docs/study/claude-on-codex.md` and `docs/study/codex-on-claude.md` (T002).
- This file is the reconciled result. Disagreements and their resolutions are listed in the "Disagreements" section below, and the decisions are in `DECISIONS.md`.

Rules:
- All clones are shallow, under git-ignored `refs/`, and **nothing from them was executed**.
- Evidence classes:
  - **PROVEN**: observed in source or configuration, or reproduced on this host.
  - **EXPERIMENTAL**: prototype, preview, research code, `status: experimental`, or our own untested proposal.
  - **UNSUPPORTED**: README or paper claim that we could not verify.
- A PROVEN procedure shows what a skill *specifies*. It does not show that agents comply or that it works.

Study date: 2026-12-14. Host: Ubuntu 24.04.5, herdr 0.9.5, Claude Code 2.1.346, codex-cli 0.177.4, Isaac Lab v2.3.2 (local, read-only).

## 1. Inventory

### 1.1 Assigned references
| Reference | Commit · last commit · license | Maturity | Runtimes | Key evidence (paths relative to the clone) |
|---|---|---|---|---|
| [herdrdev/herdr](https://github.com/herdrdev/herdr) | `fc0f99a5c54e` · 2026-12-05 · Apache-2.0 | Released 0.9.5; installed version = upstream (PROVEN) | 25 agent kinds incl. claude, codex | `Cargo.toml` (0.9.5); `src/detect/manifests/{claude,codex}.toml`; `src/cli/agent.rs` (prompt/wait); `src/app/api/worktrees.rs`; `skills/herdr/SKILL.md` |
| [obra/superpowers](https://github.com/obra/superpowers) | `522986dabe61` · 2026-12-11 · MIT | v7.1.0, active | Claude Code, Codex, and 12 more (`.claude-plugin/`, `.codex-plugin/`; the Codex manifest declares skills and `"hooks": {}` at `plugin.json:23–24`; runtime parity untested) | `skills/*/SKILL.md` (15 skills); `hooks/session-start`; `skills/subagent-driven-development/scripts/sdd-workspace` (plan-scoped ledger); `skills/subagent-driven-development/references/resuming.md`; `tests/explicit-skill-requests/run-test.sh` |
| [aimpact-inc/repo-harness](https://github.com/aimpact-inc/repo-harness) | `a39d0755a256` · 2026-12-14 · MIT | v0.43.0, very active, ~2.7k files | Claude, Codex, Antigravity, Pi | Requires Bun ≥1.4, herdr-core `hc`, and `herdr-app` (**none installed; incompatible with our `herdr` CLI**). `assets/reference-configs/herdr-notify.md` (peer-collaboration rules); `src/core/review/acceptance-receipt.ts` (review bound to author, goal, disposition, model family) |
| [openai/symphony](https://github.com/openai/symphony) | `be10a1b79df7` · 2026-09-15 · Apache-2.0 | "Engineering preview" (EXPERIMENTAL) | Codex app-server | `SPEC.md` §5 (repo-owned `WORKFLOW.md`), §9.5 (workspace safety invariants); `elixir/WORKFLOW.md:3,35` (example uses Linear and `approval_policy: never`); `elixir/lib/symphony_elixir/tracker.ex:14–17` (adapters: Asana, GitHub, GitLab, Jira, Linear) |
| [NVlabs/ENPIRE](https://github.com/NVlabs/ENPIRE) | `99ee90acf65b` · 2026-09-09 · Apache-2.0 + third-party notices | v0.1.0 research release | Claude (`.claude/skills/enpire/`), AGENTS.md readers | `enpire/policy/autoresearch_instruction.md` (research contract); `AGENTS.md` rules 1–8; `enpire/env/forge/{loop,artifacts,security}.py`; `enpire/env/docs/source_provenance.yaml`; `tests/enpire/test_security_scan.py` |
| [karpathy/autoresearch](https://github.com/karpathy/autoresearch) | `228791fb499a` · 2026-03-25 · MIT (README only, no LICENSE file) | Minimal demo | Any coding agent | `program.md` (editable surface, frozen `prepare.py`/`evaluate_bpb`, 5-min budget, `results.tsv`, keep/discard/crash, "NEVER STOP") |
| [codegrande/openresearch](https://github.com/codegrande/openresearch) (alphaXiv OpenResearch) | `69768ff1b053` · 2026-09-17 · MIT | Product (Rust CLI, local SQLite, dashboard, telemetry opt-out, optional cloud) | Claude, Codex, OpenCode, Cursor | `SKILL.md` (four cardinal rules); `agent-skills/orx-evidence/SKILL.md`; `agent-skills/orx-experiment-tree/`; `src/commands/install_skills.rs` |
| [SakanaAI/AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2) | `e248f3b4cc49` · 2026-12-09 · AI Scientist Source Code License 1.0 (RAIL-derived; §3.2.e requires disclosure of machine-generated manuscripts) | Research code; README:26 requires a controlled sandbox, giving a Docker container as an example (it executes LLM-written code) | Own LLM pipeline | `ai_scientist/treesearch/*` (best-first tree search, staged), `bfts_config.yaml`, `ai_scientist/perform_llm_review.py` |
| [arXiv 2603.27416](https://arxiv.org/abs/2603.27416) | v1 2026-03-28 · paper | Case study, **no code** | — | 70+ Isaac Lab quadruped experiments in 14 waves under human direction; PhysX hangs tied to terrain; best result "reproduced 5× on different GPUs". Outcomes UNSUPPORTED: different GPUs ≠ independent seeds, and there is no matched-seed uncertainty. |

### 1.2 Discovered references
| Reference | Commit · date · license | Class | Key evidence |
|---|---|---|---|
| [isaac-sim/IsaacLab](https://github.com/isaac-sim/IsaacLab) skills (main, sparse) | `0d045b5406a5` · 2026-12-14 · BSD-3 | 24 skills; 20 `status: experimental`, 4 stable (PROVEN by front matter) | `skills/{user,developer}/*/SKILL.md` + per-skill `evaluations.md`; targets **3.x** |
| Isaac Lab v2.3.2 (local `~/Repos/IsaacLab`, read-only) | tag `v2.3.2` `37ddf626` · 2026-01-29 · BSD-3 | PROVEN | No agent skills. `scripts/reinforcement_learning/rsl_rl/train.py` L124–143 (seeds), L150–167 (timestamped `log_dir`), L205 (`add_git_repo_to_log`), L213–214 (`params/env.yaml`, `params/agent.yaml`). `source/isaaclab/isaaclab/utils/math.py` L156/169: quaternions **(w, x, y, z)** |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) | `157fc7be3a4b` · 2026-12-14 · MIT (per-skill metadata varies) | Skill text PROVEN; helper scripts EXPERIMENTAL (not run) | `skills/sympy` (SymPy 1.14.0; "Solve and Verify"), `skills/hypothesis-generation/scripts/*` (stdlib validators), `experimental-design`, `statistical-analysis`, `statistical-power`, `peer-review`, `pufferlib`; `scan_skills.py` (content hashes) |
| [parcadei/continuous-claude-v3](https://github.com/parcadei/continuous-claude-v3) | `d07ff4b06b62` · 2026-01-26 · MIT | EXPERIMENTAL, last commit 11 months ago; 108 top-level skill directories with SKILL.md (Codex count) | `.claude/skills/math*` → `opc/scripts/cc_math/{sympy_compute,z3_solve,math_scratchpad}.py`; `.claude/hooks/auto-handoff-stop.py` (Stop hook, fails open) |
| [google-deepmind/mujoco_playground](https://github.com/google-deepmind/mujoco_playground) | `f94196458d65` · 2026-12-14 · Apache-2.0 | PROVEN (md only, sparse) | `AGENTS.md` (uv, absl, `MUJOCO_GL=osmesa`, focused pytest); `mujoco_playground/tasks/agentic/tabletop_v0/AGENT_PROMPT.md` (agent-as-policy; not harness material) |
| Skills CLI ([vercel-labs/skills](https://github.com/vercel-labs/skills)) | installed; lock `~/.agents/.skill-lock.json` | PROVEN on host | Installs to `~/.agents/skills/` (read by Codex) with `~/.claude/skills/*` symlinks; lock records source, commit, folder hash |
| [ai-boost/awesome-harness-engineering](https://github.com/ai-boost/awesome-harness-engineering) | `d502c4e5cd77` · CC0-1.0 | Index | Eval candidates: Inspect AI, Terminal-Bench, EvalShift |
| [google-research/rliable](https://github.com/google-research/rliable) | `3ccd9f4` · 2024-08-12 · Apache-2.0 | PROVEN library (web); stale, so check pins | `rliable/library.py` StratifiedBootstrap, IQM: RL aggregate metrics with CIs |
| [python-control](https://github.com/python-control/python-control) | `a775479` · 2026-08-14 · BSD-3 | PROVEN library (web) | `control/mateqn.py` `lyap`, `dlyap`: independent numerical oracle |
| [Z3](https://github.com/Z3Prover/z3) (MIT), [mathlib4/Lean](https://github.com/leanprover-community/mathlib4) (Apache-2.0) | web | PROVEN tools; no robotics/control skill found | Defer until a bounded property or theorem has an owner |
| [MLflow](https://github.com/mlflow/mlflow), [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai) | web | PROVEN tools | Defer: a file index and fixture tests suffice for now |
| [DLR-RM/rl-baselines3-zoo](https://github.com/DLR-RM/rl-baselines3-zoo) | `22e3ff2` · MIT | PROVEN | Per-environment named hyperparameter YAML (pattern only) |

Within the inspected sources and searches, discovery found **no** open-source harness that combines coding agents with robotics/RL research contracts and mathematical verification. ENPIRE (contract) and Isaac Lab (domain skills) come closest. Research-methodology skills are therefore the main DEVELOP area. Searches did not verify AgenticRoboRL, HARBOR, or EmbodiedSWE as having code (UNSUPPORTED, not used).

## 2. Findings by capability
The verdict for each capability, with the component it applies to, is in `COMPONENT_MATRIX.md`. This section records the evidence and reasoning.

- **C1 Context.**
  - Isaac Lab uses a lean root `AGENTS.md` plus task-scoped skills (PROVEN, `IsaacLab-upstream/AGENTS.md`, `skills/`). MuJoCo Playground has a root `AGENTS.md` but no skills in the inspected sparse checkout (PROVEN for those files only).
  - ENPIRE pins source provenance (PROVEN).
  - Existing research repos already carry project context (`~/Repos/AISL-RL/CLAUDE.md`, 62 lines, Korean). The harness must *add* a short section, never overwrite.
- **C2 Skills.**
  - Agent Skills (`SKILL.md` + front matter) is the common format for Claude Code and Codex (PROVEN on host: `~/.agents/skills` ↔ `~/.claude/skills` symlinks).
  - Superpowers ships both plugin manifests.
  - Isaac Lab skills target 3.x. 2.3.2 uses WXYZ quaternions while upstream skills say XYZW (PROVEN conflict), so **API-level upstream skills are unsafe on 2.3.2**.
- **C3 Planning.**
  - Superpowers brainstorming → writing-plans (design approval, bite-sized tasks) (PROVEN).
  - Symphony's repo-owned `WORKFLOW.md` and ENPIRE's contract show that planning and contract should be repo-owned files.
- **C4 Cross-model orchestration.**
  - Herdr `agent prompt --wait` / `wait` / `read` (PROVEN, used in this session).
  - repo-harness `rh` and Symphony each add a second scheduler, which duplicates ownership.
  - Codex cannot call Herdr from its sandbox (PROVEN: `PermissionDenied`; the exact kernel mechanism is not traced), so the return path is files.
- **C5 Math verification.**
  - Generic: K-Dense `sympy` (exact algebra, assumptions, solve-and-verify) and continuous-claude routing (SymPy → Z3 → Lean, EXPERIMENTAL).
  - No control-theory or Lyapunov skill was found in the inspected sources and searches. Domain checks must be developed: FD vs autograd Jacobians, `dlyap` residuals, frames, units, sample time, termination-vs-truncation bootstrapping, MARL critic leakage.
- **C6 TDD.**
  - Superpowers test-driven-development (PROVEN).
  - ENPIRE requires characterization tests before refactors, hardware-free imports, and a `hardware` marker (PROVEN).
- **C7 Debugging.**
  - Superpowers systematic-debugging (PROVEN).
  - Isaac Lab debug-rl-training: one variable per run, reward ≠ task metric, checkpoint by task metric (EXPERIMENTAL, version-independent methodology).
  - The arXiv case study shows simulator hangs need a separate class.
- **C8 Review.**
  - Superpowers reviewers are subagents of the dispatching session. The prompts select a model and forbid recursive second opinions (`task-reviewer-prompt.md` L13–14, L58), but nothing guarantees a different model family.
  - repo-harness grants `different-family` only when every known author family differs from a known reviewer family; anything else is `same-family` or `unknown` (`src/core/review/acceptance-receipt.ts:99–107`, PROVEN).
  - So cross-model review is a gap to fill with Herdr plus the channel.
- **C9 Worktrees.**
  - `herdr worktree create|open|remove` and Superpowers using-git-worktrees (PROVEN).
  - Codex's sandbox writes only inside its cwd and `/tmp` (PROVEN, T004), so one worktree per writer gives natural isolation of repository writes.
- **C10 Guardrails.**
  - Codex OS sandbox (bwrap + AppArmor profile; PROVEN, see `SETUP.md`) and Claude Code permission settings.
  - Superpowers SessionStart hook; continuous-claude Stop hook; Symphony `approval_policy: never` (an anti-pattern for us).
  - ENPIRE redaction (`security.py:19–32`, key-based only: free-text secrets and video are not covered) and path-escape guard (`artifacts.py:33–49`).
- **C11 Recovery.**
  - Herdr session restore (documented); Superpowers SDD plan-scoped ledger and resume rules (PROVEN); Symphony's recovery from filesystem and tracker without a DB.
  - The file channel already survived as a record of T000–T002.
- **C12 Research contracts.**
  - ENPIRE `autoresearch_instruction.md` (frozen env, reset, verifier, safety, seeds, artifact schema; required loop; experiment record).
  - autoresearch `program.md` (editable surface vs frozen evaluator).
  - OpenResearch cardinal rules (frozen answered nodes, identical run command and environment, vary code not knobs).
  - K-Dense hypothesis-generation (discriminating predictions, falsification controls).
  - All PROVEN as instruction text. Enforcement in code was not found. OpenResearch's frozen-node rule may be enforced by its local store, but no enforcing code was located in `refs/openresearch/src` (UNSUPPORTED).
- **C13 Execution and reproducibility.**
  - Isaac Lab 2.3.2 native run dir plus params dumps plus git state (PROVEN).
    - Caveats (Codex T002): distributed seeds add local rank (L124–143); `log_dir` has one-second resolution, so concurrent launches can collide, and a unique `--run_name` suffix is needed (L145–156); DirectMARLEnv is converted to single-agent (L169–174); `add_git_repo_to_log` registers only the training-script repo (L205).
    - So the run dir alone is not proof of success or full provenance, and a pre-launch attempt manifest is required (D-005).
  - autoresearch fixed time budget and commit per experiment.
  - arXiv case: hung-run detection, multi-GPU reproduction.
- **C14 Scientific evaluation.**
  - rliable (IQM, bootstrap CIs); K-Dense statistical-analysis and statistical-power; peer-review `audit_statistics_reproducibility.py`.
  - AI-Scientist LLM review is EXPERIMENTAL and not a substitute for paired statistics.
- **C15 Artifacts and memory.**
  - ENPIRE `ArtifactStore` (`result.json`, `events.jsonl`, redaction); autoresearch `results.tsv`; orx-evidence ("the run must print its own evidence; truncated output is not evidence of absence").
- **C16 Human approval.**
  - ENPIRE motion opt-in and approved trial budgets; repo-harness distinguishes waiver from pass.
  - Superpowers SDD "rulings, not stalls" (`SKILL.md:17–31`, four stop conditions) and autoresearch "NEVER STOP" **conflict** with research gates. A reversible local edit to a metric or seed list meets none of SDD's stops.
  - `using-superpowers/SKILL.md:65` gives AGENTS.md and CLAUDE.md precedence over skills, so a project-level gate rule has textual support. We still don't rely on it alone (D-003).
- **C17 Harness evaluation.**
  - Superpowers `tests/explicit-skill-requests`, Isaac Lab per-skill `evaluations.md`, K-Dense content hashes, Inspect AI (defer).
  - Codex's fixture set (forged DONE, stale digest, restart without duplicate launch, quaternion trap, vanished failed seed) defines our first eval.

## 3. Isaac Lab version separation (R-D10)
Constraint: stay on v2.3.2. The grouping is Codex's (T001 Q1), accepted by the lead.

| Group | Upstream skill directories | Use on 2.3.2 |
|---|---|---|
| Developer methods | issue-audit, issue-backlog-triage, test-audit, coding-style, pr-workflow | Extract evidence and test-quality practice only |
| Upstream maintenance | changelog-fragments, isaaclab-updating-environment-docs | Skip |
| Portable research methodology | debug-rl-training, plan-manipulation-tasks, diagnose-joint-poses | Extract into version-independent harness guidance; validate scene queries and log layout locally |
| Mixed concept and API | domain-randomization-events, convert-direct-to-manager, create-environments, use-sensors-actuators, train-rl-agents, train-multi-gpu, setup-troubleshooting, install-isaac-lab | Keep the questions; **rewrite every command, import, and config from 2.3.2 source** in a project adapter; installation disabled |
| 3.x or migration only | select-backends, use-presets, prepare-assets-for-newton, isaaclab-transferring-policies-sim-to-sim, migrate-2x-to-3x, migrate-from-isaac-gym | Excluded from discovery |

Rule: shared skills hold **methodology only**. API instructions live in a per-project adapter `isaaclab-2.3.2`, derived from the local tag's source. A version guard blocks launch on mismatch.

## 4. File channel: persistent component or workaround? (R-Doc5)
Both agents concluded independently: **persistent**, with a replaceable transport.
- The file contract is the durable, model-agnostic, sandbox-agnostic record of delegated work and supports traceability and recovery.
- Herdr remains the wake-up and lifecycle signal.
- If a future Codex or Herdr version allows safe direct messaging, only the wake-up path changes; the files stay as the evidence.

Hardening scope is settled in DECISIONS (D-002) and ARCHITECTURE §6.

## 5. Disagreements and resolutions
See `docs/study/claude-on-codex.md`, `docs/study/codex-on-claude.md`, and `DECISIONS.md` D-001…D-010.

## 6. Unresolved questions and compatibility issues
1. Isaac Sim, RSL-RL, driver, and CUDA versions matching Isaac Lab 2.3.2 in the researcher's env: not captured yet (needed by the version guard).
2. Superpowers Codex plugin install path and hook behavior under codex-cli 0.177.4: untested.
3. Whether SDD's autonomy rules respect project-level stop conditions: needs an eval fixture.
4. Codex's sandbox blocks shell network. Package installs and clones go through the lead or a human.
5. MuJoCo projects: no official agent skills were found in the inspected sources; conventions come from each project's AGENTS.md.
6. Hardware and sim-to-real gating beyond "human approval + no robot commands": needs the researcher's lab procedure.
7. The AI-Scientist license propagates use restrictions to derivatives, so its code is excluded.
