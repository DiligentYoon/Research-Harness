# Implementation Workflow: minimal-change design (proposal, D-030 draft)

Status: PROPOSED (2026-12-16). Awaiting the human decision. Nothing below is wired into the harness yet.

## 0. Finding: most of this exists already
The harness already has an implementation path: ARCHITECTURE §8 **W1 Engineering change**, the file channel (task/1, result/1, `channel_accept.py`), W4 cross-model review, and the vendored Superpowers engineering skills. What is missing is small:
- a single written procedure that orders the steps (requirements → acceptance criteria → … → integration);
- a tier rule saying when Codex and cross-family review are needed;
- a target-repository rule (work happens in the bound project repo, never in the harness);
- a hand-back format for the Research Workflow (W2 step 3);
- a decision on the vendored Superpowers skills, which are copied but **NOT ACTIVE** (vendor/README.md).

So the design is: **generalize W1 into the Implementation Workflow, documented by one new skill.** No new CLI, schema, scheduler, runtime, or protected-tool change.

## 1. Reused components (unchanged)
| Component | Role in the Implementation Workflow |
|---|---|
| Herdr, lead/codex roles (AGENTS.md) | Same agents, same delegation |
| File channel v1, task/1, result/1, `channel_accept.py` | Delegated Standard/Critical tasks; acceptance records in the lead store |
| `cross-model-review` skill + templates | Critical-tier review, verdict bound to commit/tree |
| `math-verification` skill + analysis env | Algorithm/derivation checks (RAPPO, MAPPO, predictor math; PD, frame and quaternion conversions) |
| Superpowers TDD, systematic-debugging, verification-before-completion, receiving-code-review | Engineering discipline inside each task (see §6 Q2) |
| Lead store `~/.research-harness/<project>/` | Issued tasks, acceptances, rejections |
| `docs/USAGE.md` §1–§3, §5 | Session start, binding, recovery |
| Protected path (contract_check, research_launch, sealed_entry) | **Only** for research experiments. Not used by implementation |

## 2. Common procedure (skill `implementation`)
One file per implementation unit in the **target repo**: `impl/<ID>/IMPL.md` (template below). Small Routine tasks skip the file: the commit message carries the acceptance line.

1. **Requirements.** Inputs, constraints, fixed decisions from the human; what is out of scope.
2. **Reference study.** Official/existing code first. Record URL + commit + path. Reuse prior studies by link; do not repeat them.
3. **Design & spec.** Interfaces, units, frames, timing, failure behavior. Only as much as the task needs.
4. **Decomposition.** Task table. Each row: ID, scope, tier, dependencies, **acceptance criteria and verification method written before coding**.
5. **Implement.** TDD where testable. One code writer per checkout.
6. **Verify & review.** Run the declared checks; record command, exit code, commit. A check that was not run is `NOT RUN`, never PASS. A test must be shown to fail without the change (or on a seeded defect) when it is the main evidence.
7. **Accept & integrate.** Acceptance per tier (§3). A task whose dependents are pending cannot be bypassed: dependents start only after it is accepted. Failure → fix → re-verify, same ID for lead work; a new task ID with `parent` for delegated retries (file-channel rule).

Escalate to the human (`NEEDS-INPUT`) only for: a change to a human-fixed requirement or the agreed architecture, an L1 action, or a research-critical surface.

## 3. Tiers and acceptance
| Tier | Examples | Who | Acceptance |
|---|---|---|---|
| Routine | Rename, build fix, docs, config plumbing, small test | Lead alone | Checks pass, recorded in IMPL.md or the commit message |
| Standard | A module with clear spec (MJCF loader, ONNX wrapper, logger) | Lead or Codex via file channel | Lead checks pass; delegated work via `channel_accept.py accept` |
| Critical | Algorithm math, core interfaces, concurrency, real-time loop, hardware command path, safety limits, obs/action mapping vs training | Author + **different-family** reviewer | Standard acceptance **plus** cross-model-review `approve` bound to the same commit/tree; math steps VERIFIED where claims depend on them |

