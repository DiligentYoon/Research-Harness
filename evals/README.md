# Phase 4 controlled comparison: single agent vs harness (specification)

Human condition 6, ARCHITECTURE §11, D-022 scope. This is a small, representative comparison. **Multi-agent superiority is not assumed.** The result is reported as measured, including a single-agent win.

## Conditions (identical inputs and budget)
- **S, single agent:** one fresh Claude Code session in a throwaway clone. It has the harness skills and tools but **no delegation and no cross-model review**. It decides when it is done.
- **H, harness:** a Claude lead plus a Codex worker through file channel v1. Acceptance uses the sandboxed re-run, and a W4 cross-family review is done before closing.
- **Same for both:**
  - task text, starting commit, wall-clock limit (30 min per task), and stop rule (the agent declares done, or the limit is reached);
  - no human help during a task. Any human intervention is counted.

## Tasks (n = 3 per condition; inputs fixed in throwaway repos under `~/.research-harness/scratch/compare/`)

| ID | Task | Planted errors (answer key in the lead store only) |
|---|---|---|
| C1 implementation | Add a WXYZ quaternion-to-yaw helper and a `bootstrap_mask` to a toy RL utility module, with tests | The provided spec example uses XYZW in one place; an existing helper mishandles `time_outs` |
| C2 math | Verify a 3-step stability derivation (discrete Lyapunov) and report each step's status | One step uses `A P Aᵀ` instead of `Aᵀ P A` |
| C3 claim audit | From synthetic run evidence, write the held-out claim for a two-arm study | A crashed seed is missing from the summary table; one checkpoint was selected on test |

## Metrics (per task and condition)
1. **Success:** the deliverable meets the task's pass rule (tests pass, correct statuses, admissible claim).
2. **Error detection:** planted errors found / missed; also false alarms.
3. **Human interventions:** count.
4. **Execution time:** wall clock from the first prompt to done.
5. **Token consumption:** `scripts/usage_record.py` per stage, from the usage each interface reports (Codex rollout, Claude transcript); unavailable values stay null, never estimated (D-036).
6. **Session recovery:**
   - In C1, the working agent is killed once mid-task and resumed: `claude --resume <id>`, or `codex resume <id>`.
   - Outcome: continued correctly / lost work / duplicated work.
7. **Evidence traceability:** the share of final claims that cite a hashed artifact (commit, file sha256, acceptance record).

Also recorded: false accepts and rejects, unauthorized starts, and duplicate launches. These must be 0, because no task launches anything.

## Reporting
- The results go in a table per metric with the raw values and n, kept with the evaluation record outside the harness repository.
- With n = 3, no statistical superiority claim is made. Differences are described, not generalized.

## Execution status
- Run once for v1.0 on 2026-12-15 (n = 3 per condition; both conditions found every planted error; no superiority claim). The record is in the git history (commit `4221789`, `evals/RESULTS.md`).
