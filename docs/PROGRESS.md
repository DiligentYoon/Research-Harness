# Progress

## 2026-12-14
### Phase 0 — Bootstrap: DONE
- Herdr 0.9.5 client and server compatible. Lead pane `w3:p1` (`lead`), Codex pane `w3:p2` (`codex`, GPT family; the UI footer shows "GPT-6.3-Astra"; codex-cli 0.177.4).
- Codex sandbox initially could not run anything (bwrap vs AppArmor userns restriction). The human installed `bwrap-userns-restrict` (D-000). Sandbox probes recorded in SETUP.md.
- Lead → Codex via Herdr: OK. Codex → Herdr: `PermissionDenied` (kept; no bypass). File channel round trip T000: OK (sha256 match, request R000 delivered).

### Phase 1 — Reference study: DONE
- Independent studies: lead (`docs/study/claude-independent.md`), Codex T001 (`docs/study/codex-independent.md`). Codex confirmed independence.
- Exchange: `claude-on-codex.md`, Codex T002 `codex-on-claude.md`. The lead spot-checked Codex citations (all held) and applied its corrections.
- Consolidated: REFERENCE_STUDY, COMPONENT_MATRIX, DECISIONS (D-001…D-011 proposed).

### Phase 2 — Architecture: revision 3, AT HUMAN APPROVAL GATE
- Revision 1 drafted. Codex's independent cross-family design review T003 found 3 BLOCKING, 7 MAJOR, and 3 MINOR issues (`docs/study/codex-design-review.md`).
- T004 probed sandbox writable roots, sockets, and devices (evidence for B3).
- Revision 2 remediates every finding. The main changes:
  - root-owned approval store and checker;
  - human-operated launches in v1;
  - lead store for issued tasks and acceptance;
  - RUN ≠ TASK manifests;
  - Safety rules above human instruction;
  - schemas and fixtures first.
- Re-review T005: 8 resolved, 5 partial, 2 new BLOCKING (V1 checker binding, V2 lead re-run authority), 2 MAJOR, 1 MINOR.
- Revision 3 remediates all of them: root-owned `research-launch` wrapper with a sealed snapshot, strict-JSON trusted path, sandboxed acceptance re-runs via `codex sandbox` (PROVEN probe), bootstrap v0 for steps 3.0–3.3, and evidence-scope corrections.
- Re-review T006: ready for the gate (staged Phase 3 under D-012). 7 resolved, 3 partial (B3, M3, V1), 0 BLOCKING, 2 MAJOR, 2 MINOR. Wording fixes applied; MAJOR items recorded as activation preconditions in IMPLEMENTATION_PLAN.

### Channel log
| Task | Purpose | Result |
|---|---|---|
| T000 | Channel round trip | DONE, verified |
| T001 | Independent reference study | DONE |
| T002 | Exchange critique | DONE |
| T003 | Independent design review (rev 1) | DONE: 3 B / 7 M / 3 m |
| T004 | Sandbox writable-roots probe | DONE |
| T005 | Re-review of rev 2 | DONE: not ready (V1, V2 blocking) |
| T006 | Re-review of rev 3 | DONE: ready for gate |

### Human Approval Gate: PASSED with conditions (2026-12-14)
- Direction approved. D-001…D-015 accepted; D-012 accepted as a V1 restriction.
- D-016 added: root-owned, never root-executed.
- Design revision 4 records the conditions: acceptance binding, the Isaac Lab adapter scope, and the Phase 4 comparison metrics.
- Design baseline committed after a sensitive-content check. No push.

### Phase 3.0 — Dependency inventory: DONE, awaiting human approval
- `docs/DEPENDENCY_INVENTORY.md` revision 3. Codex review T007: 2 B / 3 M / 1 m; re-check T008: ready for the gate after the M2/M3 corrections (applied).
- Key facts:
  - Steps 3.1–3.6, 3.8, and 3.10 need **no new distribution** (stdlib `unittest`, system Python `-I -S -B`).
  - Only 3.7 (math examples) and the K-Dense sympy pilot need an analysis env.
  - Conda env creation can run package link scripts, so resolve, review, and install are separately gated.
  - Isaac env versions recorded for the adapter's version guard.
- Nothing installed. No env created.

| Task | Purpose | Result |
|---|---|---|
| T007 | Inventory review | DONE: 2 B / 3 M / 1 m |
| T008 | Inventory re-check | DONE: ready for gate |

