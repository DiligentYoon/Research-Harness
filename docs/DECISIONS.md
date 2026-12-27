# Decisions

Format: ID · status · decision · rationale · evidence · cost if wrong.

Status values:
- **Proposed**: awaiting human approval.
- **Accepted**: human-approved.
- **Done**: an environment action already taken by the human.

Agents may *propose*. Only the human researcher *accepts*.

Revision 5 (D-033) restates every decision without project-specific names or facts. Decisions that only bound a specific research project to the harness (formerly D-028, D-029, D-032) are removed; they belong to those projects. The original wording of every decision, the design reviews, and the channel records are in the git history (commit `4221789` and before).

## Human approval record (2026-12-14)
The human researcher approved the overall architecture direction, with these conditions:
1. **Architecture:** proceed with the minimal harness. Core = Herdr + Superpowers + thin research skills. Preserve reuse-first, minimal customization, no redundant orchestration, no unnecessary infrastructure, human-directed research, and reproducible evidence-based verification.
2. **D-012:** human-launched simulator and GPU experiments for V1. This is an initial safety restriction, **not a permanent limit**.
3. **Checker security:** root-owned ≠ root-executed (D-016). Mutable dependencies, configs, symlinks, and stale acceptance must not undermine verification. Acceptance binds task, target commit, contract, and evaluation evidence. The checker implementation is presented for human review before privileged installation.
4. **Residual risks:** acknowledged as limitations, not verified security guarantees. Untested isolation properties are not claimed. Hardware execution stays prohibited.
5. **Framework versions:** a project's research framework is never upgraded for harness compatibility. Version-specific knowledge stays outside the shared harness (D-007).
6. **Evaluation:** a controlled single-agent vs multi-agent comparison on small reproducible tasks, measuring success, error detection, human interventions, time, tokens, session recovery, and evidence traceability. Multi-agent is not assumed superior.
7. **Git:** commit after a sensitive-content check. No push without approval. Dependency installation, privileged system changes, and experiment launches each stay behind separate human gates.

| ID | Status | Decision |
|---|---|---|
| D-000 | Done (human, 2026-12-14) | AppArmor `bwrap-userns-restrict` installed so the Codex sandbox works without bypass (SETUP.md). |
| D-001 | Accepted | Herdr is the only orchestration layer. |
| D-002 | Accepted | File-channel protocol v1 is a **persistent** component; issued tasks and acceptance live in a lead store outside worker write scope. |
| D-003 | Accepted | Superpowers: selective allowlist; using-git-worktrees is ADAPT (no implicit commits or in-place fallback). |
| D-004 | Accepted | K-Dense: pilot `sympy` and `hypothesis-generation` only, after dependency inventory and validator fixtures. |
| D-005 | Accepted | Native run directories plus a harness **run manifest** (RUN ≠ TASK), reserved before launch. |
| D-006 | Accepted, amended by D-016 | Contract approval payload and the checker are **root-owned**, written only by the human via `sudo`. |
| D-007 | Accepted, restated by D-033 | Framework version policy: each project pins its frameworks and owns its adapter (version guard, boundary tests); shared skills are methodology-only. |
| D-008 | Accepted | Critical and research-critical acceptance requires a different-family review, or a documented human exception that is never labelled cross-model. |
| D-009 | Accepted | DEFER list (see below). |
| D-010 | Accepted | Evaluation = blocking fixtures (release gate) + paired single-agent comparison (separate). |
| D-011 | Accepted | Precedence: **safety rules (non-overridable)** > human instruction > approved contract > project AGENTS.md > harness AGENTS.md > skills. |
| D-012 | Accepted as a V1 restriction | Every simulator, GPU, or budgeted launch is **human-operated** from a lead-prepared launch packet; agent-run checks are advisory. Exceptions: D-030, D-031. |
| D-013 | Accepted | Privacy: redact at evidence collection, before persistence or handoff. |
| D-014 | Accepted | Acceptance re-runs of worker checks execute inside `codex sandbox` (workspace-write) on a fresh tree, never with lead authority. |
| D-015 | Accepted | The trusted path uses strict JSON and stdlib Python only. |
| D-016 | Accepted (human condition 3) | Root-owned, never root-executed. |
| D-017 | Accepted (human, 2026-12-14) | Permission levels L0 (autonomous) / L1 (human approval) / L2 (prohibited). |
| D-018 | Accepted (human, 2026-12-14) | Dependency decisions: separate CPU analysis env; copy-mode skill install from pinned clones. |
| D-019 | Accepted | File-channel v1 scope: engineering tasks only; worker commits; blob-verified materialization; fail-closed staleness. |
| D-020 | Accepted (human, 2026-12-15) | Communication policy: Korean for the human; English allowed between agents and in code, docs, contracts, commits. |
| D-021 | Accepted (human, 2026-12-15) | CLI status lines from native fields only. |
| D-022 | Accepted (human, 2026-12-15) | v1.0 feature freeze and release scope. |
| D-023 | Accepted (human, 2026-12-15) | Sealing gaps (editable installs, submodules) must be resolved per project before real experiments rely on sealing. |
| D-024 | Accepted (human, 2026-12-15) | Gate 1: the protected tools are approved by exact digest; any change needs a new review. |
| D-025 | Recorded (human, 2026-12-15) | Incident: a lead `sudo -n true` probe was blocked before execution. Agents never use sudo for any purpose. |
| D-026 | Accepted (human, 2026-12-15) | Research Harness v1.0 released (GO). |
| D-027 | Accepted (human, 2026-12-15) | Gitlink dependencies are trusted, user-managed, verified and recorded at launch; `sealed_entry.py` binds imports. |
| D-030 | Accepted (human, 2026-12-16) | Implementation Workflow (skill `implementation`) with tiers; headless CPU simulator tests are L0. |
| D-031 | Accepted (human, 2026-12-16) | Bounded L0 GPU implementation verification. |
| D-033 | Accepted (human, 2026-12-20) | Generic harness: project knowledge lives in the target repository; project-specific content removed from the harness. |
| D-034 | Accepted (human, 2026-12-20) | Structured review v2: five passes, project `REVIEW.md` rules, finding validation (CONFIRMED / FALSE / UNVERIFIED) with dispositions, round-2 delta review, `review_check.py` gate. |
| D-035 | Accepted (human, 2026-12-20) | Independent mandatory checks re-run in parallel during channel acceptance (opt-in per check; resource labels serialize). |
| D-036 | Accepted (human, 2026-12-20) | Token usage observability only: record reported usage per stage; no optimization yet. |
| D-037 | Accepted (human, 2026-12-21) | Independent reviewer sessions are ephemeral; durable review state is carried by explicit artifacts (`review_run.py`). |
| D-038 | Historical record (lead, 2026-12-21); superseded in part by D-039 | V2 trust-boundary closure: delta-round ancestry, runner-attested reviewer provenance (`review-run/1`), Codex and Claude reviewer backends, machine-level final state for Critical tasks (`completion/1`). |
| D-039 | Accepted (lead, 2026-12-22; Critical completion T041) | Reviewer trust model: LLM review is an epistemic quality gate, not an execution-security boundary; Level A hard authority, Level B bound epistemic evidence, Level C observational metadata. |
| D-040 | Withdrawn (researcher, 2026-12-27; D-042). Was accepted 2026-12-22 | Bounded Autonomous Research Mode: inside a researcher-approved campaign (contract + approval + `autonomy/1` grant) the lead runs the full research loop and launches single-GPU jobs through `auto_launch.py` in a no-network job sandbox, without per-iteration approval. Threat model A: the lead is trusted. |
| D-041 | Accepted (researcher, 2026-12-23); its autonomous-only items inactive since D-042 | Operational efficiency: Claude leads the research and Codex implements and analyzes as a partner; review and verification are proportional to risk; record errors are caught before the next round; one researcher sign-off installs a campaign; the approved command is checked against `sealed_entry` before approval. No new orchestration, validator or protection. |
| D-042 | Accepted (researcher, 2026-12-27) | Autonomous Research Mode removed; the research discussion (`review_run.py --kind discussion`) kept as a general, advisory cross-family discussion (skill `research-discussion`). Human-directed research, review, D-038/D-039 and D-041 otherwise unchanged. |

