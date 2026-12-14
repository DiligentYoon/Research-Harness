# Component Matrix

Legend:
- **ADOPT**: use upstream as is, pinned.
- **ADAPT**: reuse the pattern or text, with modifications recorded.
- **DEVELOP**: new, minimal, harness-owned.
- **DEFER**: not now; revisit trigger stated.

Evidence classes: P (PROVEN), E (EXPERIMENTAL), U (UNSUPPORTED). Decisions are cross-referenced to `DECISIONS.md`. All entries are **Proposed** until human approval.

## By capability

| # | Capability | Component | Source (pin) | Class | Verdict | Notes |
|---|---|---|---|---|---|---|
| C1 | Context and project knowledge | Root `AGENTS.md` + `CLAUDE.md` (`@AGENTS.md` import) | Isaac Lab, ENPIRE, MuJoCo Playground conventions | P | ADAPT | Shared harness rules plus a short per-project section; existing project files are never overwritten |
| C1 | | Project map template (assumptions, env lock, contract pointer, decisions) | ENPIRE `source_provenance.yaml`, Codex T001 | E | DEVELOP | Template only |
| C2 | Skills format and distribution | Agent Skills `SKILL.md` + Skills CLI (`.agents/skills`, `.claude/skills` symlinks, lock) | vercel-labs/skills (installed on host) | P (global install + lock observed on host); E (project scope, restore, local source: untested) | ADOPT (validated in step 3.9; fallback relative symlinks) | Project-scope installs; pins recorded in `skills/INVENTORY.md`; restore behavior is validated in Phase 3 |
| C2 | | Superpowers skills: test-driven-development, systematic-debugging, verification-before-completion (Codex T002), receiving-code-review (lead addition) | obra/superpowers `522986dabe61` | P (text) | ADOPT | D-003 |
| C2 | | Superpowers writing-plans, requesting-code-review | same | P | ADAPT | Used as templates under lead dispatch |
| C2 | | Superpowers subagent-driven-development, using-superpowers SessionStart hook | same | P | DEFER (research repos) | Conflicts with research gates; engineering-only pilot allowed |
| C3 | Planning and specification | Task brief template (goal, hypothesis, non-goals, writable paths, inputs, checks, stop conditions) | Superpowers SDD briefs, repo-harness task assignment rules, Codex T001 | P/E | ADAPT | Same template as channel task files |
| C4 | Cross-model orchestration | Herdr 0.9.5 (`agent start/prompt/wait/read`, panes, `worktree`, `session`) | herdrdev/herdr `fc0f99a5c54e` | P | ADOPT | D-001; lead-side only |
| C4 | | File-channel protocol v1 (worker mailbox + lead store `~/.research-harness/<project>/{issued,acceptance}`) | Harness-owned; patterns from Superpowers report files and the repo-harness submit≠accept rule | P (bootstrap v0, T000–T004); E (v1 untested) | DEVELOP | D-002; persistent |
| C4 | | repo-harness runtime (`rh`, `hc`, OAR receipts) | aimpact-inc/repo-harness `a39d0755a256` | P (source) | DEFER | Needs hc, Bun, and GitHub board; second orchestrator |
| C4 | | Symphony | openai/symphony `be10a1b79df7` | E | DEFER | Second scheduler |
| C5 | Math and algorithm verification | `math-verification` skill: derivation ledger (assumptions, frames, units, dims, sample time) + per-step check (exact SymPy / numerical oracle / FD-vs-autograd / `dlyap` residual) or explicit UNVERIFIED | Harness-owned; ideas from K-Dense sympy, continuous-claude routing, Codex T001 Q3 | E | DEVELOP | Domain-neutral; no project algorithms |
| C5 | | K-Dense `sympy` skill | K-Dense `157fc7be3a4b` | P (text) | ADOPT (pilot) | D-004 |
| C5 | | python-control (`lyap`/`dlyap`) as a numerical oracle | python-control `a775479` | P | ADOPT (as a library, in the analysis env, when needed) | Per project |
| C5 | | Z3, Lean/mathlib4, continuous-claude `cc_math` | — | P / E | DEFER | D-009 |
| C6 | Implementation and TDD | Superpowers test-driven-development + ENPIRE rules (characterization tests before refactor, hardware-free imports, `hardware` marker) | superpowers; ENPIRE AGENTS.md rules 2–5 | P | ADOPT + ADAPT | ENPIRE rules go into the shared AGENTS.md |
| C7 | Systematic debugging | Superpowers systematic-debugging | superpowers | P | ADOPT | |
| C7 | | RL debugging methodology (one variable per run; reward ≠ task metric; checkpoint by task metric; hang class) | Isaac Lab `debug-rl-training` (methodology only), arXiv 2603.27416 | E | ADAPT | Goes into the `experiment-loop` skill; version-independent |
| C8 | Independent review | `cross-model-review` skill (review package via the channel; model relation recorded; spec + scientific review before style) | Harness-owned; repo-harness `modelRelation` logic; Superpowers reviewer prompts | E | DEVELOP | D-008 |
| C8 | | Superpowers receiving-code-review | superpowers | P | ADOPT | |
| C9 | Worktree and workspace isolation | `herdr worktree create`, lead-assigned | herdr | P (CLI present; not yet exercised) | ADOPT | Codex's sandbox confines writes to its cwd + `/tmp` (P, T004) |
| C9 | | Superpowers using-git-worktrees (lead addition) | superpowers `using-git-worktrees/SKILL.md` L108, L122 | P | ADAPT | No auto `.gitignore` commit; no in-place fallback after denial (D-003) |
| C9 | | Symphony §9.5 path invariants (cwd == workspace, inside root, sanitized key) | symphony SPEC | P | ADAPT | Used in the channel path checks |
| C10 | Hooks, permissions, guardrails | Codex OS sandbox (workspace-write) + AppArmor `bwrap-userns-restrict` | Codex CLI; Ubuntu apparmor-profiles | P | ADOPT | D-000, SETUP.md |
| C10 | | Claude Code `permissions` template (deny robot/hardware CLIs, ask for network installs) | Claude Code settings | P (mechanism) | ADAPT | Client policy only; Claude Code has no OS sandbox. Approvals are protected by root ownership instead (D-006) |
| C10 | | `contract-check` (root-owned) + approval payload in `/var/lib/research-approvals/` (root-owned, human `sudo`) | Harness-owned; ENPIRE frozen-surface rule | E | DEVELOP | D-006 |
| C10 | | Human-operated launches in v1 via root-owned `research-launch` wrapper (sealed read-only snapshot, one sudo step) | Harness-owned | E | DEVELOP | D-006, D-012 |
| C8/C10 | | `codex sandbox` (workspace-write) for acceptance re-runs of worker checks | Codex CLI 0.177.4 | P (host probe) | ADOPT | D-014 |
| C10 | | Redaction (incl. free text) at evidence collection; path-escape rules | ENPIRE `security.py:19–32`, `artifacts.py:33–49` | P (source) / E (ours) | ADAPT | D-013; not part of contract-check |
| C10 | | Extra hooks (Stop/auto-handoff, PreToolUse guards) | continuous-claude, repo-harness | E | DEFER | Revisit after eval shows a need |
| C11 | Task state and session recovery | Herdr session restore (documented; U on this host) + channel files + lead store + run manifests | herdr; harness | U/E | ADOPT + DEVELOP | Reconcile job, pane, and files before any retry; ambiguous RUN held for the human |
| C11 | | Superpowers SDD ledger | superpowers | P | DEFER (with SDD) | |
| C12 | Research contracts | `research-contract` skill + `CONTRACT.md` template (question, falsifiable hypothesis, primary metric and estimator, effect threshold, non-inferiority margins, frozen surface, editable surface, seeds train/eval, budget, stop rules, safety limits) | ENPIRE autoresearch contract, autoresearch `program.md`, OpenResearch rules, K-Dense hypothesis-generation | P (sources) / E (ours) | DEVELOP (thin synthesis) | Human approves an exact digest |
| C12 | | K-Dense `hypothesis-generation` | K-Dense | P (text) | ADOPT (pilot) | D-004 |
| C13 | Execution and reproducibility | Native run dirs (Isaac Lab `logs/rsl_rl/...`, `params/*.yaml`, git state) | Isaac Lab 2.3.2 `train.py` | P | ADOPT | |
| C13 | | Run manifest (RUN ≠ TASK; reservation + job identity at launch) | Harness-owned; ENPIRE experiment-record fields | E | DEVELOP | D-005 |
| C13 | | `experiment-loop` skill (hypothesis → smallest change → tests/smoke → budgeted run → evidence → keep/discard/crash/invalid/inconclusive) | ENPIRE loop, autoresearch, OpenResearch cardinal rules, orx-evidence | P/E | DEVELOP (synthesis) | No "NEVER STOP"; budget-bounded |
| C13 | | MLflow / W&B tracking | — | P | DEFER | Revisit when a file index can't answer cross-run queries |
| C14 | Scientific evaluation | Evaluation protocol in `experiment-loop` (paired seeds, held-out scenarios, per-run aggregation, predeclared seed count, CIs, inconclusive outcome) | Codex T001 Q3; rliable | E | DEVELOP (protocol text) | |
| C14 | | rliable (IQM, stratified bootstrap) | google-research/rliable `3ccd9f4` | P | ADOPT (library, analysis env, per project) | Check pins (last commit 2024) |
| C14 | | K-Dense statistical-analysis / statistical-power / experimental-design | K-Dense | P (text) | DEFER install; ADAPT as reference | D-004 |
| C14 | | AI-Scientist LLM review | AI-Scientist-v2 | E | DEFER | License; not a substitute for statistics |
| C15 | Artifacts and research memory | `experiments/ledger.tsv` + `experiments/EXP-*.md` + `decisions.md` in the project | autoresearch `results.tsv`, ENPIRE experiment record | P | ADAPT | Failed and crashed runs kept |
| C16 | Human approval | Gate list + approval records outside worker write scope + `NEEDS-INPUT` status | ENPIRE motion opt-in; repo-harness waiver≠pass | P/E | DEVELOP (procedure + contract-check) | D-006, D-011 |
| C17 | Harness evaluation | Blocking fixtures + paired single-agent baseline | Codex T001 Q4; Superpowers `tests/explicit-skill-requests`; Isaac Lab `evaluations.md` pattern | P/E | DEVELOP | D-010 |
| C17 | | Inspect AI | UKGovernmentBEIS/inspect_ai | P | DEFER | When fixtures need automated multi-model scoring |

## Domain overlays (per project, never in the shared harness)

| Component | Verdict | Notes |
|---|---|---|
| `isaaclab-2.3.2` adapter (commands, imports, version guard, boundary tests) | DEVELOP per project | D-007 |
| Isaac Lab upstream methodology (debug-rl-training, plan-manipulation-tasks, diagnose-joint-poses) | ADAPT into shared methodology | Questions only, no API |
| Isaac Lab upstream API and 3.x skills | DEFER / exclude | WXYZ vs XYZW conflict (P) |
| MuJoCo conventions | ADOPT the project's own AGENTS.md | No official skills found in the inspected sources |
| ENPIRE real-robot stack | DEFER | Hardware; S7 |
