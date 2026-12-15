# Step 3.10: adapter validation on a scratch clone (2026-12-15)

Human-approved scope:
- source `~/Repos/Risk-Flow-Control`, destination `~/.research-harness/scratch/Risk-Flow-Control`;
- fixed commit, with the AISL-RL submodule at its recorded version;
- original repo and environments untouched;
- no uncommitted changes, credentials, checkpoints, or logs;
- no overwrite, CPU only;
- no GPU, no installs, no push.

## Clone
- **Source commit:** `6a09afd0002fc0ce3aa253f8bccf43985c1b9e0e` ("Nominal Policy").
- **Submodule** `AISL-RL` at the recorded `f7835174fb6d361a0aa8744598a01a55ed237fda`. The source checkout has `b9b826c…` checked out plus local edits; neither was copied.
- **Method:**
  - `git clone --no-hardlinks --no-checkout <local source>`, then a detached checkout.
  - The submodule was fetched from the source's local module store (`.git/modules/AISL-RL`, `protocol.file.allow=always` for this one command). No network.
  - Push URLs in both repos are set to `DISABLED-no-push`.
- **Uncommitted changes in the source are not present:** `AISL-RL` and `src/tasks/p01_nominal_policy/scripts/train.py`.
  - Untracked and ignored files (`logs/`, checkpoints) are not present either.
  - Tracked files over 5 MB are committed STL meshes only. No `*.pt/*.pth/*.ckpt/*.onnx/.env` files.
- **Original repo unchanged:** HEAD, submodule HEAD, and the porcelain status (including ignored files) were identical before and after.

## Overlay (no overwrite)
- **Pre-check:** 0 conflicts. Copied with `cp -n`:
  - `adapters/isaaclab-2.3.2/{version_guard.py,version_lock.json,conventions.py,tests/}`
  - `research/math/`, `experiments/{runs,notes}/`
  - `AGENTS.md`, from `AGENTS.section.md`; the project had no root AGENTS.md or CLAUDE.md.
- **Tracked files modified:** none.

## CPU checks (results verbatim)

| Check | Result | Status |
|---|---|---|
| Adapter boundary tests (F-VER-1), in the scratch clone | `Ran 10 tests … OK` | PASS |
| Version guard vs the `isaaclab` env + `~/Repos/IsaacLab` | `"ok": true, "problems": []` | PASS |
| Version guard vs the `risk_flow` env (this project's env) + `~/Repos/IsaacLab` | `"ok": true, "problems": []` | PASS |
| Timing via `conventions.policy_period` / `episode_steps` over all task configs | see below | Values computed; consistency judgement → human |
| Quaternion order, frames, joint order, reward/termination terms bound to this project's robots | template controls only (WXYZ, joint permutation, `terminated` vs `time_outs`); project-specific lists not filled | **UNVERIFIED** (Phase 5 fill) |

The timing check covered 14 configs:
- G1 `p01_nominal_policy`: `sim_dt=0.002, decimation=5` → 0.010 s (100 Hz).
- All `p02*`/`p03*` configs, G1 and R1, and R1 `p01`: `0.005 × 4` → 0.020 s (50 Hz).

## Findings for the human (not fixed; the original repo is out of scope)
1. **`.gitignore:53` ignores `**/*.md`.** In this project, AGENTS.md, `research/CONTRACT.md`, EXP notes, and derivation ledgers would be ignored by git, so acceptance records could not bind them. Needs a project decision in Phase 5, e.g. un-ignore those paths.
2. **The sealing gap is confirmed for this project.** The `risk_flow` env installs `risk-flow-control` and `aisl-rl` in editable mode from the **original** checkout (`~/Repos/Risk-Flow-Control`, whose AISL-RL is at `b9b826c` with local edits), plus the IsaacLab packages. Runs through this env import live code, not a sealed snapshot (known limitation; README "Known sealing gap").
3. **Control-rate difference:** the G1 nominal-policy task runs at 100 Hz, while the G1 safety-value and safe-policy tasks run at 50 Hz. This is a research question, not a harness verdict; flagged in case p02/p03 reuse the p01 policy.

Independent Codex review: not run for this evidence-only step. Codex quota is reserved for the required Phase 4 checks (human direction, 2026-12-15).
