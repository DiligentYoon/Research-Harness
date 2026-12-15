# Phase 4 Isaac Lab GPU smoke test: specification (awaiting human approval)

- **Scope:** the human approved preparation on 2026-12-15. Execution is by the human only, after this spec is approved.
- **Target:** the scratch clone `~/.research-harness/scratch/Risk-Flow-Control` (commit `6a09afd`, AISL-RL `f783517`).
- **Code under test:** `adapters/isaaclab-2.3.2/gpu_smoke.py`. It is a new file in the scratch clone only; a byte-identical copy is kept here.
  - sha256 `90f94811120b4192bb59a35d11a9a576e5ae7ab32ad23408ba644843e648463d`.

## What it does
1. Launches Isaac Sim through `AppLauncher` in **headless** mode.
2. Builds `G1-loco` (p01 nominal policy task) with **2 envs** (hard cap 1–4) and seed 0.
3. Builds a **fresh, untrained** PPO/MLP agent exactly as `train.py` does.
4. Runs **64 env steps** (hard cap 200) with deterministic actions.
   - No `agent.update()`, no optimizer step: this is **not training**.
5. Saves `smoke_ckpt.pt` with the project's own `Agent.save`.
6. Reloads it into a second agent with `Agent.load`.
7. Requires all of:
   - every actor, critic, and standardizer state_dict tensor equal;
   - max |Δaction| on the same observation = 0;
   - all observations and rewards finite.
8. Writes `report.json` recording:
   - versions: python, torch, CUDA, isaaclab, isaaclab_tasks, aisl_rl, isaacsim;
   - GPU name;
   - **the import path of `isaaclab`, `lib`, `tasks`, `wrapper`**;
   - physics dt, decimation, and step dt;
   - obs, state, and action dims and tensor shapes;
   - terminated/truncated counts;
   - timings.

   Exceptions are recorded in the report, not hidden.

## Isolation and limits
- **Env:** the existing `risk_flow` conda env (Isaac Lab 2.3.2 / `isaaclab` 0.54.2). No installs and no env changes.
- **Editable installs:** that env's `.pth` files point to the **original** repos.
  - `__editable__.aisl_rl-0.1.0.pth` → `~/Repos/Risk-Flow-Control/AISL-RL/src`.
  - `__editable__.risk_flow_control-0.1.0.pth` → `~/Repos/Risk-Flow-Control/src`.
  - The command sets `PYTHONPATH` to the scratch clone's `src` and `AISL-RL/src`, which precede site-packages. `report.json` records which path was actually imported.
  - If `lib` or `tasks` resolve to `~/Repos/...`, the result is recorded as **not representative of the scratch clone** (D-023 / Phase 5 item).
- **Writes:**
  - new directory `~/research-runs/gpu-smoke/S001/` plus `S001.log`;
  - Isaac Sim's usual user caches (`~/.cache/ov`, `~/.local/share/ov`), as with any Isaac Lab run.

  Nothing is written in either original repo.
- **GPU time cap:** `timeout 900` (15 min wall, including Isaac Sim startup). Budget ≤ 0.25 GPU-hours. Expected time is a few minutes.
- **Not covered:**
  - training convergence;
  - the p02/p03 tasks;
  - the 100 Hz vs 50 Hz rate question (D-023);
  - a trained checkpoint.

  This test checks that the simulator steps headless and that checkpoints round-trip.

## Pass criteria
`GPU-SMOKE PASS` printed and `report.json` `pass: true`. The lead additionally checks:
- `versions.isaaclab` = `0.54.2`;
- the `import_paths` of `lib` and `tasks` are under the scratch clone;
- the shapes are consistent with the adapter's version lock.

## S002 result (2026-12-15, launched by the human): PASS (with one recording deviation)
- **Script:** sha256 `af5ecc63…0b60ca`. **Report:** `S002.report.json` (home path shortened). **Checkpoint:** `smoke_ckpt.pt`, 4,682,869 B, sha256 `c2c945da977cb39f5d711adce74c1eec38c1c752bb4c23b05ff9a1a352eb81d4`. **Wall time:** 10.0 s.

| Criterion | Result |
|---|---|
| `report.json` `pass: true` | yes |
| `GPU-SMOKE PASS` console line | **not in `S002.log`**. The line is printed after `report.json` is written, and was lost to stdout buffering when `app.close()` ended the process. The same holds for S001 (its FAIL line is also absent). The report file is the evidence of record |
| obs and rewards finite over 64 steps | yes (`all_finite: true`; 0 terminated, 0 truncated) |
| checkpoint reload: state_dicts equal, max \|Δaction\| = 0 | yes / 0.0 |
| `isaaclab` 0.54.2 (Isaac Sim 5.1.0.0, torch 2.7.0+cu128, CUDA 12.8, RTX 5080) | yes; matches `version_lock.json` |
| `lib`, `tasks`, `wrapper` from the scratch clone | yes (`isaaclab` read-only from `~/Repos/IsaacLab`) |