---

### D-001 Herdr is the only orchestrator
- **Rationale:** Herdr provides prompt, wait, read, worktrees, and sessions; dispatch was proven on the host.
- **Not adopted:** tracker-polling schedulers, board-driven runtimes, database-and-dashboard runtimes. Each would add a second orchestration layer.
- **Cost if wrong:** missing features can be added later behind Herdr.

### D-002 File-channel protocol v1 (persistent)
Protocol: ARCHITECTURE §7.
- The mailbox in the worker checkout carries delivery only. The issued task copy, task digest, base commit, and acceptance record live in `~/.research-harness/<project>/`, which the Codex sandbox cannot write.
- The lead re-runs every mandatory check on the submitted snapshot.
- Only a matching positive acceptance record closes a task. Retries get fresh IDs linked by `parent:`.
- Deferred: CLI wrappers, archives, signatures, heartbeats, auto-retry.

### D-003 Superpowers allowlist
- Adopted: test-driven-development, systematic-debugging, verification-before-completion, receiving-code-review; writing-plans and requesting-code-review as templates under lead dispatch.
- using-git-worktrees is ADAPT: its automatic `.gitignore` commit and its in-place fallback after a sandbox denial are overridden. The lead assigns checkouts; a denial means STOP or explicit serialization in a verified clean checkout.
- Excluded from research repos: subagent-driven-development and the `using-superpowers` SessionStart injection, whose autonomy rules do not stop on a reversible metric or seed edit.
- **Rule:** every authorized plan ends at the next research decision with `NEEDS-INPUT`. It never changes contract, evaluator, seeds, budget, hardware access, dependencies, merge permission, or direction.
- **Pin:** superpowers `522986dabe61`.

### D-004 K-Dense pilot
- Pin `scientific-agent-skills@157fc7be3a4b`.
- Before installing: dependency inventory, review of transitive scripts and licenses, human approval of any third-party execution.
- Helpers run only in the separate analysis environment, never in a project environment. Installing grants no permission to run scripts.

### D-005 Run manifest plus native artifacts
- Each smoke, training, or evaluation run is a RUN with its own `experiments/runs/<RUN>.json`, linked to its TASK.
- **Before launch:** contract and approval digest, command with a unique run name, snapshot commit, environment identity, seeds, budget reservation, parent checkpoint hash.
- **On launch:** job identity (PID or job ID, host, start time).
- **After the run:** actual run dir, resolved seeds (frameworks may derive per-rank seeds), exit code, config and checkpoint hashes, evaluation logs.
- Failed and ambiguous runs are kept. Success is never inferred from a directory's existence.

### D-006 Root-owned approval and checker
- The approval payload (strict JSON) binds project, contract digest, `base_tree`, frozen paths including imported helpers and configs, editable paths, the command template, environment, seeds, budget, expiry, approver.
- The human writes it with `sudo` to `/var/lib/research-approvals/<project>/`. The checker is installed root-owned under `/usr/local/lib/research-harness/` with recorded sha256. Neither agent can modify either.
- The checker is read-only and never regenerates baselines.
- **Amended by D-016:** `research-launch` runs as the user; the human seals and reserves with standard tools only.
- Tests: F-GATE-2. Each scenario must produce zero unauthorized starts.

### D-007 Framework version policy (restated by D-033)
- A project's research framework stays at the version the project pins. It is never upgraded for harness compatibility.
- The project's own adapter holds commands and imports derived from the pinned source, a version guard that blocks on mismatch, and CPU-executable boundary tests with positive and negative controls (rotation order, joint permutation, and similar conventions).
- Installed-environment checks (a headless step, a checkpoint reload) are human-launched (D-012) unless covered by D-031.
- Shared harness skills carry methodology only, never framework APIs.

### D-008 Review policy
- Model relation: `different-family` only if every known author family differs from a known reviewer family; otherwise `same-family` or `unknown`.
- Model identity is recorded as reported by the session; the family is the reliable field.
- Any change to reviewed inputs invalidates the review.

### D-009 Deferred components
| Component | Reason |
|---|---|
| AI-Scientist-v2 | Autonomy and paper generation out of scope; license use restrictions |
| MLflow | File index suffices |
| Inspect AI | Fixture tests suffice |
| Lean, Z3 | No owned theorem or property yet |
| continuous-claude | Stale, heavy |
| Second schedulers and board runtimes | Second orchestration layer |
| Database/dashboard/telemetry runtimes | Infrastructure without a demonstrated need |
| An isolated runner for agent-operated launches | Revisit with D-012 |

**Revisit trigger:** a measured failure the current workflow cannot address.

### D-010 Harness evaluation
- Fixtures: ARCHITECTURE §12. Any failed blocking fixture (including F-CH-3, which catches a harness that rejects everything) means no-go.
- The comparison (single agent vs harness, identical fixtures and budget) is reported separately with sample counts.

### D-011 Precedence
1. Safety rules (non-overridable). Agents never execute physical robot commands; the human performs hardware experiments.
2. Human instruction
3. Approved contract
4. Project AGENTS.md
5. Harness AGENTS.md
6. Skills

### D-012 Human-operated launches in v1
- Rationale: without an exclusive compute entry point, agents could start GPU jobs directly; Claude Code has no OS sandbox; device isolation is untested.
- The lead prepares the run packet; the human runs `research-launch RUN.json`; the lead monitors and records.
- Simulator or GPU checks inside acceptance are human-run; the lead validates the evidence hashes. Exceptions: D-030 and D-031.
- **Human decision (2026-12-14):** an initial restriction. Budget-constrained agent-launched experiments need execution isolation and verification first, and a separate decision.

### D-013 Privacy
- Evidence collection redacts env-var values, CLI secret arguments, tokens, and free text matching secret patterns before writing results or manifests.
- Videos and recordings are referenced by restricted path, not copied.
- Test: F-PRIV-1.

### D-014 Sandboxed acceptance re-runs
- Problem: the lead (no OS sandbox) re-running worker-submitted tests would execute worker code with lead authority.
- Fix: run checks with `codex sandbox` (workspace-write, `/tmp` and `$TMPDIR` excluded) in a fresh tree of the submitted commit, with no secrets in the environment.
- Proven on the host: cwd writable; `$HOME` (lead store) and `/tmp` read-only; IPv4/IPv6 sockets refused.
- Test: F-ISO-1.

### D-015 Strict JSON in the trusted path
PyYAML isn't in the stdlib, and YAML has ambiguous-typing pitfalls. The trusted path uses JSON with duplicate-key and non-finite-number rejection. Human-facing notes stay Markdown.