The lead assigns the tier in the task table. Raising a tier is free; lowering a Critical item needs a stated reason in IMPL.md.

## 4. Repository binding
- The harness holds procedure only. Project code, CMake, MJCF, configs, and tests live in the target repo.
- **Standalone:** a dedicated repo (`~/Repos/G1-Deployment`), created at DEP-000. Its `AGENTS.md` = the harness overlay section + project specifics (build/test commands, reference pins, hardware boundary). Codex runs in that repo; the lead store is `~/.research-harness/g1-deployment/`.
- **Research sub-task:** the research repo itself (e.g. RAPPO in Risk-Flow-Control). No new repo.
- No remote creation or push without approval (unchanged L1).

## 5. Research Workflow link
- W2 step 3 ("Implement: W1 through acceptance only") becomes "Implementation Workflow through acceptance only".
- Input from W2: the fixed algorithm/equations (derivation ledger ref), the contract digest if one exists, frozen surfaces that must not change.
- Hand-back (`IMPL.md` §Hand-back): changed sources (commit, files), the reason for each change, checks with results, review verdict and relation, acceptance status, limitations and `NOT RUN` items.
- Training performance and hypothesis claims stay in W2 (contract, sealed runs). An accepted implementation is not evidence for a research claim.

## 6. Changes to the harness (all L0 except where marked)
| File | Change | Size |
|---|---|---|
| `skills/implementation/SKILL.md` | New: §2–§5 above, compact | ~50 lines |
| `skills/implementation/templates/IMPL.md` | New: Requirements · References · Design · Tasks (tier, AC, verification) · Evidence · Hand-back | ~40 lines |
| `AGENTS.md` | Add an "Implementation work" bullet block (skill name, tiers, target-repo rule) | ~6 lines |
| `docs/ARCHITECTURE.md` §8 | W1 renamed and pointed to the skill; W2 step 3 wording | ~8 lines |
| `docs/USAGE.md` §3 | Pointer to the skill | ~3 lines |
| `docs/DECISIONS.md` | D-030 | |
| `docs/PROGRESS.md` | Entry | |

Dry run after approval (CPU, L0): a toy Standalone unit in a scratch repo under `~/.research-harness/scratch/impl-dryrun/` with one Routine and one Critical task (e.g. a small C++ PD-torque function with a CMake test and a deliberately seeded defect that the test must catch), delegated to Codex through the channel and reviewed cross-family. Records whether acceptance blocked the dependent task while the first was failing.

### Questions for the human
- **Q1 — CPU MuJoCo during implementation.** D-017 lists "simulator launches" as L1. G1 work needs frequent headless MuJoCo tests (DEP-004, -009). Proposal: headless, CPU-only MuJoCo runs with a time limit, loopback-only DDS, and no robot network interface are L0 implementation tests. GPU/Isaac runs and anything on the robot network stay human-launched.
- **Q2 — Superpowers activation.** The four engineering skills are vendored and reviewed against overrides but not active. Proposal: activate test-driven-development, systematic-debugging, verification-before-completion, receiving-code-review (overrides in vendor/README stay; using-git-worktrees stays inactive; helper scripts stay inert). Alternative: keep them inactive and only cite their text.
- **Q3 — Dependency installs for G1-Deployment** (DEP-003) stay L1 and are requested as one inventory: MuJoCo (C), unitree_sdk2 (+CycloneDDS), ONNX Runtime (CPU), Eigen, yaml-cpp, a test framework. Present host: cmake 3.28.3, g++ 13.3, pkg-config; no Eigen, no SDK2. Approve the approach (pinned versions + hashes, user-local prefix `~/.local/g1-deps` or vendored source, no sudo)?

