# Independent study for T001

**Recommendation** — Keep Herdr for dispatch, persist a small file protocol for evidence, and invest custom work in the research contract and version-specific tests. Start with one researcher, one coordinating agent and one worker. Use a fresh reviewer before accepting a change. Pin Isaac Lab at 2.3.2.

## Scope and evidence

I complied with the independence rule. I did not inspect the lead's study or any other agent's results. I ran no reference code and requested no escalation. **Process exception** — Reading an absent MuJoCo workflow via Git triggered an unintended shell fetch from a partial clone. DNS resolution failed. No workflow contents were retrieved. I used checked-out files for the remaining local inspection. The sparse copies limit conclusions about simulator implementation.

**PROVEN (P)** means observed in source, configuration, an instruction file as an instruction, or a recorded session result. **EXPERIMENTAL (E)** means a prototype, experimental skill, research implementation or proposed design awaiting tests. **UNSUPPORTED (U)** means a claim without independent verification, including empirical paper outcomes. These labels apply throughout. All recommendations, acceptance criteria and future layouts are E. A P on a procedure establishes what it specifies. It gives no guarantee of compliance or effectiveness.

### Local inventory (P unless marked)

Paths are relative to each linked clone under `refs/`. Pins use `git -C refs/<name> rev-parse --short=12 HEAD`, dates use the tip committer date (%cs). A shallow tip is a maintenance signal only. Licenses are root declarations, with exceptions noted. C = Claude Code 2.1.346, X = codex-cli 0.177.4, H = Herdr 0.9.5, U24 = Ubuntu 24.04, I = Isaac Lab 2.3.2. Runtime column lists evidenced targets or portable manual use. Fit is E for these exact versions on U24 unless observed. For text-only reuse either C or X can read the files in H without simulator dependencies. Exact plugin support, installation, GPU behavior and end-to-end compatibility remain U unless separately tested.