- **Recorded:**
  - physics dt 0.002 s, decimation 5, so step dt 0.01 s (100 Hz);
  - obs `[2, 546]`, state dim 1080, action `[2, 23]` (G1 23-DoF).
- **Observation for Phase 5** (not a smoke criterion): the wrapper returns a reward of shape `[4, 1]` for 2 envs. `reward.reshape(-1, 1)` on 2 values per env suggests a multi-component reward. The project adapter must bind the reward and termination interface explicitly.
- **Note:** URDF→USD conversion wrote `G1_23dof.usd` inside the scratch clone only.


## S003 — Phase 5 final smoke (sealed_entry, real repo, 100 Hz)
- Runner: `evals/gpu-smoke/S003.sh` (sha256 `5f03339eff3517d745aa3d14f64f277f4492738a2bd9df19f8f79cb2f781875d`; the first version `31bb1a56…` stopped before Isaac Sim on a broken checksum pipe, its own bug, and created nothing); run by the human as the ordinary user, `bash S003.sh <COMMIT>`.
- Target: `~/Repos/Risk-Flow-Control` at the researcher's commit of the Phase 5 files; AISL-RL at its gitlink (`19f6cf2`), clean.
- Path:
  1. The installed `contract_check.py export` writes a snapshot to `~/research-runs/gpu-smoke/S003/snap`. It refuses a dirty or mismatched AISL-RL.
  2. The installed `sealed_entry.py` runs the committed `gpu_smoke.py` (sha256 `af5ecc63…60ca`) with the snapshot `src`, the verified AISL-RL import root, and Isaac Lab as the only allowed external tree.
  This is not a budgeted protected run; the root-sealed reserve/launch path was validated in Steps 3.5/3.6.
- Tasks: G1-loco (P01) and G1-fall (P02), 2 envs, 64 policy steps, `timeout 900` each (worst case 0.5 GPU-h).
- G1-safe (P03) is excluded. Its reset event loads `dataset_path: ""` with `torch.load` (`p03_safe_policy/envs/G1/mdp/randomizer.py:37`), so it cannot step without the Stage B dataset. P03 timing stays verified statically only (adapter ControlSpec test).
- PASS, per task:
  - `report.json` `pass: true` (finite rollout; checkpoint reload with identical weights and zero action difference).
  - `timing`: physics_dt 0.002, decimation 5, step_dt 0.01 (one policy call per env step, so 100 Hz).
  - `imports.json`: `tasks` from the snapshot; `lib`/`wrapper` from AISL-RL at the gitlink; `isaaclab` 0.54.2; sealed_entry rc 0.
- CPU dry run of steps 1–2 plus the entry on the original HEAD `f5a0740` with the installed tools (no Isaac Sim): export ok, dependency clean at `19f6cf2`, entry rc 0, `tasks` from the snapshot, `lib`/`wrapper` from the dependency.

### S003 result (run by the human, commit `b7d50cd`)
- **G1-loco (P01): PASS on every criterion.**
  - sealed_entry rc 0; `pass: true`.
  - Rollout: 64 steps, all finite, 0 terminations.
  - Reload: identical weights, action diff 0.0.
  - Timing: physics_dt 0.002, decimation 5, step_dt 0.01 (100 Hz).
  - Shapes: obs [2, 546], act 23.
  - Imports: `tasks` from the snapshot; `lib`/`wrapper` from AISL-RL at gitlink `19f6cf2`; `isaaclab` 0.54.2 from `~/Repos/IsaacLab`. The original `~/Repos/Risk-Flow-Control/src` was dropped from `sys.path`.
- **G1-fall (P02): FAIL (`pass: false`).**
  - Error: `ValueError: too many values to unpack (expected 3)`, 6.1 s after start.
  - Met: timing read from the instantiated env (physics_dt 0.002, decimation 5, step_dt 0.01) and the import origins (same as G1-loco).
  - Not verified: rollout and checkpoint reload.
  - Cause (smoke-script limitation; not the harness, not the timing change): `gpu_smoke.py` wraps every task with AISL-RL `IsaacLabWrapper`, whose `reset()` unpacks 3 values (`isaaclab_wrapper.py:76`). `G1FallEnv.reset()` returns 5 values for P02's own `SafetyEnvWrapper` (`p02_safety_value/wrappers/safety_wrapper.py:80–92`), the wrapper that P02 `collect.py`/`play.py` use.
  - After the exception `env.close()` was skipped, and the process stayed busy in `app.close()` until the 900 s `timeout`. This is why the human saw no `G1-fall rc=` line.
- Not re-run (per instruction).
