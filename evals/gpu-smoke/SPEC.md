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