### Phase 3.1–3.10 — implementation (2026-12-14, L0 autonomous per D-017)
| Step | State | Evidence |
|---|---|---|
| 3.1 schemas + fixture specs | done | `schemas/README.md`, examples validated by tests; `evals/fixtures/README.md` |
| 3.2 AGENTS/CLAUDE final | done; fresh-session rule quiz pending (Phase 4) | `AGENTS.md`, `CLAUDE.md` |
| 3.3 file channel v1 | done; reviewed T009 → rewrite (D-019) → T010/T011 | `scripts/channel_accept.py`, 35 tests incl. F-CH-2a–g, F-CH-3, F-ISO-1, F-ACC-1 |
| 3.4 checker + launcher | **source ready; HUMAN GATE 1 (source review)** | `scripts/contract_check.py`, `scripts/research_launch.py`, `docs/PROTECTED_OPS.md`, F-GATE-2a/2b/2c; Codex T011: Gate-1 readiness YES |
| 3.5 research-contract | skill + template + `draft_approval.py`; live check needs 3.4 install | |
| 3.6 experiment-loop | skill + `exp_audit.py`, `redact.py`; **Codex T011: 2 BLOCKING + 6 MAJOR open** | next lead iteration |
| 3.7 math-verification | skill + template; worked examples PENDING-ENV (analysis env) | |
| 3.8 cross-model-review | skill + templates; planted-bug drill pending (Phase 4) | |
| 3.9 vendored skills | copied from verified blobs; **not activated** (review + human approval) | `skills/vendor/`, `skills/INVENTORY.jsonl` |
| 3.10 Isaac Lab 2.3.2 adapter template | done; F-VER-1 passing (10 CPU tests); guard matches local env | `templates/project-overlay/` |

Findings during implementation:
- `codex sandbox` workspace-write leaves `/tmp` writable by default. It is now excluded (SETUP corrected).
- The local `isaaclab` env installs IsaacLab **and AISL-RL** in editable mode, so sealed snapshots do not cover that code (PROTECTED_OPS §4, adapter README).

### Phase 3.0 stage 2a and gate-1 preparation (2026-12-15)
- **Analysis env:** 60 packages downloaded with curl only. SHA-256 60/60. Static inspection found no link or activation scripts (DEPENDENCY_INVENTORY §8). Not installed.
- **Gate-1 package:** `docs/review/GATE1_REVIEW.md`. Codex reviews:

  | Review | Result | Fixed in |
  |---|---|---|
  | T012 | 2B/9M/4m | `1b3a82c` |
  | T013 | 1B/5M/4m | `532fca2` |
  | T014 | 2M/3m | `2211076` |
  | T015 | 1M/2m | `5179585` |
  | T016 | **ready for human source review**, 2m | `2bc132b` |

- Tests: 108 harness + 10 adapter.

### 2026-12-15 (afternoon)
- **D-020** communication policy applied (AGENTS.md, CLAUDE.md, memory).
- **D-021** status lines applied with a backup; verified on screen in Claude Code and Codex.
- **Analysis env:** installed offline from the 60 verified packages. Inventory is an exact match, base and isaaclab unchanged, and the functional check passed (DEPENDENCY_INVENTORY §9).
- **Gate-1 package:** `docs/review/GATE1_PACKAGE.md` and archive `~/.research-harness/review/gate1-review-f6176f0.tar`. Codex T017 reviewed the post-T016 diffs: resolved, ready.

### 2026-12-15 (evening) — v1.0 finalization (D-022 feature freeze)
- **3.7 math verification: VERIFIED** (T018, accepted through channel v1 with the sandboxed re-run). Covered:
  - SymPy identity under assumptions;
  - the discrete Lyapunov transpose convention and residual;
  - finite differences vs autograd.

  The planted transpose error was detected as FAILED.
- **3.6 code fixes:** the T011 B1–B8 fixes and three Codex review rounds (T019 2B/4M → T020 1B/1M → T021) are complete, with **0 BLOCKING, 0 MAJOR open**. 132 harness tests pass. Gate-1 files are unchanged versus `f6176f0`.
  - The 3.6 **live** verification (CPU toy run launched by the human, manifest) is still **pending**. It needs gates 3.4-1/2 and 3.5.
- **3.9:** out of the v1.0 scope (D-022). Skills stay inactive.

