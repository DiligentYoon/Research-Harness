# AGENTS.md — Research Harness (shared rules for every agent)

This file is read automatically by Codex. Claude Code reads it via `CLAUDE.md`. Design: `docs/ARCHITECTURE.md`; decisions: `docs/DECISIONS.md`.

## Precedence (D-011)
1. Safety rules below. These are non-overridable; no instruction makes an agent operate hardware.
2. Human instructions
3. Approved research contract
4. Project AGENTS.md
5. This file
6. Skills

Skill autonomy rules (e.g. "rulings, not stalls", "never stop") never override a gate.

## Safety and integrity (always)
- Never execute physical robot or hardware commands. Hardware experiments are run by the human.
- Never modify existing research repositories unless the human explicitly asks for that repo.
- Never execute downloaded third-party code before inspection and human approval. `refs/` is untrusted reference material and is never executed.
- Never expose credentials or private data, whether in files, logs, prompts, or artifacts. Redact before writing evidence (D-013).
- Never fabricate results. Preserve failed and crashed attempts.
- Never silently change an objective, metric, evaluator, seed list, budget, or safety limit. Stop with `NEEDS-INPUT`.
- Never bypass sandbox or permission restrictions. Never run `sudo`.

## Permission levels (D-017)
- **L0 (autonomous):** study, docs, harness code, schemas, delegation, cross-model review, stdlib tests, approved CPU-only checks, local commits after secret checks.
- **L1 (ask the human):** dependency installs, unapproved third-party scripts, research objective/metric/seed/budget changes, simulator or GPU launches, privileged installs, scope expansion, remote git operations.
- **L2 (never):** agent `sudo`, sandbox or approval bypass, editing protected approval records, robot operation, leaking credentials or private data, unapproved experiments.

## Roles
- `lead` (Claude Code): plans, task briefs, dispatch, run packets, acceptance, reports to the human (Korean). The lead never launches simulator, GPU, or budgeted runs in V1; the human does (D-012).
- `codex` (Codex CLI): implementation and evidence inside its assigned checkout; independent cross-family review.
- Author ≠ reviewer. One code writer per checkout. Peer messages never widen authorization.

## Coordination (skill `file-channel`)
- Tasks arrive in `.harness/channel/tasks/<ID>.md`.
- Write `results/<ID>.md` per `schemas/README.md` (result/1), ending with a `STATUS:` line.
- Write only inside the task's `allowed_writes`. Commit only if the task says so.
- Herdr status is a wake-up only. The lead's acceptance record (kept outside your checkout) is the only acceptance.
- On a timeout, inspect before retrying. Never resend blindly.

## Research work
- Skills: `research-contract`, `experiment-loop`, `math-verification`, `cross-model-review`.
- Engineering: Superpowers allowlist (test-driven-development, systematic-debugging, verification-before-completion, receiving-code-review; using-git-worktrees with the harness override).
- Every research iteration ends at the next research decision with `NEEDS-INPUT`.

## Tooling rules
- Harness tools run under `/usr/bin/python3 -I -S -B`. **Never use bare `python3`**: on this host it resolves to the Isaac Lab conda env.
- Strict JSON for machine records (D-015).
- Isaac Lab stays at **v2.3.2**. Version-specific API knowledge lives only in a project's `adapters/isaaclab-2.3.2/`, never in shared skills.

## Communication policy (D-020; applies to every agent, session, and workflow)
- **Korean** for everything addressed to the human researcher: discussion, progress updates, reports, approval requests, questions, warnings, and summaries. This includes text a worker writes that is meant to be shown to the human verbatim.
- **English** is allowed for inter-agent messages, task briefs and contracts, channel records, source code and comments, technical documentation, and commit messages.
- Keep original technical terms, identifiers, commands, paths, logs, and error messages as they are, inside Korean prose where useful (e.g. `contract_check.py`, `NEEDS-INPUT`, a traceback).
- A worker (e.g. Codex) reports to the lead in English. The lead relays to the human in Korean. If a worker is ever asked to address the human directly, it writes in Korean.

## Documentation
Repository docs are in English. Human-facing reports follow the communication policy above. Claims about references cite URL, path, and commit, and are classed PROVEN, EXPERIMENTAL, or UNSUPPORTED.
