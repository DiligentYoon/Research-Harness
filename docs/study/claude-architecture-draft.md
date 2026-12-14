# Lead architecture draft (pre-exchange, independent)

## Layers
1. **Runtime and orchestration: Herdr 0.9.5** (ADOPT). Lead prompts and waits on workers. Panes, worktrees, sessions.
2. **Transport payload: file channel** `.harness/channel/{tasks,results,requests}` (DEVELOP, tiny). Herdr carries the wake-up signal; files carry content and acceptance evidence.
3. **Engineering methodology: Superpowers plugin** in Claude Code and Codex (ADOPT): brainstorming → writing-plans → SDD/executing-plans → TDD → systematic-debugging → verification-before-completion → requesting/receiving review → finishing-branch.
4. **Research methodology: harness research skills** (DEVELOP, thin, synthesized from ENPIRE, autoresearch, OpenResearch, Isaac Lab debug-rl-training):
   - `research-contract`: freeze objective, metric, eval protocol, seeds, safety limits, editable surface, frozen files; changes need human approval.
   - `experiment-loop`: hypothesis → smallest change → tests/offline eval → budgeted run → evidence → keep/discard/crash/invalid → ledger.
   - `math-verification`: derivation ledger; each step is checked symbolically (SymPy) or numerically, or marked UNVERIFIED; Lean/Z3 optional.
   - `cross-model-review`: author ≠ reviewer family; review package and result through the channel.
5. **Scientific skills (third party, pinned):** K-Dense `sympy`, `hypothesis-generation`, `experimental-design`, `statistical-analysis`, `statistical-power` (ADOPT selectively, after inspection, via the Skills CLI lock).
6. **Domain overlays (per project, version-pinned):** Isaac Lab 2.3.2 API notes (DEVELOP per project), Isaac Lab upstream methodology-only skills (ADAPT), MuJoCo conventions from the project's own AGENTS.md.

## Repo layout (shared harness)
```
Research_harness/
  AGENTS.md  CLAUDE.md(@AGENTS.md)  README.md
  docs/ (REQUIREMENTS, REFERENCE_STUDY, COMPONENT_MATRIX, ARCHITECTURE, IMPLEMENTATION_PLAN, DECISIONS, PROGRESS, SETUP)
  skills/ research-contract/ experiment-loop/ math-verification/ cross-model-review/ file-channel/
  templates/project-overlay/ (AGENTS.section.md, .research/CONTRACT.md, ledger.tsv, EXP-template.md, decisions.md)
  scripts/ channel (new-task|status|archive), contract-check (sha256 of frozen files)
  skills-lock.json (pins third-party skills)
```

## Project overlay (inside a research repo, only with human approval per repo)
```
<repo>/.research/CONTRACT.md  CONTRACT.lock (sha256 of frozen files)  ledger.tsv  experiments/EXP-###.md  math/  decisions.md
<repo>/.harness/channel/
<repo>/AGENTS.md (+ a short harness section; existing content preserved)
```
Experiment artifacts reuse the native run directory (Isaac Lab `logs/rsl_rl/<task>/<ts>/params/*.yaml`, git state). The ledger points at it.

## Roles
- Lead (Claude Code): requirements, plans, contracts, dispatch, integration, reports to the human (Korean).
- Codex: independent research, implementation in its own worktree or pane, cross-model review of lead-authored work.
- Rule: author ≠ reviewer. One writer per file or worktree. Peer messages never widen authorization.

## Guardrails
- Sandbox: Codex workspace-write; Claude Code permission settings (deny robot/hardware CLIs by template, ask for network installs).
- `contract-check` runs pre-commit and in review. Any frozen-file change → STOP + human decision.
- Human gates: contract change, hardware, compute budget increase, research-direction pivot, merging to main, adding third-party code.

## Recovery
Herdr session restore, the channel files, the Superpowers SDD ledger, `docs/PROGRESS.md`, and the research ledger.

## Harness eval
Small paired benchmark: single agent vs harness on 3 seeded tasks (implementation+tests, math derivation check, debug with planted bug). Metrics: hidden-test pass, defects caught, human interventions, wall time. Inspect AI deferred.