### D-016 Root-owned, never root-executed
- Source: human condition 3.
- **Root is used only to store** (checker, launcher, approvals, budget ledger, sealed snapshots), through fixed standard tools invoked by the human.
- **Execution** is as the user, with `/usr/bin/python3 -I -S`. Bare `python3` may resolve to a project environment and must not be used.
- Controls: no config files; symlinks, non-regular files, and escaping paths rejected; pinned executable hashes; stale acceptance rejected by digest re-binding.

### D-017 Permission levels (human, 2026-12-14)
These do not override sandbox, filesystem, or security restrictions.
- **L0, autonomous:** reference study, source inspection, documentation; harness source, schemas, protocol implementation; delegation and cross-model review; stdlib unit tests and approved CPU-only verification; local commits after artifact and secret checks; debugging.
- **L1, human approval:** dependency installation; unapproved third-party helper scripts; changes to research objectives, metrics, seeds, or budgets; simulator and GPU launches; privileged installation or modification of protected components; scope expansion; remote git publication.
- **L2, prohibited:** agent `sudo`; sandbox or approval bypass; unauthorized modification of protected approval records; physical robot operation; disclosure of credentials or private research data; unapproved experiments.

### D-018 Dependency decisions (human, 2026-12-14)
1. **Analysis env:** a separate CPU-only environment (SymPy, NumPy, SciPy, CPU PyTorch) for math checks, resolved exactly before install (`envs/`).
2. **Torch:** CPU-only in the analysis env; version differences from any research environment are recorded. No CUDA dependencies.
3. **Skills:** copy-mode install from reviewed, pinned clones, preserving provenance, hashes, licenses, and local modifications. Helper execution stays separately gated.

### D-019 File-channel v1 scope and mechanics
1. **Supported class:** engineering tasks only (`research: null`, every check `runs_in: codex-sandbox`). Research tasks and human-run checks are refused at issue and accepted manually (ARCHITECTURE §7).
2. **Worker commits.** Tree-only submissions are rejected; the lead never runs `git add` on worker files.
3. **The checkout must equal the submitted commit**, compared by blob id and exec bit without git filters. Untracked non-ignored files outside the mailbox cause rejection.
4. **Exact materialization:** each check gets a fresh directory written from verified git blobs; no `.git`, no export filters; gitlinks and symlinks refused.
5. **Git hardening:** fixed `/usr/bin/git`, no system or global config, no fsmonitor or hooks, plumbing only, NUL-delimited, UTF-8 paths.
6. **Records:** written under a store lock with atomic create-no-replace. Re-run output is not persisted (D-013). A launcher preflight separates sandbox failure from check failure.
7. **Staleness fails closed.**

### D-020 Communication policy (human, 2026-12-15)
- Human-facing communication is in Korean: discussion, progress updates, reports, approval requests, questions, warnings, and summaries.
- English is allowed for inter-agent messages, task briefs and contracts, channel records, code and comments, technical documentation, and commit messages.
- Terminology, commands, paths, logs, and error messages are kept verbatim.
- Workers report to the lead in English; the lead relays to the human in Korean.

### D-021 CLI status lines (human, 2026-12-15)
- Codex: native `[tui].status_line` items (model and reasoning, context use, window size, used tokens, 5-hour and weekly limits; Codex labels limits "left").
- Claude Code: a `statusLine` script (`templates/claude-statusline.sh`) using only fields Claude Code provides; no session cost; context count and percentage on one denominator; the auto-compact window kept distinct.
- Codex `used-tokens` is cumulative per session. Details: SETUP.md.

### D-022 v1.0 feature freeze (human, 2026-12-15)
- No new features during the freeze; only fixes and verification.
- Vendored skills stay copied but inactive unless activated by a per-skill review and human approval (activated later for four Superpowers skills by D-030).
- Unverified items stay labelled unverified.

### D-023 Sealing gaps (human, 2026-12-15)
- A project whose environment imports live checkouts through editable installs, or whose repository has submodules, cannot rely on sealing for that code until the gap is resolved for that project (D-027 gives the resolution for gitlink dependencies).
- Harness release did not depend on it; real experiments do.

### D-024 Gate 1 approval (human, 2026-12-15)
- The human reviewed the checker and launch wrapper sources and approved exactly these bytes: `scripts/contract_check.py` sha256 `b039df635dfc08ac9e106ea74cbe41ba2ef812b5e4fe94325c6dc98225c8a048`; `scripts/research_launch.py` sha256 `29360040b634d2523609bf4c06d825936d3088d2a69f1f998a24b19b64c5bb81` (later replaced under D-027).
- Gate 2 (install) used these sources only. Any change to a protected tool needs a new gate-1 review and a reinstall.

### D-025 Incident: agent sudo attempt blocked (2026-12-15)
- The lead issued `sudo -n true` inside a read-only listing command. Claude Code's permission layer denied it before execution; nothing ran.
- **Rule (human):** agents do not use `sudo` for any purpose, including read-only or capability probes. Use unprivileged `ls`/`stat` and ask the human.
- The boundary held through the client permission layer, not an OS sandbox; the lead has no OS sandbox.

### D-026 Research Harness v1.0 release: GO (2026-12-15)
- The human approved GO, accepting the stated limitations (procedural acceptance link, operator-covered TOCTOU windows, unsealed external imports, best-effort redaction, unrestricted sandbox reads, n = 3 comparison).
- Constraints in force: D-012; hardware execution prohibited; no remote push without approval.

### D-027 Gitlink dependencies: trusted, user-managed, verified at launch (human, 2026-12-15)
**Policy**
- The main research repository is sealed (export → human seal → checker).
- A submodule dependency is a trusted external dependency managed by the researcher alone. Agents may read it. It is not exported or sealed.
- For a protected run the harness verifies and records, and refuses on mismatch: the gitlink in the main repo, the actual dependency HEAD, dirty state, and the runtime import paths.
- Ordinary development needs no sealing or approval.

**Checker (`scripts/contract_check.py`)**
- Gitlinks are listed and re-hashed with the tree; any added, removed, or changed gitlink versus `base_tree` is refused regardless of editable prefixes.
- `check_dependency` runs at export and at reserve/launch: no symlinks on the path; its own repository; HEAD equals the gitlink; stage-0 index equals the gitlink tree; tracked bytes and exec bits match; no untracked non-ignored files; no nested submodules.

**Runtime imports (`scripts/sealed_entry.py`)**
- All policy is in the human-approved argv (`--src`, `--dep`, `--allow`, `--check`, `--cwd-link`).
- Before the script runs it refuses already-imported project names, prunes `sys.path` to the snapshot, the interpreter, `--dep` and `--allow`, binds each top-level name to its root, resolves each `--check` module without executing it, and writes `imports.json` create-only.
- `--dep` must be the dependency's import root inside a verified checkout. `--allow` is reserved for non-gitlink dependencies; the approval reviewer checks this (PROTECTED_OPS §1b).

**Limits:** interpreters, environments, frameworks, dependencies, native code, and drivers are trusted, not sealed, and can change on disk during a run; the dependency check is point-in-time; direct file loaders and child interpreters bypass the import guard; `imports.json` is same-user evidence.

The installed digests of the three protected tools are recorded in SETUP.md and re-checked before use.

