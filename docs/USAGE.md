# Research Harness — Usage Guide

How to use what exists. Details live in the linked docs.
Rule of thumb: ordinary development needs no sealing or approval; only a formal, budgeted research run goes through the protected path (§4).

## 1. Start Herdr and the agent sessions
Prerequisites, once per machine: `docs/SETUP.md` (AppArmor bwrap profile, status lines, protected tools under `/usr/local/lib/research-harness/`).

1. Start Herdr (`herdr`). Open a workspace in the target repository, or in this harness repository when working on the harness.
2. In one pane start Claude Code (`claude`). It reads `CLAUDE.md` → `AGENTS.md` and acts as the lead.
3. Ask the lead to start the worker:
   - `herdr pane split --current --direction right --cwd "$PWD" --no-focus`
   - then `herdr agent start codex --kind codex --pane <new pane>`.
   Codex reads `AGENTS.md` and runs inside its workspace-write sandbox.
4. Check with `herdr agent list`: both agents are present and `idle`.

When the lead starts a background Codex review or discussion from Herdr, each run opens
an unfocused observer pane. Its heading includes the round, output filename and, for discussions,
the evidence directory name. The pane follows public Codex messages and tool events and shows the
published result when the run ends. It can be closed at any time. The lead can keep working or
open the result at `--out` later. Outside Herdr, or if the socket is unavailable, the same command
runs in the background as usual.

## 2. Connect a target repository (once per repository, with the human's approval)
The target repository owns its context. The harness only reads it.
1. Copy what you need from `templates/project-overlay/` without overwriting anything:
   - append `AGENTS.section.md` to the repository's `AGENTS.md` and fill the placeholders (build and test commands, version pins, environments, hardware boundary);
   - add `REVIEW.md` if the project has invariants a reviewer must check (rules `R-NN`);
   - add `research/` and `experiments/` only for research work.
2. Keep framework-specific checks (version guards, convention and boundary tests) in the repository's own adapters and tests, never in the harness.
3. If `.gitignore` hides Markdown, whitelist only the harness documents the project needs.
4. Submodules are the human's to update. Before any formal run the checkout must be at the main repository's gitlink and clean (D-027).

## 3. Ordinary research and development work
Talk to the lead in plain Korean.
- **Simple work:** the lead does it directly.
- **Work for Codex:** the lead writes a brief, issues it with `scripts/channel_accept.py issue`, and wakes Codex with `herdr agent prompt codex "Execute task <ID> ..."`. Codex writes `results/<ID>.md`. The lead accepts or rejects it with `channel_accept.py accept`; acceptance is kept in the lead store `~/.research-harness/<project>/` (skill `file-channel`).
- **Implementation:** skill `implementation`. Work happens in the target repository with `impl/<UNIT>/IMPL.md` (template in the skill). A Routine task needs only a commit message when it is standalone, has no dependents, and is not part of a research sub-task; otherwise it gets an IMPL.md row that must be `ACCEPTED` before dependents start. Critical tasks get a cross-model review.
- **Review:** skill `cross-model-review`. The author never reviews their own work; Codex reviews Claude's work and the reverse. Each round runs in a fresh reviewer process on a clean copy of the exact commit (`scripts/review_run.py`). The lead checks every finding before fixing anything, and `scripts/review_check.py` decides whether the review passes.
- **Math:** derivations with the `math-verification` skill and the `harness-analysis` env (SymPy, NumPy, SciPy, CPU PyTorch).
- **Experiments:** the `experiment-loop` skill plans them. Every research iteration stops at the next research decision with `NEEDS-INPUT`.
- **What agents never do** (permission levels L1/L2, `AGENTS.md`): sudo; simulator or GPU launches beyond the two L0 exceptions; installs; changing objectives, metrics, seeds, or budgets; pushing; touching researcher-managed dependencies. They ask instead.

## 4. Formal research experiment (protected path; the human runs every launch)
Runbook: `docs/PROTECTED_OPS.md` §2–§3.
1. **Contract:** the lead drafts `research/CONTRACT.md` (skill `research-contract`). The researcher commits it.
2. **Approval:** `scripts/draft_approval.py` prints an approval draft. The human reviews it and installs it root-owned under `/var/lib/research-approvals/<project>/` (§2). When reviewing a `sealed_entry.py` command, check that `--dep` is the dependency's import root and that `--allow` lists only non-gitlink dependencies (§1b).
3. **Per run:** the lead prepares the run packet (RUN ID, commit, tree, sha256). The human does export → seal → reserve → launch → consume (§3). The installed checker refuses a changed contract, frozen files, seeds, argv, budget, gitlink, or a dirty or mismatched dependency.
4. **After the run:** the lead runs `scripts/exp_audit.py` on the receipts, metrics, and ledger. Only an `admissible` claim is reported.
5. **Limits** (`docs/PROTECTED_OPS.md` §4, D-027): dependencies and environments are trusted, not sealed; checks are point-in-time; `imports.json` is same-user evidence.

## 4b. Autonomous research campaign (D-040; `docs/AUTONOMOUS.md`, skill `autonomous-research`)
1. **Contract:** as in §4, with §6 Autonomous campaign filled in (objective, primary metrics on val, seeds and noise rule, adoption rule, stop rules, discussion limits, grant values).
2. **Approval and grant:** the approval is installed as in §4 and used only for this campaign. The lead drafts the grant (`scripts/auto_launch.py draft-grant`); the researcher reviews, signs and installs it (`docs/PROTECTED_OPS.md` §2b).
3. **Sandbox probe (once per project):** the lead runs F-AUTO-ISO-1 with `auto_launch.py exec` (D-031 limits) to confirm the project's job runs in the job sandbox.
4. **Campaign:** the lead runs the loop without asking between iterations: design → build → `auto_launch.py run` → analysis in the project environment → cross-model discussion (`review_run.py --kind discussion`) → decision. GPU jobs run one at a time; the researcher's own GPU processes are never touched (the launcher waits).
5. **End:** at a stop rule the lead writes `REPORT.md`, runs `exp_audit.py --auto-ledger`, copies the records into the target repository (`experiments/auto/<C>/`, local commit) and stops with `NEEDS-INPUT`. Results are exploratory (validation split); a held-out test evaluation is a Human-directed run (§4).
6. **Progress and stopping:** `auto_launch.py status` shows every RUN and the remaining budget. `touch <campaign dir>/STOP` ends the campaign after the current job.

## 5. End a session and recover
- **End:** let both agents reach `idle`. Make sure every task has a result and a lead decision. Commit locally (never push without approval), then exit the agents.
- **Resume:** Claude: `claude --resume <id>` (or `/resume`). Codex: `herdr agent start codex --kind codex --pane <pane> -- resume <SESSION_ID>`, with the id printed on exit, not `--last`.
- **Re-orient:** read the target repository's own records (e.g. `impl/<UNIT>/IMPL.md`), then the open tasks and results in its `.harness/channel/` and the lead store.
- **On a timeout or a lost reply:** inspect the pane (`herdr agent read`), the mailbox, and any run directory first. A retry is a new task, never a blind resend.
- **A reserved but unlaunched run** is held as ambiguous by `exp_audit.py` (F-REC-1). The human decides; agents never release a reservation. Inside an autonomous campaign, `auto_launch.py status` finalizes its own open RUNs instead (D-040).
