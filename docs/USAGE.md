# Research Harness — Usage Guide (v1.0 + Phase 5)

How to use what exists. No new features. Details live in the linked docs.
Rule of thumb: ordinary development needs no sealing or approval; only a formal, budgeted research run goes through the protected path (§4).

## 1. Start Herdr and the agent sessions
Prerequisites, once per machine: `docs/SETUP.md`.
- The AppArmor bwrap profile is needed for the Codex sandbox.
- The status lines are already configured.
- The protected tools are installed under `/usr/local/lib/research-harness/`.

Steps:
1. Start Herdr (`herdr`). Open a workspace in the research repo, or in this harness repo when working on the harness.
2. In one pane start Claude Code (`claude`). It reads `CLAUDE.md` → `AGENTS.md` and acts as the lead. It needs no Herdr name; the worker is addressed by its name `codex`.
3. Ask the lead to start the worker:
   - `herdr pane split --current --direction right --cwd "$PWD" --no-focus`
   - then `herdr agent start codex --kind codex --pane <new pane>`.
   Codex reads `AGENTS.md` and runs inside its workspace-write sandbox.
4. Check with `herdr agent list`: both agents are present and `idle`.

## 2. Bind a research repository (done once per repo, with the human's approval)
Risk-Flow-Control is already bound (commit `b7d50cd`). For another repo:
1. Copy `templates/project-overlay/` without overwriting anything: append `AGENTS.section.md` to the repo's `AGENTS.md`, and add `research/`, `experiments/` and `adapters/isaaclab-2.3.2/`.
2. Fill `adapters/isaaclab-2.3.2/version_lock.json`, including `control` and `dependencies`. Extend `tests/test_boundary.py` with the project's frames, joints and timing.
3. If `.gitignore` hides Markdown, whitelist only the harness documents (D-028, item 3).
4. Check the binding:
   - `cd adapters/isaaclab-2.3.2 && /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .`
   - `version_guard.py --env-prefix <env> --isaaclab-repo ~/Repos/IsaacLab --lock version_lock.json` must report `ok: true`.
5. Submodules (e.g. AISL-RL) are the human's to update. Before any formal run the checkout must be at the main repo's gitlink and clean.

## 3. Ordinary research and development work
Talk to the lead in plain Korean.
- **Simple work:** the lead does it directly.
- **Work for Codex:** the lead writes a brief to `.harness/channel/tasks/<ID>.md` and wakes Codex with `herdr agent prompt codex "Execute task <ID> ..."`. Codex writes `results/<ID>.md`. The lead accepts or rejects it; acceptance is kept in the lead store `~/.research-harness/<project>/` (skill `file-channel`).
- **Implementation:** skill `implementation` (D-030). Work happens in the target repo with `impl/<UNIT>/IMPL.md` (template in the skill); A Routine task needs only a commit message when it is standalone, has no dependents and is not part of a W2 sub-task; otherwise it gets an IMPL.md row that must be `ACCEPTED` before dependents start. Critical tasks get a cross-model review. Headless CPU MuJoCo tests are allowed under the L0 conditions in `AGENTS.md`.
- **Review:** ask for a cross-model review (skill `cross-model-review`). The author never reviews their own work.
- **Math:** derivations go to `research/math/` with the `math-verification` skill and the `harness-analysis` env (SymPy, NumPy, SciPy, CPU PyTorch).
- **Experiments:** the `experiment-loop` skill plans them. Every research iteration stops at the next research decision with `NEEDS-INPUT`.
- **What agents never do** (permission levels L1/L2, `AGENTS.md`):
  - sudo;
  - simulator or GPU launches (except headless CPU MuJoCo tests under D-030);
  - installs;
  - changing objectives, metrics, seeds or budgets;
  - pushing;
  - touching AISL-RL.
  They ask instead.

## 4. Formal research experiment (protected path; the human runs every launch)
Runbook: `docs/PROTECTED_OPS.md` §2–§3. In short:
1. **Contract:** the lead drafts `research/CONTRACT.md` (skill `research-contract`). The researcher commits it.
2. **Approval:**
   - `scripts/draft_approval.py` prints an approval draft.
   - The human reviews and signs it, then installs it root-owned under `/var/lib/research-approvals/<project>/` (§2).
   - When reviewing, check that `--dep` is the dependency's import root (e.g. `<repo>/AISL-RL/src`) and that `--allow` lists only Isaac Lab (§1b).
3. **Per run:** the lead prepares the run packet (RUN ID, commit, tree, sha256). The human then does export → seal → reserve → launch → consume (§3).
   - The installed checker refuses a changed contract, frozen files, seeds, argv, budget, gitlink, or a dirty or mismatched AISL-RL.
   - `sealed_entry.py` makes the main repo code come from the sealed snapshot and AISL-RL and Isaac Lab from the approved paths. It records `imports.json`.
4. **After the run:** the lead runs `scripts/exp_audit.py` on the receipts, metrics and ledger. Only an `admissible` claim is reported.
5. **Limits** (`docs/PROTECTED_OPS.md` §4, D-027):
   - Dependencies and the conda env are trusted, not sealed.
   - Checks are point-in-time.
   - `imports.json` is same-user evidence.

## 5. End a session and recover
- **End:** let both agents reach `idle`. Make sure every task has a result and a lead decision. Commit locally (never push without approval), then exit the agents (Ctrl+C).
- **Resume:**
  - Claude: `claude --resume <id>` (or `/resume`).
  - Codex: `herdr agent start codex --kind codex --pane <pane> -- resume <SESSION_ID>`. Use the id printed on exit, not `--last`.
- **Re-orient:** read `docs/PROGRESS.md`, then the open tasks and results in `.harness/channel/`.
- **On a timeout or a lost reply:** inspect the pane (`herdr agent read`), the mailbox and any run directory first. A retry is a new task, never a blind resend.
- **A reserved but unlaunched run** is held as ambiguous by `exp_audit.py` (F-REC-1). The human decides; agents never release a reservation.
