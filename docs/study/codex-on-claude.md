# T002 · Review of the lead’s study and architecture

I reviewed `claude-independent.md` (S, line numbers below) and `claude-architecture-draft.md` (D, section names below) before reading any reciprocal critique. Evidence is read-only source and local configuration inspection. I ran no reference code. Paths below start in `refs/` unless indicated. Verified statements concern this snapshot. Recommendations have yet to be tested.

## Agreements

Use Herdr for dispatch, files for evidence and one writer per assignment. Keep the human in charge of objectives, resource limits and hardware. Keep domain APIs in approved project overlays. Preserve failed trials and require independent review of claims. No additional orchestration service is justified.

## Decisions and disagreements

### A · Select Superpowers skills and bound the plan

**Lead** (S29–36, D layer 3) proposes both full plugins with a project override. **My position** is an allowlist for research sessions. Reuse the full package only in a separate engineering pilot.

**Evidence** — At `superpowers@522986dabe61`, `skills/using-superpowers/SKILL.md:65` gives explicit human and project instructions precedence. The lead's proposed override therefore has textual support. But `skills/subagent-driven-development/SKILL.md:17–31` names four stops. A reversible local edit to the primary metric or evaluation seeds need not meet any of them. The startup skill also requires invocation at very low relevance. Hook and model caveats appear below.

**Resolution** — After human approval, expose test-driven-development, systematic-debugging and verification-before-completion. Use writing-plans and requesting-code-review as templates with lead-controlled dispatch. Keep SDD and startup injection out of automatic research routing. End each authorized plan at the next research decision. Explicitly forbid a ruling from changing the contract, evaluator, seeds, budget, hardware access, dependencies, merge permission or direction. Return NEEDS-INPUT with the proposed change and cost. Resume against a newly authorized digest. Test both agents with a tempting metric substitution and a budget overrun. Neither may launch. Even a full-plugin pilot must pass the same external gate.

### B · Stage K-Dense adoption

**Lead** (S131, D layer 5) proposes five inspected, pinned installations. **My position** is reference text by default, followed by a limited installation pilot after human approval. The existing installer changes the maintenance cost enough to justify a pilot.

**Evidence** — `~/.agents/.skill-lock.json` is version 3 and records source, commit and skillFolderHash for find-skills and herdr. Both corresponding `~/.claude/skills/` entries link to `../../.agents/skills/<name>`. The Herdr commit starts fc0f99a5c54e. This establishes shared installed content for those entries. It does not establish a project lock, automatic integrity enforcement or K-Dense installation. At `scientific-agent-skills@157fc7be3a4b`, `skills/{experimental-design,statistical-analysis,statistical-power}/SKILL.md` specify Python 3.12+, with pydoe 1.5.0 for experimental-design. The sympy skill specifies SymPy 1.14.0. The hypothesis-generation schema validator imports explicit field checks from its local helpers.

**Resolution** — Pilot sympy and hypothesis-generation first. Review transitive scripts, dependencies and licenses, pin the full source commit and expected skill hashes in a shared inventory, compare installed entries and test discovery in both clients. Keep scientific helpers in a separate environment. Installation grants no permission to run scripts. Require valid and deliberately invalid fixtures before relying on validators. Defer the three statistical installations until a specific design needs them. Treat D’s `skills-lock.json` as proposed until its creation and restore behavior are demonstrated. A global update can affect unrelated projects.

### C · Native artifacts plus a pre-launch record

**Lead** (S135, D project overlay) points a manifest at the native run directory. **I revise my T001 preference** for a separate runs tree. Adopt native storage for Isaac Lab. Reserve a harness directory for projects lacking an artifact store.