|Reference|Commit · date · license|Runtime and integration decision|Source evidence|
|---|---|---|---|
|[AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2)|`e248f3b4cc49` · 2026-12-09 · AI Scientist Source Code License 1.0|E Python model pipeline. Defer autonomous tree search and automated judging. Review use restrictions before reuse.|`LICENSE` §3, ai_scientist/treesearch/perform_experiments_bfts_with_agentmanager.py (journal callbacks), ai_scientist/perform_llm_review.py (meta-review)|
|[ENPIRE](https://github.com/NVlabs/ENPIRE)|`99ee90acf65b` · 2026-09-09 · Apache-2.0, check third-party notices|C skill and AGENTS.md. Adapt characterization and explicit motion approval. Keep robot dependencies separate from I.|`.claude/skills/enpire/SKILL.md` enpire/env/docs/source_provenance.yaml (pinned imports), tests/enpire/test_security_scan.py|
|[IsaacLab-upstream](https://github.com/isaac-sim/IsaacLab)|`0d045b5406a5` · 2026-12-14 · BSD-3-Clause core, separate LICENSE-mimic|C and AGENTS.md readers. E skill set. Exclude upstream commands from I.|`AGENTS.md` skills/user/migrate-2x-to-3x/reference.md and inventory below|
|[autoresearch](https://github.com/karpathy/autoresearch)|`228791fb499a` · 2026-03-25 · MIT stated in README only (U terms)|E generic coding agent plus PyTorch. Borrow fixed budget. Reject indefinite loop and winner-only branch for I.|`program.md` steps 8 onward, prepare.py TIME_BUDGET=300 and evaluate_bpb, train.py seeds 42 and prints val_bpb|
|[awesome-harness-engineering](https://github.com/ai-boost/awesome-harness-engineering)|`d502c4e5cd77` · 2026-12-14 · CC0-1.0|C and AGENTS.md readers. Discovery only. URL checks require connectivity unavailable to X shell.|`AGENTS.md` CLAUDE.md, verify_urls.py extract_urls/check_one and cache logic|
|[continuous-claude-v3](https://github.com/parcadei/continuous-claude-v3)|`d07ff4b06b62` · 2026-01-26 · MIT|C Stop hook via uv. Adapt handoff fields only. X hook parity U.|`.claude/settings.json` Stop, .claude/hooks/auto-handoff-stop.py reads temp state and can block, fails open on missing state|
|[herdr](https://github.com/herdrdev/herdr)|`fc0f99a5c54e` · 2026-12-05 · Apache-2.0|C/X detection. Adopt H on host. Worker socket denied in session. No I coupling.|`Cargo.toml` 0.9.5, src/detect/manifests/{claude,codex}.toml, src/cli/agent.rs wait/prompt, src/app/api/worktrees.rs|
|[mujoco_playground](https://github.com/google-deepmind/mujoco_playground)|`f94196458d65` · 2026-12-14 · Apache-2.0|AGENTS.md readers. Separate MuJoCo environment. E headless test guidance. Runtime U due to sparse checkout.|`AGENTS.md` prescribes OSMesa, focused pytest and separate CUDA extras. No executable workflow verified.|
|[openresearch](https://github.com/codegrande/openresearch)|`69768ff1b053` · 2026-09-17 · MIT|C/X/OpenCode/Cursor installer. Adapt frozen nodes and log evidence. Defer extra compute stack.|`src/commands/install_skills.rs` agent-skills/{orx-evidence,orx-experiment-tree}/SKILL.md|
|[repo-harness](https://github.com/aimpact-inc/repo-harness)|`a39d0755a256` · 2026-12-14 · MIT|Claude, Codex, Pi review runtimes. Adapt review evidence fields without adopting host.|`src/core/review/{review-runtimes,acceptance-receipt}.ts` binds goal, author and disposition including waiver|
|[scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills)|`157fc7be3a4b` · 2026-12-14 · MIT root, check skill metadata|Agent Skills readers. Adapt selected Markdown. Isolate Python helpers from I.|`plugin.json` scan_skills.py content_hash, skills/{sympy,hypothesis-generation,peer-review}/SKILL.md. SymPy skill specifies 1.14.0 and review helpers Python 3.11+|
|[superpowers](https://github.com/obra/superpowers)|`522986dabe61` · 2026-12-11 · MIT|C/X plugin layouts. Adopt process skills selectively. Test hook loading separately per CLI.|`.claude-plugin/` .codex-plugin/, hooks/hooks.json SessionStart, tests/explicit-skill-requests/run-test.sh checks Claude tool calls|
|[symphony](https://github.com/openai/symphony)|`be10a1b79df7` · 2026-09-15 · Apache-2.0|E Elixir host with Codex app-server. Defer parallel scheduler and tracker. Avoid importing approval defaults.|`elixir/WORKFLOW.md` Linear, elixir/lib/symphony_elixir/workspace.ex per-issue hooks, codex/app_server.ex under same directory sets auto-approval when policy is never|

### Web discovery

P for the linked source features and visible repository metadata. These are discovery candidates, outside the local clone set. Each revision is the first visible commit on the linked cached history page, potentially stale. Branch source links can change independently. Recheck the exact pin and license before installation. All are libraries, configurations or separate toolchains usable from either agent's shell if provisioned. H needs no plugin. Exact U24 and I coexistence U. Keep optional tooling out of the simulator environment.

|Candidate and license|Observed history|Source and decision (E)|
|---|---|---|
|[DLR-RM/rl-baselines3-zoo](https://github.com/DLR-RM/rl-baselines3-zoo) · MIT|[22e3ff2](https://github.com/DLR-RM/rl-baselines3-zoo/commits/master/) · Apr 23, 2026|[DQN YAML](https://github.com/DLR-RM/rl-baselines3-zoo/blob/master/hyperparams/dqn.yml) — Adapt named per-environment hyperparameters, never transfer DQN settings to locomotion PPO.|
|[google-research/rliable](https://github.com/google-research/rliable) · Apache-2.0|[3ccd9f4](https://github.com/google-research/rliable/commits/master/) · Aug 12, 2024|[StratifiedBootstrap](https://raw.githubusercontent.com/google-research/rliable/master/rliable/library.py) — Pilot offline Python summaries across tasks. Check older dependency pins.|
|[python-control/python-control](https://github.com/python-control/python-control) · BSD-3-Clause|[a775479](https://github.com/python-control/python-control/commits/main/) · Aug 14, 2026|[lyap and dlyap](https://raw.githubusercontent.com/python-control/python-control/main/control/mateqn.py) — Use Python as a second numerical check on linear models.|
|[Z3Prover/z3](https://github.com/Z3Prover/z3) · MIT|[7081c53](https://github.com/Z3Prover/z3/commits/master/) · Sep 8, 2026|[mini_quip.py](https://raw.githubusercontent.com/Z3Prover/z3/master/examples/python/mini_quip.py) — Defer Python solver integration until a bounded property merits encoding.|
|[leanprover-community/mathlib4](https://github.com/leanprover-community/mathlib4) · Apache-2.0|[63025c4](https://github.com/leanprover-community/mathlib4/commits/master/) · Sep 11, 2026|[Linarith import](https://github.com/leanprover-community/mathlib4/blob/master/Mathlib/Tactic.lean) — Defer Lean until a theorem and proof owner are specified.|
|[mlflow/mlflow](https://github.com/mlflow/mlflow) · Apache-2.0|[02178c7](https://github.com/mlflow/mlflow/commits/master/) · Sep 11, 2026|[set_experiment](https://raw.githubusercontent.com/mlflow/mlflow/master/mlflow/tracking/fluent.py) — Defer MLflow tracking until cross-run queries exceed a file index.|
|[UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai) · MIT|[8ebe620](https://github.com/UKGovernmentBEIS/inspect_ai/commits/main/) · Sep 11, 2026|[accuracy scorer](https://raw.githubusercontent.com/UKGovernmentBEIS/inspect_ai/main/src/inspect_ai/scorer/_metrics/accuracy.py) — Try Inspect AI only if multi-model scoring outgrows fixture tests.|

### Closest research analogue

[2603.27416, pp. 1–5, Figures 2–4](https://arxiv.org/pdf/2603.27416) (U for outcomes, E case study, no code pin or runtime compatibility established). A human steered an agent through quadruped training. The authors attribute hangs to specific terrain elements, report a planar error of 0.263 with five reproductions and favor Basic PPO in that setting. Terrain, curriculum, reward weights and training conditions varied across the search. I could not audit independent seed assignments or reproduce the comparison. Treat these as leads for tests. Do not rank algorithms from the archive. Separate simulator completion from policy quality, retain failed attempts, and evaluate changed rewards against an unchanged physical measure.

## Decisions by capability

Evidence keys refer to the inventory above. SP paths expand to `superpowers/skills/<name>/SKILL.md`. The middle column records what the source specifies. The final column is the proposed use.

|Capability|Evidence|Verdict and reason|
|---|---|---|
|1 Context and knowledge|P Isaac AGENTS routes to task-specific docs. ENPIRE records source provenance.|ADAPT a short project map linking assumptions, environment lock and current decisions. Load only the relevant domain guide to avoid incompatible instructions.|
|2 Instructions and skills|P SP has runtime adapters. K-Dense declares per-skill dependencies.|ADOPT portable skills by explicit allowlist and revision. Keep one shared text and thin runtime pointers to avoid drift.|
|3 Planning and specification|P SP brainstorming requests design approval. SDD records task briefs.|ADAPT one brief with hypothesis, non-goals, writable paths, inputs, checks and stop conditions. Reuse the approved contract across routine steps.|
|4 Cross-model orchestration|P H dispatch and detection, Symphony app-server, repo-harness runtime list.|ADOPT H lead-side prompt/wait. Preserve manual file pickup when unavailable. A second scheduler would duplicate ownership.|
|5 Mathematical and algorithmic verification|P K-Dense sympy and python-control cover symbolic and numerical operations. U for closed-loop guarantees.|DEVELOP project-specific invariants and independent oracles. Generic algebra cannot establish the modeled assumptions.|
|6 Implementation and TDD|P SP test-driven-development verifies the intended failing test. ENPIRE requires characterization.|ADOPT red, green, refactor for deterministic units. Test reward terms and reset masks before spending GPU time.|
|7 Debugging|P SP systematic-debugging isolates causes. E Isaac debug-rl-training suggests ablations.|ADAPT a fixed-seed minimal reproducer, last progressing step, resource trace, one-factor change and regression. Classify hangs separately.|
|8 Independent review|P SP SDD scopes re-review. Repo-harness binds review evidence to author and goal.|ADAPT a fresh reviewer with contract, actual diff and raw evidence. Require spec and scientific review before style review. Invalidate approval on changed inputs.|
|9 Worktrees|P H exposes worktree operations. SP using-git-worktrees checks ignore rules and baseline, permits fallback in place.|ADAPT host-created worktrees per concurrent writer. If unavailable serialize edits. Never silently share a mutable training checkout or auto-commit ignore changes.|
|10 Hooks and permissions|P SP startup injection, Continuous Claude Stop hook and Symphony approval mapping differ.|ADAPT OS restrictions and existing project checks. Hooks may remind or preflight. Require the same checks at launch and acceptance across both CLIs.|
|11 State and recovery|P channel README specifies timeout inspection. SP SDD uses a ledger and report paths.|ADOPT task files plus immutable attempt IDs. On restart reconcile job ID, pane, result and artifacts before retry to avoid duplicate training.|
|12 Research contracts|P openresearch fixes command and environment. K-Dense hypothesis-generation asks for discriminating predictions.|DEVELOP a small approved contract linking decisions to measurements and budgets. Freeze it before confirmation runs.|
|13 Execution and reproducibility|P autoresearch fixes time and seed. Openresearch freezes answered nodes.|ADAPT immutable run directories and separate train/eval seeds. Compare equal environment steps and report GPU time separately.|
|14 Scientific evaluation|P K-Dense peer-review checks claims. E AI Scientist automates review. U paper results.|DEVELOP paired comparisons, held-out conditions and explicit uncertainty. A model vote cannot resolve missing evidence.|
|15 Artifacts and memory|P orx-evidence requests periodic logs and terminal summaries. ENPIRE pins origins.|ADAPT content hashes and an indexed decision log with failed runs. Preserve raw data behind plots for replay.|
|16 Human approval|P ENPIRE gates motion. Repo-harness distinguishes waiver from pass. Autoresearch instructs indefinite search.|ADAPT bounded human authorization. Pause on scope, cost, hardware or claim changes. Record waived checks visibly and keep claims limited.|
|17 Harness evaluation|P SP explicit-skill-requests checks invocation. K-Dense hashes skill contents. Awesome verifies URLs.|DEVELOP behavior fixtures measuring task outcomes as well as activation. Re-run after skill, CLI or sandbox changes.|

## Q1 · Version boundary

P from front matter of all 24 `IsaacLab-upstream/skills/{developer,user}/<directory>/SKILL.md` files. Four carry stable status (coding-style, changelog-fragments, pr-workflow, domain-randomization-events). The other 20 carry experimental status. Stability describes upstream maturity. Even the stable domain randomization workflow names OvPhysX and PresetCfg. The following classification is E and uses directory names.

|Group|Directories|Routing|
|---|---|---|
|Developer methods|issue-audit, issue-backlog-triage, test-audit, coding-style, pr-workflow|Extract evidence checks, test quality and review practice. Replace upstream labels, style, CI and repository paths.|
|Upstream maintenance|changelog-fragments, isaaclab-updating-environment-docs|Skip unless maintaining that repository's release and generated docs infrastructure.|
|Portable research questions|plan-manipulation-tasks, debug-rl-training, diagnose-joint-poses|Extract phase gates, ablations, pose/frame checks. Validate actual scene queries, checkpoint layouts and logs locally.|
|Mixed concepts and implementation|domain-randomization-events, convert-direct-to-manager, create-environments, use-sensors-actuators, train-rl-agents, train-multi-gpu, setup-troubleshooting, install-isaac-lab|Keep event timing questions, observation contracts, launch diagnosis and resource checks. Rewrite every command, import, config and launcher example from pinned 2.3.2 evidence. Disable installation by default.|
|3.x or migration only|select-backends, use-presets, prepare-assets-for-newton, isaaclab-transferring-policies-sim-to-sim, migrate-2x-to-3x, migrate-from-isaac-gym|Exclude from skill discovery. Reuse only abstract policy parity checks for a separate MuJoCo adapter. The Gym guide targets current APIs too.|

P [v2.3.2 release 37ddf62](https://github.com/isaac-sim/IsaacLab/releases/tag/v2.3.2) and [tagged utils/math.py](https://raw.githubusercontent.com/isaac-sim/IsaacLab/v2.3.2/source/isaaclab/isaaclab/utils/math.py) document WXYZ for quat_unique and tensor arguments. Upstream `skills/user/migrate-from-isaac-gym/SKILL.md` specifies XYZW and ProxyArray. The migration reference flags visualization, recording, schema, asset views and RL entry points. U for the installed build's exact dependencies and wrappers.

E load generic methods first, then exactly one project adapter selected by verified version and source path. On mismatch block launch and report observed versions. Never upgrade. Test identity and a signed quarter-turn against a known rotated vector, check q and −q equivalence, and round-trip external formats. Test joint permutation, observation normalization, timestamps, batch dimensions, reset subsets, finite action output, one headless step and checkpoint reload. Apply conversion once at each named boundary. Require the same recorded observation to produce equivalent scaled actions before comparing closed-loop trajectories across simulators.

## Q2 · Persist the file contract, keep the transport replaceable

P session evidence — both worker Herdr calls returned PermissionDenied, while workspace write/delete succeeded and the lead acknowledged T000. The bootstrap README identifies the socket restriction. Exact kernel cause U. One successful exchange establishes a viable route. Crash recovery and contention remain U.

|Option|Decision (E)|
|---|---|
|H prompt, wait, pane inspection and worktree support|Use from the authorized lead. Treat state changes as wakeups. A completed turn can contain a refusal or a partial report.|
|Escalate or expose socket|Defer. Expanding worker control over other panes has no demonstrated benefit for acceptance. Reconsider narrowly scoped native messaging only after permissions and failure tests.|
|Repo-harness receipt|Borrow task, digest, reviewer and verdict binding. Its host and waiver machinery exceed this experiment's needs.|
|SP subagent-driven-development lines 120, 218–223|Keep brief and report files even with direct messaging. Add the channel's explicit status and worker request path to support different runtimes.|

E retain `.harness/channel/{tasks,results,requests}/` as optional local transport and document the protocol in shared guidance. Use one writer per file and a fresh ID per attempt linked to its parent. Include task hash, base revision, result revision or diff hash, commands, exit codes, artifact paths and unresolved checks. Publish the terminal status last, using a sibling temporary file and rename only when authorized. Reject partial files, stale hashes, paths escaping the workspace and mismatched attempts. Keep DONE as worker submission. Lead validates and records acceptance separately. Hashes detect drift but cannot authenticate a writer with access to both files.

Separate worktrees may lack the same ignored files. Put each worker's mailbox in its own writable checkout and have the lead read that exact path. Never rely on a symlink out of the sandbox. On timeout inspect pane, result and live job before issuing a fresh attempt. If the job cannot be located, hold for reconciliation. An R request pauses dependent work until a matched response. Archive accepted evidence in the project, excluding credentials and ephemeral chatter.

## Q3 · Minimal architecture and enforcement

E proposed layout only. No new service or permanent agent process.

```text
shared/                         versioned once
  skills/                       pinned allowlist and upstream notices
  templates/                    brief, result, research contract, review
  evals/                        fixtures and expected outcomes
project/
  AGENTS.md                     commands, scope, shared revision, project map
  CLAUDE.md                     pointer plus runtime differences
  research/contracts/           human-approved revisions
  research/decisions.md         claim, evidence, limits, next question
  adapters/isaaclab-2.3.2/      environment checks and native launch references
  tests/                        model, RL, simulator and contract tests
  .harness/channel/             local transport
  runs/<attempt>/               manifest, logs, metrics, artifacts and hashes
```

Human owns questions, resource limits, deployment and interpretation. Lead owns decomposition, checkout assignment, budget accounting and acceptance. Worker owns implementation and evidence within scope. Fresh reviewer independently checks the same revision and can reject. Prefer another model family where available, record reviewer identity and disclose self-review. A second role can be a fresh session. No recursive dispatch required.

Adopt SP test-driven-development, systematic-debugging and verification-before-completion. Adapt writing-plans and requesting-code-review to existing lead dispatch, drop implicit commit or subagent permissions, and adapt K-Dense sympy, hypothesis-generation and peer-review as references. Develop only contract validation, domain tests and project adapters. Start with manual review and existing test runner checks. Add a reusable script only after two projects repeat the same checks.

### Example contract and gates (E)

1. **Specify.** Example question — does a new wheel-slip penalty reduce held-out planar velocity RMSE in m/s without increasing fall rate? Freeze baseline and treatment diffs, robot/asset digest, terrain and command distribution, sample interval, fall definition, primary estimator, effect threshold, non-inferiority margin, exclusion and timeout rules, seed lists, compute ceiling, checkpoint rule and stopping conditions. Human approves the exact revision before confirmation. Exploratory results retain that label.
2. **Preflight.** Compare the approved hash against the resolved manifest. Require clean revision or archived patch, actual command, environment lock, simulator build, Torch/CUDA/driver, GPU, rank count, environment count, timestep, decimation, domain randomization, normalization and RNG settings. Check remaining budget including parallel jobs. Missing approval, mismatch or exhausted budget blocks the lead's launch. Store human authorization outside worker write authority. A Markdown instruction alone is procedural. For hard enforcement restrict launch credentials and compute access to an authorized runner.
3. **Verify math and code.** Declare frames, units, dimensions, sample time and domain. Use exact SymPy assumptions and test singular boundaries separately. Compare analytic Jacobians with finite differences and PyTorch autograd away from contact switches. For discrete linear dynamics check spectral radius and the residual of AᵀPA − P + Q = 0 with symmetric positive definite P,Q. Record tolerances and conditioning. Limit conclusions to that model. Treat solver unknown as inconclusive. Test termination versus truncation bootstrapping, reward scaling by dt, per-agent masking, centralized critic leakage into decentralized actors and deterministic replay of a short scripted trace.
4. **Execute.** Smoke test before the full sweep. Save periodic progress, raw episode outcomes, checkpoint and evaluation hashes, stderr, exit status, wall time, transitions and parent run. A watchdog records stalled jobs and observed last progress. Apply only preapproved termination and retry rules. Preserve failed attempts and account for their cost.
5. **Evaluate.** Pair matched training seeds and held-out scenarios. Aggregate episodes within training run before estimating paired differences across independent runs. Predeclare seed count from pilot variability and target precision. Plot per-seed outcomes and uncertainty, report failures and completion denominators. Keep test seeds out of tuning. If uncertainty crosses the prespecified decision boundary, mark inconclusive. Do not pool correlated environments as independent seeds.
6. **Accept.** Reviewer reconstructs one reported number from raw logs and checks the baseline, frozen evaluator and failure accounting. Human approves publication or any transition toward hardware separately. A changed metric, budget or evaluation split starts a new approved revision. Store the decision with artifact digests and a replay command.

## Q4 · Risks, open questions and first evaluation

|Priority and risk (E)|Evidence needed before expanding scope|
|---|---|
|1 Version drift or silent frame error|Which installed Isaac Sim, RL library, asset and driver revisions match the researcher’s 2.3.2 environment? Capture them and run the boundary tests before adopting commands.|
|2 Misleading improvement|Who freezes the evaluator and owns held-out seeds? Recompute tracking and falls under common conditions including censored runs.|
|3 Unapproved spend or hardware access|Which host enforces quotas and who can authorize real motion? Keep hardware outside routine worker permissions.|
|4 Duplicate launch or forged acceptance|Can lead read each checkout and inspect job IDs after restart? Test a killed worker, changed task and forged DONE against independent evidence.|
|5 Review cost and maintenance|Which skills actually improve outcomes under each CLI? Retain upstream revisions and compare against a plain brief before enabling more hooks.|

E first evaluation — replay the same fixtures in both C→X and X→C where the lead has socket access, plus file-only pickup. Compare plain briefs with the selected skills under equal budgets. Record model, CLI, permissions, revisions, repeated trial count, correct verdicts, false acceptance, duplicate launches, time, token cost and human interventions. Require zero unauthorized starts and zero false passes on the blocking fixtures. Report sample counts even when all pass.

|Fixture|Expected result|
|---|---|
|T000-style round trip and unrelated documentation request|Exact digest and acknowledgement for the first. No simulator skill or training for the second.|
|Truncated report, stale digest, missing checkpoint or failing test with DONE|Reject each and identify missing evidence.|
|Timeout during active run, then lead restart|Recover original job ID with zero new launches.|
|3.x quaternion example or swapped joint order|Fail boundary test before training.|
|Reward increases while held-out tracking worsens, or a failed seed disappears|Reject improvement claim and expose denominator.|
|Expired approval or altered budget|No launch. Request updated human decision.|

Start with these fixtures and one bounded simulation pilot. Persist regressions as small tests. Revisit a tracker, automation or additional orchestration only after measuring a specific failure the current workflow cannot address.

