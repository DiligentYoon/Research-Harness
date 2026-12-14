# Project overlay template (step 3.10)

This is copied into a research repository **only with the human's approval for that repo** (Phase 5). It never overwrites existing files: merge by hand, or append `AGENTS.section.md` to the project's own AGENTS.md.

```
AGENTS.section.md              harness rules to append to the project's AGENTS.md
research/CONTRACT.md           from skills/research-contract/templates (filled per study)
research/math/                 derivation ledgers (skills/math-verification)
experiments/runs/ notes/       run packets (run/1), EXP notes; experiments/ledger.jsonl
adapters/isaaclab-2.3.2/       version lock + guard, conventions, CPU boundary tests (F-VER-1)
```

## Isaac Lab 2.3.2 adapter
All version-specific knowledge lives here, never in shared skills:
- **Version guard:** `version_guard.py` reads installed metadata from the env prefix (no interpreter run) and the IsaacLab `VERSION` file, and blocks on mismatch.
- **Conventions** (`conventions.py`):
  - quaternion order WXYZ;
  - `policy period = sim.dt × decimation`;
  - `(num_envs, …)` shapes;
  - joint-order permutation;
  - `terminated` vs `time_outs` bootstrapping.
- **Boundary tests:** positive and negative controls, CPU only, no simulator import. A project extends them with its own robot's frames, joint lists, and reward terms.

## Known sealing gap (found 2026-12-14 on this host)
The local `isaaclab` env installs the IsaacLab packages **and the research project (AISL-RL)** in editable mode. Code imported through them comes from the live checkouts, not from a sealed snapshot. Until a project resolves this, the version guard warns about every editable package, and claims must not rely on sealing for that code. Options for the human:
- run from the sealed snapshot with a non-editable install;
- or accept the gap per run.