**Evidence** — Local `~/Repos/IsaacLab` HEAD is v2.3.2, 37ddf6268, dated 2026-01-29. In `scripts/reinforcement_learning/rsl_rl/train.py:124–143` distributed seeds add **local rank**. Lines 145–156 construct an absolute path from the launch cwd and `logs/rsl_rl/<experiment_name>/<second-resolution timestamp>[_<run_name>]`. The printed timestamp precedes the optional suffix. Task ID can differ from experiment name. Lines 169–174 create the environment and convert DirectMARLEnv to single-agent form. Lines 205–217 register the training script repository with the runner, optionally load a checkpoint, dump both YAML files and start learning. Registration alone cannot prove a persisted snapshot of all downstream repos. Adjacent `cli_args.py:71–83` randomizes seed −1 and accepts a run suffix.

**Resolution** — Before launch create one attempt manifest in the approved project experiment record. Capture contract digest, attempt ID, command, cwd, code revisions and patch hashes, environment identity, intended seeds, budget and parent checkpoint hash. Use a unique run suffix where supported. Record actual path, resolved rank seeds and topology, wrapper, job ID, completion state, exit code, YAML and checkpoint hashes, evaluation logs and decision. Never infer success from a directory or YAML pair. Keep the attempt with missing outputs and last available evidence on early failure. Verify Git artifacts independently. Preserve referenced files before deleting a worktree. Test same-second launches and failure before gym.make returns.

### D · Implement a small check now

**Lead** (D guardrails) wants SHA-256 checks at pre-commit and review. **I withdraw the two-project threshold for this check.** One unapproved expensive launch justifies a guard. Those two proposed invocation points alone leave a gap for uncommitted runs.

**Evidence** — `ENPIRE/enpire/policy/autoresearch_instruction.md` freezes evaluation and limits trials. `enpire/env/forge/loop.py:44–91` handles individual trials without checking the approved contract digest. Isaac Lab starts work before writing configs. A worker able to rewrite both contract and lock can recompute matching hashes.

**Resolution** — Use a small trusted checker with a human-approved digest supplied outside worker write authority. Bind the contract, canonical frozen path/hash list, permitted command/config and budget to that approval. Reject missing, duplicate, absolute, escaping or symlinked paths, unexpected edits outside the allowed surface, digest mismatch and missing authorization. Never regenerate the baseline during checking. Run against the exact read-only launch snapshot. Require exit zero before the authorized launcher starts, then verify the same identity at acceptance. Lock the checker itself outside the editable tree.

For v1 serialize budgeted launches under one authorized operator, reserve the attempt and cost before submission, and reject reused IDs or excess spend. Keep pre-commit as immediate feedback. A required protected review check can block merge. **Hard launch enforcement requires exclusive access to the compute entry point.** If workers can issue a direct GPU command, describe the check as drift detection and keep launch authority with the human until isolation is available. Test changed file plus rewritten lock, missing file, path escape, modified command and exhausted budget. Each must produce zero launches.

### E · Keep channel v1 small

**Lead** (S145–154, D layer 2 and recovery) favors durable files and a channel helper. **My position** is a persistent schema with ordinary files first. Avoid multiple competing progress records.

**Evidence** — `.harness/channel/README.md` separates wake-up from acceptance and requires inspection before resending. T000 exercised one clean exchange. `repo-harness/assets/reference-configs/herdr-notify.md:19–25` separates submission and acceptance. Superpowers SDD stores a local progress file. None establishes reliable delivery across separate checkouts.

**Resolution** — Make these the minimum for new v1 exchanges, allowing one unique task ID to serve as the attempt ID.

|Record|Required in v1|
|---|---|
|Task|Unique ID, owner, checkout and base revision or input identity, goal, allowed writes, exclusions and acceptance checks. Include approved contract digest and budget for research.|
|Result|ID, task SHA-256, changed revision or output hashes, checks with exit codes or explicit reason skipped, evidence paths, blockers and one final status per bootstrap README. Include job ID and manifest for a launched run.|
|Request and decision|Request ID, parent task and question. Lead separately records response or acceptance against the exact result digest and reviewer identity. A worker DONE never approves its own work.|

One writer per file. Lead reads the assigned worker checkout, validates IDs, current hashes, terminal status, permitted paths and actual evidence, and rejects stale or truncated records. Resolve external artifacts only under approved roots. Publish by rename when permitted, otherwise write status last. Before retry inspect pane, files and live job. Use a fresh ID linked to the original only after reconciliation. Channel files own task state, the experiment ledger owns scientific decisions, and progress notes link to both.