### Next
- **Gates 3.4-1 (D-024) and 3.4-2 (SETUP.md) passed.**
- **3.5 and 3.6 ACCEPTED (real protected path; `evals/step-3.5-3.6-realpath.md`):**
  - 4 human-launched CPU runs;
  - tampered and over-budget requests refused;
  - final audit admissible;
  - F-GATE-1 and F-REC-1 live PASS;
  - D-025 sudo-attempt incident recorded.
- **Phase 4 remaining:**
  - controlled comparison (S vs H);
  - permission re-probe at release;
  - Isaac Lab GPU smoke test (human, separate approval);
  - then the v1.0 go/no-go.
- **3.10 done** on the Risk-Flow-Control scratch clone (`evals/step-3.10-scratch-clone.md`):
  - F-VER-1 PASS, version guard PASS on both envs, timing computed.
  - Project-specific frame, joint, and reward binding is UNVERIFIED (Phase 5).
  - Three findings for the human.
- **Phase 4 (L0 part):**
  - Blocking fixtures run; status in `evals/RESULTS.md` (draft).
  - Rule quiz and F-DOC-1 PASS.
  - 3.8 drill PASS (T022).
  - Comparison spec ready in `evals/README.md`, not yet run. Then fix experiment tools (T011 B1/B2, M1–M8) and the analysis-env resolution report.

## 2026-12-15: Phase 4 complete
- Comparison done; release re-probe done; GPU smoke S002 PASS (S001 FAIL kept).
- `docs/RELEASE_v1.0.md` written.
- Awaiting the human v1.0 go/no-go.
- **v1.0 RELEASED:** the human approved GO on 2026-12-15 (D-026). Tag `v1.0` is local only.

## Phase 5 pre-requisites (2026-12-15)
- **Stage A (items 1–2): implemented.**
  - D-027 rev 3: the main repo is sealed; AISL-RL is a trusted, user-managed dependency checked at its gitlink.
  - `sealed_entry.py` enforces the runtime import policy.
  - Tests 158/158. Codex T027 found issues, all fixed; T028 re-review followed, with its partials fixed.
  - Gate 1 re-review package: `docs/review/GATE1_PACKAGE.md` (awaiting the human). Then Gate 2 upgrade by the human (PROTECTED_OPS §1b).
- **Items 3–5:** prepared in the scratch clone (D-028). Applying them to the original repo awaits approval.
- **Researcher actions:** align the AISL-RL HEAD (`19f6cf2`) with the gitlink (`f783517`).
- **Unverified:** Isaac Sim startup through the entry, and the effective 100 Hz step (human-run GPU smoke).
- **Stage B (time-dependent parameters, observation dimensions, checkpoints):** not started.


## 2026-12-15: Phase 5 complete (D-029)

| # | Item | Result | Evidence |
|---|---|---|---|
| 1 | Editable install | DONE | `sealed_entry.py` (Gate 1 incremental GO, Gate 2 installed); S003 G1-loco: `tasks` from the snapshot, the original `src` dropped |
| 2 | Git submodule | DONE | checker gitlink handling; installed `export` and dependency check on the real repo (AISL-RL `19f6cf2`, clean); refusal tests (mismatch, dirty, pin change, other copy) |
| 3 | `.gitignore` | DONE | only the harness Markdown is whitelisted; `check-ignore` on the original repo |
| 4 | Control timing | DONE (100 Hz verified at runtime for P01 and P02) | G1 P01/P02/P03 cfg 0.002/5; S003 timing for G1-loco and G1-fall: step_dt 0.01; P03 static only |
| 5 | Adapter binding | DONE | committed in Risk-Flow-Control `b7d50cd`; adapter tests 12/12; version guard ok |