### D-030 Implementation Workflow (human approval 2026-12-16)
- W1 generalized into the Implementation Workflow, documented by `skills/implementation/` (SKILL.md + `templates/IMPL.md`). No new CLI, scheduler, runtime, or protected-tool change.
- Seven steps; Routine / Standard / Critical tiers; acceptance criteria fixed before coding; `NOT RUN` never counts as PASS; dependents wait for acceptance.
- Code lives in the target repository (a standalone project repository, or the research repository for a research sub-task). Implementation acceptance is not hypothesis acceptance.
- **L0 exception:** headless CPU-only simulator runs with an enforced time limit, a simulator-only network domain, loopback only, no hardware backend, no robot network, no sandbox bypass. Builds, unit tests, CPU inference, and loopback middleware tests are L0. Simulator GUIs, installs, GPU work beyond D-031, and hardware stay L1; robot control stays with the human.
- Superpowers test-driven-development, systematic-debugging, verification-before-completion, and receiving-code-review are activated, ranked below gates and human requirements. Routine tasks need neither TDD nor review.
- Project dependencies are installed by separate approval at pinned versions with hashes, with no dependency-management system and no sudo.

### D-031 L0 GPU implementation verification (human decision 2026-12-16)
- **Why:** human-run GPU checks were the bottleneck of implementation work.
- **Change (amends D-012, D-017, D-030):** inside the Implementation Workflow, GPU tensor checks, simulation-environment initialization, headless GPU smoke tests, model export/inference, training-spec export, short policy rollouts, and bounded debug training are L0, under the limits in AGENTS.md. Beyond them: L1.
- **Unchanged:** formal research experiments keep contract, approval, budget, sealing, and audit; L0 GPU results are not research evidence. sudo, sandbox bypass, robot network, and hardware stay forbidden.

### D-033 Generic harness boundary (proposed by the lead 2026-12-19; accepted by the human 2026-12-20 after the cross-family review gate passed)
- **Decision:** the harness holds generic procedure only. Project-specific knowledge (frameworks and versions, robots, algorithms, environments, paths, invariants, review rules) belongs to the target repository, which the harness reads through `AGENTS.md`, `CLAUDE.md`, `ARCHITECTURE.md`, `REVIEW.md`, project tests, and adapters. None of these files is required.
- **Removed from the harness:** a project GPU smoke test and its reports; a framework-specific adapter template; project bindings and history in decisions, progress, usage, and results; design-phase review records, channel records, transcripts, and release documents. They stay available in the git history.
- **Kept:** every security, acceptance, sealing, and reproducibility mechanism; the protected tools unchanged (same digests as installed); the test suite, with framework-neutral fixture values.
- **Templates:** `templates/project-overlay/` holds placeholders only.
- **Why:** using the harness for another project must not load an unrelated project's facts as global instructions.