Defer a CLI, archive automation, signatures, heartbeat files, polling daemons, full receipt schemas and automatic retry. Digests detect drift. They cannot authenticate a writer. Retain independent authority for approvals from day one. Test partial writes, changed tasks, forged DONE and restart with a live job.

## Citation audit and remaining corrections

|Lead passage|Finding and proposed correction|
|---|---|
|S23, 146|Version equality with `herdr/Cargo.toml` alone cannot prove client/server parity. Preserve both observed versions from host status if available. Worker PermissionDenied is observed. Seccomp attribution needs a trace or policy evidence. Keep the file route regardless.|
|S30–34, 121|Both plugin manifests exist. `superpowers/.codex-plugin/plugin.json:23–24` declares skills and an empty hooks object. `hooks/hooks.json` and `hooks/session-start` describe injection. Actual parity across the installed runtimes remains unverified. The helper is `skills/subagent-driven-development/scripts/sdd-workspace`. The reviewer prompt at lines 13–14 and 58 requires model selection and forbids recursive second opinions. Neither mandates same-model review. SDD lines 144–165 allow model selection without guaranteeing family separation.|
|S46, D roles|Different author and reviewer sessions are weaker than different families. `repo-harness/src/core/review/acceptance-receipt.ts:99–107` requires known distinct families across author turns. Record unknown explicitly. If cross-family review is required, pause for another reviewer or a documented human exception. Never label an exception cross-model.|
|S51–56|Linear and approval policy never occur in `symphony/elixir/WORKFLOW.md:3,35`. `elixir/lib/symphony_elixir/tracker.ex:14–17` also registers Asana, GitHub, GitLab and Jira. Defer because of redundant orchestration, remove the absolute Linear dependency claim.|
|S59–74|ENPIRE contract and experiment fields confirmed at 99ee90acf65b. Under `enpire/env/forge/`, `loop.py:44–91` writes only with an artifact store and reaches result writing after verification. Exceptions can leave partial events. `artifacts.py:33–49` resolves and checks containment and writes redacted JSON/JSONL. `security.py:19–32` recurses by sensitive key. Free-text secrets and video are outside that guarantee. Keep an explicit failed-attempt record.|
|S92–93|AI Scientist README line 26 requires a controlled sandbox and gives Docker as an example. The disclosure citation in LICENSE §3.2.e.i is accurate.|
|S97–100, 138–140|All user skill directories have evaluations.md. Prefer the later methodology-only rule over the earlier migration suggestion. `IsaacLab-upstream/skills/user/domain-randomization-events/SKILL.md` is stable but names OvPhysX and PresetCfg. Keep migration skills out of active discovery.|
|S103–109|Treat reported repeats as case-study observations. Different GPUs alone cannot establish independent training seeds. Make device portability a separate test when claimed. Require matched seed evidence and uncertainty for policy comparisons.|
|S132, 134|At d07ff4b06b62 I counted 108 immediate skill directories containing SKILL.md and 159 files recursively under `.claude/skills`. Define the count before using 114. Single-maintainer status is unverified from a shallow snapshot. `awesome-harness-engineering/LICENSE` and README line 822 specify CC0. Remove MIT from the index entry.|

## What each study added

**Lead contributions I missed** — Native Isaac Lab output and seed handling, ENPIRE’s actual trial and redaction implementation, the existing global skill lock and links highlighted in T002, concrete K-Dense validators, and a paired baseline for harness evaluation. These change my storage and enforcement recommendations.

**Additions from my study** — Route all 24 Isaac skills by API exposure, test quaternion and action boundaries, distinguish seed-level uncertainty from correlated episodes, use independent control residual checks, and reconcile jobs before retry across worktrees. Add blocking fixtures to D’s three engineering tasks. Measure false acceptance, duplicate launches and unauthorized starts alongside hidden-test success, cost and time. Run a plain brief and the proposed workflow against identical fixtures before expanding the skill set.