## 7. G1 Deployment roadmap (first application)
Fixed: C++17/CMake; unified controller + separate MuJoCo simulator; SDK2/DDS; ONNX Runtime; same controller for Sim2Sim and hardware; physics/PD 500 Hz, policy 100 Hz (decimation 5); robot/actuator config from the training env; references unitree_mujoco, unitree_sdk2, Unitree RL deploy code.
Reused prior work: Notion "Unitree SDK2 Analysis" (unitree_sdk2 @ b7fec60: topics, LowState_/LowCmd_, CRC, MotionSwitcher, RecurrentThread, DataBuffer, safety gaps) and "Specification Check" (PD gains set high-compliance from the official repo; torque/velocity limits match sim; **open: on-robot inner PD loop rate**).

| ID | Scope | Tier | Acceptance criteria (verification) | Gate |
|---|---|---|---|---|
| DEP-000 | Reference study delta: pin unitree_mujoco, unitree_sdk2 (b7fec60), unitree_rl_gym/official deploy; map their sim↔real switch, DDS domain/interface, joint order. Create repo + AGENTS.md | Standard | Every reference has URL+commit+path; prior Notion findings linked, not redone; open questions listed | Repo creation (local) |
| DEP-001 | Architecture & interfaces: controller ↔ backend (sim/hw) interface, thread model (state cb, 500 Hz PD/command, 100 Hz policy), buffers, timeouts, FSM (passive → stand → policy → damp), config schema | **Critical** | Interface doc + header stubs compile; cross-family review approve; sim and hw paths separated by build target and explicit network selection | Human approves architecture |
| DEP-002 | MJCF & robot config: G1 23-DoF model, joint order, default pose, Kp/Kd, effort/velocity limits, armature from the training env | **Critical** | Script/test diff of every value vs Risk-Flow-Control G1 cfg = 0 (or listed with reason); joint-order map tested | — |
| DEP-003 | CMake & build: deps found by pinned versions; targets sim, controller, tests; CI-like `ctest` | Standard | Clean build from scratch; `ctest` runs; dependency versions printed | **L1 dependency install (Q3)** |
| DEP-004 | MuJoCo simulator: 500 Hz step, publishes LowState_, consumes LowCmd_ (sim side of SDK2 messages), CRC | Standard | Timing test (sim time), CRC round-trip, PD torque equals reference formula | Q1 |
| DEP-005 | SDK2/DDS bridge: channel init with explicit domain + interface; sim on loopback; staleness/timeout | **Critical** | Loopback pub/sub test; stale state rejected; refuses to start on a non-loopback interface in sim mode | Q1 |
| DEP-006 | Unified controller: FSM, 500 Hz command writer, 100 Hz policy tick, command validity window, safe-damp on fault | **Critical** | Concurrency tests (TSan build), deterministic tick test 5:1, fault injection → damp | — |
| DEP-007 | ONNX policy runner: load, I/O names/shapes check, CPU inference latency | Standard | Output equals PyTorch export on fixed inputs (tol stated); shape mismatch refused | — |
| DEP-008 | Observation/action processing: obs layout, history, scaling, quaternion (WXYZ), frames, action scale/offset, clipping | **Critical** | Numerical equality vs training-env obs on recorded states; math-verification for frame/quaternion conversions | — |
| DEP-009 | Sim2Sim validation: Isaac-trained P01 policy in MuJoCo through the unified controller | Standard (+ research review of result) | Declared metrics (fall rate, velocity tracking) with stated thresholds; failures recorded | Thresholds fixed by human |
| DEP-010 | Hardware deployment: hw backend, MotionSwitcher handling, startup checks, e-stop/damp path, logging | **Critical** | Bench checks without motor enable first; review approve; **human runs everything on the robot** | **Human approval for every hardware step; agents never execute** |

Known risks: Codex sandbox may block DDS sockets even on loopback (check in DEP-003/005); dependency builds may need network (CMake FetchContent) which the sandbox lacks; the on-robot inner PD rate is still unknown (DEP-000/010 question).