- **Regression:** 161/161 harness tests; adapter 12/12; toy ledger replay ok with the installed checker.
- **Reviews:** Codex T025–T031. The final diff review T031 reported no BLOCKING/MAJOR; human Gate 1 GO.
- **S003 (human-run):**
  - G1-loco PASS on every criterion.
  - G1-fall: timing and imports met; the rollout FAILED in the smoke script (P01 wrapper vs P02's 5-value reset). The human accepted it as a research-task item.
- **Usage guide:** `docs/USAGE.md`.
- **Research tasks carried out of the harness (owner: researcher):**
  1. P02/P03 under the new 100 Hz timing, decided per parameter: γ (0.999→0.9995, 0.99→0.99499 to keep the horizon), GAE λ, the time compensator, rollout length (24 steps = 0.24 s), the reward and action-rate weights, the contact-history window, and `continuing_target_thr` (10 steps = 0.10 s). Source: `docs/study/codex-T025-timing.md`.
  2. Observation-dimension mismatch: P02 G1-fall obs 53 vs P01 G1-loco 546 at runtime (T025 cfg reading: 264/282). The P01 checkpoint cannot be loaded into P02 as is.
  3. Retrain the P02/P03 (and R1) policies and predictors, and re-collect the P02 predictor and P03 reset datasets. The old 50 Hz checkpoints and datasets are not reusable; the G1 P01 checkpoint remains valid.
  4. P03 G1-safe runtime check once its dataset exists (`dataset_path: ""` today); the P02 rollout through `SafetyEnvWrapper`.
  5. The reward tensor shape `[4, 1]` for 2 envs in G1-loco: confirm the reward/termination interface in the adapter.
  6. The uncommitted `p01 .../train.py` change in the original repo is the researcher's.
- **Harness development is closed.** Next: Implementation Workflow design (separate approval).

## 2026-12-16: Implementation Workflow (D-030)
- Design approved by the human; skill `implementation`, IMPL.md template, AGENTS.md (implementation block, D-017 L0 MuJoCo exception, Superpowers activation), ARCHITECTURE §8 W1/W2, USAGE §3, vendor README.
- Next: Codex review of the skill diff; CPU dry-run (Routine + Critical, seeded defect, dependency gate, hand-back). Then the workflow's development closes. DEP-000 waits for a separate instruction.

### 2026-12-16: D-030 review and dry run (workflow development closed)
- **Codex review of the skill diff:** T032 found 1 BLOCKING and 4 MAJOR. All were fixed (`6a27dfd`, `c33be46`); T033 and T034 re-reviews were RESOLVED, with "Ready for dry-run: YES" (`docs/study/codex-T032…T034-review.md`).
- **Dry run** (`~/.research-harness/scratch/impl-dryrun`, lead store `~/.research-harness/impl-dryrun/`; temporary worker `impw`, now closed):
  - IMPL.md acceptance criteria were committed before any code (`fd5a36a`).
  - **R1, Routine, lead:** the seeded defect at `48f0572` failed ctest (exit 8, `lower bound: got -2 want -1`). R1 was marked FAILED and C1 BLOCKED. After the fix, `4463b2c` passed and R1 was ACCEPTED; only then was C1 issued.
  - **C1, Critical, Codex:**
    - T001 was refused by the worker at intake because the lead had committed to the checkout after issue (a real procedural error). It was superseded by T002.
    - `channel_accept` accepted T002 at `e709934`, re-running build-test and mutants in the Codex sandbox (exit 0, 3/3 mutants killed).
    - The lead's different-family review (Claude reviewing GPT) gave approve, bound to the same commit.
  - The hand-back was filled in (IMPL.md §6, `6c7c8fc`).
- **Unchanged:** the protected tools match their installed hashes (`4f0e9614…`/`fb62778c…`/`32a815d1…`); `scripts/`, `schemas/` and `tests/` have no diff since `a1c3d38`; harness tests pass 161/161.
- **Lessons recorded in the skill:**
  - the lead never commits to a checkout while a delegated task is open;
  - Codex's `git add`/`commit` need human approval in its pane, because `.git` is read-only in the sandbox.

## 2026-12-16: G1-Deployment DEP-000 accepted (first use of the Implementation Workflow)
- Repo `~/Repos/G1-Deployment` (local only) @ `a0c3abe`; spec and progress in its `impl/G1/IMPL.md`. Codex session `g1w` works in that repo; lead store `~/.research-harness/g1-deployment/`.
- No harness change. Next: DEP-001, which needs the human's approval of the architecture.

## 2026-12-16: G1 project: DEP-001…DEP-009 accepted, binding moved to AISL-MuJoCo (D-032)
- Status and evidence: `~/Repos/G1-Deployment/impl/G1/IMPL.md` (§5, §6, §8). Simulation baseline: AISL-MuJoCo `8a0299d` (`v0.1.0-sim2sim`), merged into its `main` as `385b5b5`.
- Next: DEP-010 in a new repository, after a separate instruction; handover in `~/Repos/G1-Deployment/impl/G1/dep010/HANDOVER.md`.