### D-034 Structured review v2 (proposed by the lead 2026-12-19; accepted by the human 2026-12-20 after the cross-family review gate passed)
- **Decision:** a Critical or research-critical review is a `review/1` record bound to one commit and tree, produced in five passes (scope and risk, intent and architecture, correctness and safety, verification adequacy, findings). Each finding carries severity, `file:line`, the violated invariant or `REVIEW.md` rule, a failing scenario, and evidence. The lead validates every finding against the source and records a `disposition/1` (CONFIRMED / FALSE / UNVERIFIED → fixed / no-action / limitation / open). Round 1 is comprehensive, round 2 reviews the fix diff only, a third round needs a recorded reason. `scripts/review_check.py` decides the gate.
- **Gate:** different-family reviewer (exact lowercase family labels); round 1 covers the change from the base the lead names (`--change-base`); every finding dispositioned; round 1 starts at an existing proper ancestor of its target; every BLOCKING/MAJOR finding is carried from round to round until a later round marks it `resolved` (only on a tree that differs from the one it was found on) or `withdrawn` (only if the lead did not confirm it); the final round reviews the target with `approve`; no CONFIRMED or open BLOCKING/MAJOR; UNVERIFIED BLOCKING/MAJOR only as a limitation with a note; no failed number reproduction; every digest the final round bound still matches (evidence re-hashed from the target tree; task, result and acceptance against `--acceptance`, which must itself pass the channel's stale check; contract and approval against `--contract`/`--approval` or the acceptance; a supplied file must be bound, and research-integrity needs both bound; the acceptance and the supplied files are re-checked after evaluation); with `--acceptance`, the same commit and tree. MINOR never blocks.
- **Project rules:** the target repository may hold `REVIEW.md` (format in `templates/project-overlay/REVIEW.md`). The gate reads that one file from the reviewed commit (submodules elsewhere do not matter), binds its sha256, and refuses rule IDs it does not declare. Rules are read only from one region between two marker comments, one `R-NN | scope | invariant | how to verify` line each; the rest of the file is prose and is never parsed, and a missing, repeated or reversed marker, a malformed line, a repeated ID or an empty region refuses. Its absence is normal.
- **Kept:** different-family review (D-008), immutable binding, science first, reported-number reproduction, BLOCKING/MAJOR/MINOR, the research-integrity and math dimensions.
- **Not adopted from the references:** pull-request-centric lifecycle, automatic merge, numeric risk scores, CI-bound review, provider wrappers. References (read-only, MIT): `jha0313/skills_repo` `codex-review` (finding validation, dispositions, stop rules) and `pr-review-lite` (repository `REVIEW.md`, rule IDs, intent and test-adequacy passes), commit `972083970ac89cc465b9983b27eff2db664ca5a2`.
- **Why:** a reviewer's finding is a claim to check, not a fact; fixes driven by unchecked findings and repeated full reviews cost time without adding safety.

### D-035 Parallel mandatory-check re-runs (proposed by the lead 2026-12-19; accepted by the human 2026-12-20 after the cross-family review gate passed)
- **Decision:** a mandatory check may declare `parallel_safe: true`, `resources: [labels]` and `timeout_s`. During acceptance, parallel-safe checks run concurrently, each on its own freshly materialized tree in its own `codex sandbox`; checks sharing a resource label never overlap; all other checks run alone afterwards. Every check runs even when another exits non-zero; results are recorded in task order; one failure rejects; an infrastructure error (I/O, thread start) cancels the checks not yet started, waits for the running ones, and rejects.
- **Read isolation:** the sandbox restricts writes, not reads. The trees of one acceptance sit in a private parent that cannot be listed while checks run (mode 0300) and have random names, so a check cannot find a concurrent check's tree; `parallel_safe` asserts that the check reads only its own tree.
- **Backward compatibility:** absent fields mean serial, no resources, 900 s, which is the previous behavior.
- **Unchanged:** the same sandbox, materialization, preflight positive control, failure semantics, and the store lock held for the whole acceptance (lock redesign is out of scope). Hardware is never a check; GPU, simulator, network-domain, port, and shared-file checks are parallel only with distinct resource labels and evidence that they do not interfere.
- **Why:** independent checks waited for each other only because the loop was serial.

### D-036 Token usage observability (proposed by the lead 2026-12-19; accepted by the human 2026-12-20 after the cross-family review gate passed)
- **Decision:** `scripts/usage_record.py` records, per subject and stage, the token usage the agent interface itself reported: Codex rollout `token_usage_record` entries (per response), Claude Code transcript `message.usage` (deduplicated by message id), or `claude -p --output-format json` usage. Model-free stages record `source: none`. `summary` totals by stage and links the subject's tier, acceptance, rejections, review-gate result and finding counts, and wall time, as observed records only (D-038: the usage summary is observational and must never be used as completion authority).
- **Rules:** no estimation from characters, log length, or a tokenizer. A missing field is null; a malformed entry makes the record unavailable. An unavailable record never fails a workflow.
- **Out of scope (later, with data):** context truncation or summarization, prompt shortening, adaptive context, model or effort switching, fewer agents, retrieval or ranking, token budgets.
- **Why:** before any token optimization, measure where tokens go and whether review rounds and tiers are worth their cost.

### D-037 Ephemeral reviewer sessions (proposed by the lead 2026-12-20, redesigned 2026-12-21; accepted by the human 2026-12-21 after the cross-family review gate passed)
- **Decision:** independent reviewer sessions are ephemeral. Durable review state is carried by explicit artifacts (review, disposition, evidence files), not by conversational history.
- **Mechanism:** `scripts/review_run.py` runs one round. Identity comes from `--commit`/`--tree` (full ids checked against the repository), never from the request text. Each run has a new temporary directory with a clean clone of exactly that commit (no local edits, untracked or ignored files, refs, hooks or config of the checkout; no submodules), refuses tracked symlinks that are absolute or lead outside the workspace, passes earlier rounds' files as read-only copies after checking their sha256, and starts a new `codex exec` process (read-only sandbox, never resumed). The result is published create-only at `--out` only when the reviewer exits 0 within the timeout with a `review/1` record.
- **Responsibilities:** the runner owns execution integrity (exact candidate, exact input bytes, publication only of finished reviews). `review_check.py` owns the meaning of the chain (rounds, ancestry, previous-record binding, acceptance).
- **Not promised:** the read-only sandbox is not a filesystem jail; at a timeout or an interrupt, processes the reviewer started may outlive it; a temporary directory may be left behind after a kill (a later run uses its own). No graceful cancellation or process-tree cleanup; no general token reduction.
- **Evidence:** D0 found the dominant token cost to be long-lived conversational context, not harness Markdown. D3, one controlled paired comparison of a round-2 delta review, measured 92,976 reported tokens for a fresh session against 174,497 for the continued one (46.7% fewer), both detecting the same 2/2 planted defects with 0 observed false positives. n = 1 pair: evidence, not a performance guarantee.
- **Acceptance:** three review rounds of the redesign, each a fresh reviewer session started by `review_run.py` itself; the final round approved commit `e3598a6`, and the review gate passed with every BLOCKING/MAJOR finding resolved. Two MINOR findings remain as limitations: the timeout text describes one deadline where the runner's publication deadline starts slightly before subprocess's kill deadline, and the executable-preflight test checks for a temporary directory only after the run.
- **History:** an earlier runner that also supervised Unix signals and process groups did not pass closure review; its design iterations and reviews are kept outside this repository (lead store and the local experimental branch, last commit `8f98880`). This design leaves process supervision out of scope.

### D-038 V2 trust-boundary closure (proposed by the lead 2026-12-21)
- **Status:** historical design record. It tried to make the reviewer runtime itself a trust boundary (session-log re-attestation of the exact prompt turn, transcript event order and last message, reported model families, executable containment) and was not accepted; review rounds kept finding stronger guarantees it did not give. D-039 replaces its reviewer-trust parts. What D-039 restates (ancestry, `review-run/1` binding, both backends, create-only publication, task-bound review gate and Critical completion) stays in force; the session-log attestation described below was removed.
- **Ancestry:** in round n ≥ 2 the previous round's target must be an ancestor of this round's target. Being an ancestor of the final target is no longer enough, so a sibling or unrelated branch merged at the end cannot enter the delta-review chain.
- **Provenance:** `review_run.py` publishes a create-only `review-run/1` manifest with each review (`<--out>.run.json`, written first). It binds the target commit and tree, the author family (`--author-family`), the backend with its provider and family, the session id and models the backend itself reported, the sha256 of the request, review format and procedure, previous review, disposition and evidence, and the sha256 of the review. The manifest also records the workspace and the session log the backend's CLI wrote (Codex rollout under `$CODEX_HOME/sessions`, Claude transcript under `$CLAUDE_CONFIG_DIR/projects`) with its sha256. The runner publishes nothing when that log does not show only this session, in the run's workspace, started after the launch, prompted once with the runner's prompt (commit, tree, round, every input with its sha256), ending with the review, with models of the backend's family. `review_check.py` takes each round as REVIEW DISPOSITION RUN, re-reads the log (the one log the backend's CLI keeps for the session, unchanged) and checks it again, including that the session's one user turn (besides the codex CLI's own context records before it) is exactly that prompt, with no added text or block, and that the review answers it (for codex one completed turn, the one the prompt opened) with nothing said after it, with the prompt rebuilt from the manifest, so each input digest the manifest names is one the reviewer was given, and requires the manifest to bind the round, its review file, target and previous records, the review's author and reviewer families to equal the manifest's, and a distinct session per round; the decision lists each round's manifest and request digests. One run publishes to an `--out` at a time: an exclusive kernel `flock` on `<--out>.lock`, held from before `--out` is checked until the process ends (the kernel releases it however the run ends; a second run is refused). A review-run/1 manifest orphaned by a run stopped between the two links is moved aside by the next run (anything else there refuses the run; no `--out` may take a sidecar name). Trusted files are read with a non-blocking, no-follow open and judged by `fstat`, so a FIFO or device refuses at once. The backend executable is named by absolute path and its realpath (outside the source repository) runs and is recorded; no command search selects it. The reviewer runs with `PATH=/usr/bin:/bin`, never the caller's, so no empty, relative, caller or candidate entry takes part in command search; `review_git.py` runs `/usr/bin/git` by path.
- **Backends:** `codex` (provider openai, family gpt; `codex exec`, read-only sandbox) and `claude` (provider anthropic, family claude; `claude -p` with a runner-generated session id, `--restricted`, tools Read, Grep and Glob, Bash limited to `scripts/review_git.py`, raw git denied, permission mode `dontAsk`). Git invariant: a reviewer without an OS sandbox reaches git only through `review_git.py`, a fixed allowlist of read-only subcommands and options on the review workspace's own repository, run with no global, system or caller configuration and no attributes, so git starts no helper (pager, external diff, textconv, filter, fsmonitor, hook, signature verifier, credential helper, transport) that the candidate, the user or the host could configure; the codex reviewer is bounded by its OS sandbox instead. Every reviewer starts without global or system git config and optional git locks. Claude author → Codex reviewer; Codex author → Claude reviewer; a same-family backend refuses the run. Variables that link a child to the calling agent's session are removed from the reviewer's environment.
- **Critical completion:** `task/1` may carry `tier` (absent = standard); `acceptance/1` records `tier` and `required_gates` (`["deterministic"]`, or `["deterministic", "cross-family-review"]` for Critical). Channel acceptance remains the deterministic gate only. For a Critical acceptance the review gate must run with `--store` the acceptance's store, `--subject` its task and `--change-base` its issued `base_commit`, and the final round must bind the task and result digests; the gate decision names the subject, task id, task digest and acceptance digest it was made for; when it passes it writes `completion/<task>.json` (`completion/1`) binding the task, task and result digests, the acceptance, commit, tree and the stored gate decision. The completion is the only final-workflow authority: `channel_accept.py stale` and `accept` report `final` and `pending_gates`, and `stale` counts a completion only when the issued task still has the acceptance's digest and the stored review-gate decision it names is unchanged, passed, a different-family review of the same commit and tree, and made for this same task, task digest and acceptance. The usage summary is observational and must never be used as completion authority: it reports usage and which records exist, never accepted, final or complete. Acceptance records written before D-038 still read and mean deterministic only.
- **Not promised:** the manifest and the session logs are written as the same user; they are evidence of what ran, not a signature (a sandboxed worker cannot write the log homes; the lead can). The Claude backend leaves its transcript under `$CLAUDE_CONFIG_DIR/projects`, so such a session could later be resumed by hand; the runner never does, and a resumed session changes the log's digest, which refuses the gate. The claude backend has no OS sandbox: writes are prevented by its tool set and permission mode, not by the kernel; besides `review_git.py` it keeps the read-only file commands Claude Code itself allows (`cat`, `head`, ...), whose helper-starting forms Claude Code refuses (`less`, `rg --pre`, `find -exec`, `xargs` were refused when checked). The protected research tools are unchanged.

### D-039 Reviewer trust model and responsibility boundary (accepted 2026-12-22)
- **Decision:** an independent LLM reviewer is an epistemic quality gate, not an execution-security boundary. Its job is to criticize the code and the research independently and to find failure scenarios. Security and correctness authority belongs to deterministic verification and explicit artifact binding. Reviewer provenance is guaranteed at the level of artifact binding.
- **Level A, hard authority (fail-closed; a mismatch means the workflow cannot complete):** task identity; exact git commit and tree; allowed write scope; deterministic re-runs of mandatory checks; acceptance staleness; review-round ancestry (round n-1's target is an ancestor of round n's); the task ↔ acceptance ↔ review gate ↔ completion binding (`review-gate/1` names its subject, task id, task digest and acceptance digest; `completion/<TASK>.json` is final only with a gate decision for the same task, task digest, acceptance, commit and tree, and the issued task unchanged); the research contract, frozen surfaces, seed/split/metric/budget binding and experiment audit; final Critical completion.
- **Level B, bound epistemic evidence (identity and workflow consistency, no OS-level attestation):** `review_run.py` checks the exact `--commit`/`--tree`; starts a fresh reviewer process on a clean temporary workspace of that commit and resumes no conversation (claude: a session id the runner generates, which the invocation must report back; every round's session differs); runs the backend executable the lead named by absolute path (its realpath is recorded); binds the request, review format and procedure, previous review and disposition, and evidence by sha256 in the prompt it supplies; takes the invocation's own output artifact (codex `-o`, claude's JSON result) as the authoritative `review/1` and binds it by sha256; publishes review and manifest create-only (one publisher per `--out`). The backend family is the lead-selected backend's; the gate checks cross-family from it. Findings carry the lead's dispositions; the review records its scope, commands and findings.
- **Level C, observational metadata (recorded, never authority or proof; its absence or mismatch never blocks a Critical completion):** exact provider identity and model strings; provider-internal transcript event order; CLI-generated environment or context turns; token usage (D-036); reviewer host filesystem visibility; helper and process behavior inside the trusted CLI. The runner notes the session log the CLI keeps (path and sha256), the models and the provider it reports; `review_check.py` does not re-read or re-interpret provider transcripts.
- **Design choices (intentional, not defects):**
  - DC-R1 reviewer filesystem visibility: the reviewer runtime is not a filesystem confidentiality boundary; reading other files the reviewer process can read on the host is intentionally not guaranteed against. If strong isolation becomes necessary, it is designed as a separate container or VM reviewer runtime, not as wrapper patches.
  - DC-R2 git inspection: `review_git.py` is convenience and safety tooling (a read-only allowlist that starts no helper configured by the candidate, user or host), not a confinement mechanism; git's own behavior with path operands (for example comparing a path outside the work tree without the index) is outside the V2 reviewer authority, and the option list is not extended to emulate a jail.
  - DC-R3 CLI internal context: provider-specific context turns and event topology are delegated to the underlying CLI; the invariant is a fresh process, no resume, and the runner supplying the review request to that invocation.
  - DC-R4 provider and model identity: the family is the selected backend's; provider and model strings are observational; there is no transcript-based attestation of either.
  - DC-R5 authoritative review output: the `review/1` the runner received as the invocation's output artifact is the review; it is not re-proven against the transcript's last assistant message or completion events.
  - DC-R6 reviewer helper processes: candidate-controlled code execution is not allowed (fixed `PATH=/usr/bin:/bin`, no candidate hooks or settings, git helpers off), but the runner does not supervise what trusted CLI tooling starts internally.
- **Review policy:** a reviewer raises a serious finding only when a stated guarantee is not kept or a Level A/B invariant breaks; the absence of a stronger guarantee that a design choice intentionally excludes is not a defect; a design choice judged dangerous is raised as a design finding against this record (skill `cross-model-review`, pass 5).
- **Acceptance:** commit b968d59b11a841a25f1d00ee164b5c91935b2438 (tree 9c6c36427200e16f3a1b99f1285852c6647ab679), task T041 (tier critical): deterministic channel acceptance re-run in codex sandbox, and a fresh-session cross-family review chain V2T1 (comprehensive, reject: r1:F1 MAJOR, an unreadable optional session log withheld a review), V2T2 (delta, reject: r2:F1 MAJOR, same class via Path.home()), V2T3 (delta, extra round approved by the human, approve, no findings). Both MAJORs were Level C availability defects, failing closed; none was a Level A/B violation. review_check.py passed and wrote completion/T041.json.
- **Why:** four closure cycles under D-038 each found a further reviewer-runtime property that D-038 did not give (PATH resolution, transcript topology, provider identity, git path handling). Those properties belong to an isolated runtime, not to a review gate; binding the artifacts and keeping deterministic verification authoritative gives the guarantees V2 needs with a smaller surface.

### D-040 Bounded Autonomous Research Mode (proposed by the lead 2026-12-22; accepted by the human 2026-12-22; withdrawn 2026-12-27 by D-042)
- **Withdrawn (D-042, researcher, 2026-12-27).** A discarded design choice, kept here as history. Its tools, skill, records and rules were removed; the research discussion it introduced lives on as skill `research-discussion`. The text below describes the design as it was accepted; its paths (`docs/AUTONOMOUS.md`, `scripts/auto_launch.py`, `skills/autonomous-research/`) exist only in the git history (last at 34d9f75).
- **Status:** accepted by the human on 2026-12-22 after the Phase 1 design review. `AGENTS.md` carries the rule changes (L0-auto, the lead's launch exception, campaign-level `NEEDS-INPUT`). D-012 and Human-directed Mode stay in force outside a campaign. Design: `docs/AUTONOMOUS.md`.
- **Decision:** a second operating mode beside Human-directed Mode. The researcher approves a campaign once: the contract with §6 (objective, primary metrics on the validation split, editable/frozen boundary, stop rules, discussion limits), an `approval/1`, and an `autonomy/1` grant (RUN range, run and GPU-hour budget, kill grace, run kinds, slot narrowing, sandbox extras, expiry), installed root-owned. Inside it the lead decides each iteration's hypothesis, design, code and configuration changes, diagnostic metrics, analyses and candidate decisions. It launches GPU jobs through `scripts/auto_launch.py` and continues without `NEEDS-INPUT` until a stop rule fires. Held-out test evaluation stays Human-directed.
- **Design choice DC-A1 (threat model A):** the lead is a trusted research collaborator. No architecture is added against a malicious lead: no separate runner account, no tamper-proof ledger, no hash chain, no re-attestation. The mode's controls guard against mistakes and drift (fail-closed boundary checks), separate GPU execution from robot operation for the job process (OS-enforced sandbox), and keep every experiment traceable. A control that existed only to resist the agent is not kept in this mode (DC-A2). The job sandbox confines the experiment process, not the lead (DC-A3).
- **Relaxed or removed in this mode** (table in `docs/AUTONOMOUS.md` §2): human launch (D-012); `NEEDS-INPUT` per iteration; per-run root seal (replaced by a user-owned read-only export); root-owned per-line budget ledger (replaced by a user-owned ledger appended by the tool under `flock`); human-pasted packet identity; the hold-for-human rule for the tool's own unfinished RUNs (the tool finalizes them from its receipts); a per-change code review gate on the editable surface (replaced by deterministic boundary checks and a bounded cross-model research discussion); "never change metrics" (diagnostic metrics are free, primary metrics frozen); the D-031 limits (replaced by the grant's).
- **Kept:** the contract, frozen-file, editable-surface, gitlink, argv-template, seed and env checks (reusing `contract_check` functions); the root-owned approval and expiry; the validation/test split rule; `exp_audit.py` and `redact.py`; the researcher's GPU processes untouched; local-only git; no hardware. The Human-directed tools keep their installed bytes.
- **Single GPU:** one GPU job at a time on the host (host lock held by the run's supervisor until the job exits). GPU-hours = job wall time. No per-run time cap: a run reserves the remaining budget (or the lead's optional `--max-s` + grace) and is stopped when that is used up; the grace period is paid from the budget. Consume = measured. Training and GPU evaluation share the ledger. CPU work continues during a job.
- **Job sandbox:** `bwrap` with a new network namespace (loopback only), GPU device nodes only (plus grant-listed extras), read-only root, writable job directory and grant-listed caches. Its options come from the tool and the grant, never from the lead.
- **Research loop:**
  - each iteration records, before its run: the problem and prior insight, the hypothesis, its theoretical or physical rationale, the changes, the metrics (primary and diagnostic), and the predictions with acceptance and rejection criteria;
  - after the run: multimodal analysis (curves from TensorBoard event files, time series, video frames as images), then one bounded cross-family research discussion (`review_run.py --kind discussion`, at most one follow-up round), then the lead's decision with reasons;
  - a failed or refuted experiment is a result: every iteration records a hypothesis verdict and an insight, not only keep or discard.
- **Verified tool support (2026-12-22):** stdlib decoding of TensorBoard scalar events (real file); frame images read by Claude (Read) and by Codex CLI 0.178.0 (`exec -i`); neither accepts video directly.
- **Why:** the human's direction (2026-12-14) named agent-launched, budget-constrained experiments as the next step, conditioned on an isolated runner without hardware access, passing fixtures, and a separate decision. The job sandbox, the `F-AUTO-*` fixtures and this record answer those conditions under threat model A. The 2026-12-22 direction asks for an autonomous research harness, not an experiment runner, and for removing protections that do not serve the research.
- **Cost if wrong:** a trusted lead that errs can spend the campaign budget on poor candidates (bounded by the grant) or misread results (mitigated by discussion, disclosure of every run, and Human-directed confirmation). A job that needs network access cannot run in this mode.
- **Tests:** `evals/fixtures/README.md` §Autonomous mode (`F-AUTO-*`).
- **Amendments during implementation (Phase 2, lead, 2026-12-22; under the human's Phase 2 instructions):**
  - *Budget is charged by execution time.* A finished run counts its measured time, an open run its reservation. The Human-directed rule (the larger of reserved and declared) exists because a person declares the time; here the supervisor measures it, so keeping it would charge reservations instead of execution time.
  - *No harness analysis code.* The planned stdlib TensorBoard decoder (`tb_scalars.py`) is dropped: analysis and plotting run in the project's environment with its own tools; a missing library is an L1 install request. Open item O-2 is closed.
  - *Discussion evidence pack.* `review_run.py --kind discussion --evidence-dir` gives the partner the raw evidence (pre-registered record, metric table, curves with data, time series, frame sheets, diff, campaign digest) and the lead's draft as a separate file read last, so its judgment does not depend on the lead's interpretation.
  - *No per-run cap (researcher, after Phase 2).* Real training takes an hour or several, so the grant has no `max_wall_s`. The campaign keeps its GPU-hour and run budgets; each run's scale and stop condition are the lead's decision, its expected duration is planning information, and a run reserves the remaining budget (or `--max-s` + grace for a feasibility study) and is stopped when that is used up. An interrupted run is charged from its start to its finalization, at most its reservation. The toy campaign's short runs are not a harness limit.
  - *Wall-time enforcement.* The supervisor enforces the limit itself (SIGTERM to the job at L − `kill_grace_s`, SIGKILL at L − 1 s, where L is the reservation in seconds; kernel teardown past L cannot be bounded from user space and is charged as measured); the sandbox runs with `--as-pid-1` and `--die-with-parent`, so a free GPU lock means no harness job is alive. `finish/1` drops the separate `signaled` state.
  - *`auto_launch.py exec`* runs the same sandbox without a campaign (≤ 900 s, holding the GPU lock) for the sandbox probe and D-031 checks.
- **Amendments after the toy-campaign E2E (lead, 2026-12-23; under the human's protection-policy rationalization instructions):**
  - *Review gate at final acceptance.* `review_check.py` is required for the final acceptance and a formal deployment, not before an approved, limited test install (the E2E ran after AU9 approved, with the gate refused for a record error; `review-rounds/D040-P2.gate-deferral.json`). The gate itself is unchanged.
  - *Mechanical review fields are prefilled.* `review_run.py` gives the reviewer `review-prefill.json` (round, target, families, previous digests, diff base, project-rules binding, id, extra-round reason) and computes `prior_findings_to_assess` from the previous review exactly as the gate does (open BLOCKING/MAJOR only). Right after publication it checks the record against the review/1 rules and the prefill and reports `record_check` apart from code findings. This removes the cause of the AU5 gate refusal (a hand-written `prior_findings` that listed MINOR findings) without changing `review_check.py`. MINOR findings alone give verdict `approve`.
  - *Discussion proportional to what the result can change.* Replicates of an already-discussed setup reuse that discussion; infrastructure failures and feasibility checks are not discussed; adoption or a change of direction always is. The campaign-level discussion runs only when the claim spans iterations. Reasons are recorded.
  - *The analysis directory is the evidence pack.* Analysis outputs are written under the pack's names in `analysis/I<n>/` and passed with `--evidence-dir` directly; the lead adds only the pre-registration, the diff, a short digest and its draft. Raw series stay next to their plots. In the E2E, one discussion took 1.5–2 min and about 37k new input tokens (the rest cache reads); the cost was the lead's copying and renaming.
  - *Not added:* a disk-usage hard bound, new protections, or approval steps.
  - *Final review fixes (AF1, AF2).* One campaign directory per campaign (the lead store's), expiry checked again by the supervisor with a 60 s start margin, grant devices limited to resolved GPU and render character devices, interrupted charges never below the true elapsed time, and a claimed arm's runs all on val in the audit. These make existing D-040 guarantees hold; none is a new protection.
  - *Researcher amendments (first campaign, 2026-12-23).* The researcher may change the design during a campaign without a new approval when the change stays inside the installed approval and grant (seeds from its list, its split, budget, frozen files and evaluator), for example running every candidate on one seed for training efficiency. The lead records it verbatim in `campaigns/<C>/AMENDMENTS.md` before the next run and lists it in the report. A single-seed design trains the baseline on that seed too, so comparisons stay paired, and keeps the multi-seed baseline only for the noise band. No tool changes.

### D-041 Operational efficiency and agent roles (proposed by the lead, accepted by the researcher 2026-12-23)
- **Since D-042 (2026-12-27):** the decision stays in force. Its autonomous-only items are inactive: `install_campaign.py` (removed), "autonomous candidates keep D-040 P8", the `test_auto_launch` and `install_campaign` verification items, and the note on campaign C001. Roles, tiers, proportional review and verification, the review prefill and record check, `draft_approval.py`'s `check_entry()`, per-actor and per-kind usage, and worker local commits are unchanged.
- **Problem.** The lead carried design, implementation, verification, runs, analysis and records alone. Small changes got full review cycles. Review chains were refused for record-format errors found only at the final gate. Approvals needed hand edits by the researcher. A first campaign run failed on a command path that the integration probe never exercised.
- **Roles.** Claude Code is the research lead: direction, experiment design, runs, decisions and reports. Codex is developer and research partner: it implements delegated Standard work with its unit tests, analyzes results with a lens of its own, and reviews Claude's work. The lead keeps a change when delegating would cost more than doing it. Agents communicate through the existing file channel and Herdr; no orchestrator is added.
- **Proportionality.** Verification follows the tier table in the `implementation` skill. A round 3 review only for a real unresolved BLOCKING/MAJOR defect. BLOCKING/MAJOR is reserved for real defects; style, wording, unrealistic scenarios, deliberately absent guarantees and adopted design choices are at most MINOR. Autonomous candidates keep D-040 P8 (no code review gate). The full suite runs when shared runners, interfaces, protections or core validators change.
- **Code (small):**
  - `review_run.py` refuses a round 2+ whose previous review or disposition fails the gate's own record validators (`validate_review`, `validate_disposition`, the disposition bound to that review).
  - `draft_approval.py` applies `sealed_entry`'s own argument rules to the approved command, rendered as at run time, and checks that its script and roots exist in the commit.
  - `usage_record.py summary` adds per-actor and per-kind totals (implementation, review, discussion).
  - `install_campaign.py` installs approval and grant with one researcher sign-off, using the existing validators; it never overwrites and grants no standing sudo.
- **Kept.** Hardware isolation, the single GPU and the researcher's processes, splits, frozen inputs, the evaluator and metrics, recorded failures, budgets and stop rules, root-owned approvals, the review gate, fresh reviewer sessions.
- **Worker local commits (researcher's decision).** Codex asked for approval of `git add` and `git commit` in its pane, because its sandbox keeps `.git` read-only, so delegated work waited for the researcher. Now a worker checkout carries project rules, untracked: `<checkout>/.codex/rules/worker.rules`, from `skills/file-channel/codex-worker.rules`. The rules allow exactly these two prefixes. They load only because that checkout is a trusted project and the worker starts there (`file-channel` step 0). The user-level rules are unchanged.
  - Checked on Codex 0.180.0: `.codex/` and `.git/` are read-only in the workspace-write sandbox, so the worker cannot edit its rules, hooks or git config. `codex execpolicy check` leaves `git push`, `git -c ... commit`, `sudo ...` and `git config ...` unmatched, so they keep their prompts.
  - Reviewers run in `review_run.py`'s fresh temporary workspace, untrusted and read-only, and never see these rules. Acceptance is unchanged: `channel_accept.py` re-runs every check on the submitted commit.
- **Verification status (design accepted; implementation verification is tracked separately).**
  - Done:
    - unit tests of every changed module (review_run 64, usage_record 13, experiment_tools 33, install_campaign 15, harness_generic 5) and of their direct users (review_check 70, channel_accept 37, contract_check 76, parallel_checks 17, review_git 5, sealed_entry 18, auto_launch `-k Discussion` 3);
    - mutation checks of `check_previous`, `check_entry` and the installer's pins;
    - an installer dry run on a real approval draft into a temporary store;
    - T045, a delegated task the worker committed itself without a prompt, accepted through `channel_accept.py` (`final: true`). It also added the missing installer test for the grant's `approval_sha256` re-check.
  - **Not run yet:**
    - the full `test_auto_launch`: passed on 2026-12-24 at ece5ada (47 tests), run at a C001 iteration boundary with the GPU idle and no campaign job live, without bypassing the lock. Every other module passed on 2026-12-24 at 70cc709 (11 modules, 353 tests: channel_accept 37, contract_check 76, experiment_tools 33, harness_generic 5, install_campaign 15, parallel_checks 17, review_check 70, review_git 5, review_run 64, sealed_entry 18, usage_record 13);
    - a real privileged install with `install_campaign.py` (sudo into `/var/lib/research-approvals`): first real use at the next campaign sign-off.
  - Pushed on 2026-12-24 at the researcher's request; the full harness suite has passed (400 tests). Open: a real privileged install with `install_campaign.py`, at the next campaign sign-off.
  - The running campaign C001 keeps its contract, approval, grant, budget, incumbent and records. Harness changes reach it only at an iteration boundary, after a compatibility check.

### D-042 Autonomous Research Mode removed (researcher, 2026-12-27)
- **Decision:** remove D-040 Autonomous Research Mode. Its value for autonomous reward shaping did not justify the harness complexity and upkeep it added. Selective removal at the current head, not a rollback to before D-040: later shared work (D-041, review prefill and record check) stays.
- **Removed:** `scripts/auto_launch.py` (grant drafting, campaign launch, supervisor, job sandbox, GPU lock, campaign ledger, recovery, `exec`), `scripts/install_campaign.py`, their tests, `docs/AUTONOMOUS.md`, skill `autonomous-research` (loop, iteration and report templates), `exp_audit.py --auto-ledger` (the file is back to its pre-D-040 content), the `autonomy/1`, campaign-ledger, `finish/1` and `iteration/1` records, the L0-auto permission level and the lead's campaign launch exception, contract §6, PROTECTED_OPS §2b (grant install), and the `F-AUTO-*` fixtures.
- **Kept and generalized:** `review_run.py --kind discussion`, CLI and runner guarantees unchanged (fresh process, exact commit and tree, sha256-bound inputs, `--evidence-dir`, images attached, create-only `discussion/1` with a `review-run/1` manifest of kind `discussion`, rounds 1–2). The procedure moved to `skills/research-discussion/` (`PARTNER.md` for the partner, `SKILL.md` for the lead, the request and result templates). `discussion/1` keeps its fields: `iteration` now takes any subject label (`[A-Za-z0-9][A-Za-z0-9._-]{0,63}`; old values still pass), `hypothesis_assessment` adds `not-applicable`, proposal kinds add `math` and `direction`. A discussion needs no campaign or iteration and covers results, hypotheses, algorithm designs, derivations and research directions. It is advisory, never an acceptance gate. Fixture F-AUTO-DISC-1 is now F-DISC-1 (`tests/test_discussion.py`).
- **Unchanged:** Human-directed research (contract, experiment loop, protected launch path, budget, approval, audit), math verification, D-030 and D-031 as written in `AGENTS.md` (`timeout -k 10 900`, GPU checked first; the D-031 path never depended on `auto_launch.py exec`, which only shared the campaign GPU lock), D-038/D-039 review trust model and gates, D-041 except its autonomous-only items, the file channel, Herdr and session recovery, token observation. The protected tools `contract_check.py`, `research_launch.py` and `sealed_entry.py` are byte-identical.
- **Records:** decision history, review records, experiment results, checkpoints and campaign records are not deleted. No campaign was active at removal (no campaign directory, no supervisor process, no installed grant). Root-owned approval records and external research repositories were not touched.
