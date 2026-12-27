# Research Harness

A reusable, human-directed multi-agent harness for research, software, and hardware-related implementation work. Claude Code (lead) and Codex (independent implementer and reviewer) run as Herdr-managed agents.

The harness is **generic procedure**: orchestration, a persistent file channel, sandboxed acceptance, structured cross-family review, research method, and a human-operated protected launch path. It holds no project knowledge. Each target repository keeps its own context (`AGENTS.md`, `CLAUDE.md`, `ARCHITECTURE.md`, `REVIEW.md`, tests, adapters), and the harness reads whatever of it exists.

- Start with `docs/ARCHITECTURE.md`, then `docs/USAGE.md` and `docs/DECISIONS.md`.
- Host prerequisites and sandbox verification: `docs/SETUP.md` (requires the AppArmor `bwrap-userns-restrict` profile on Ubuntu 24.04).
- Human-only privileged steps: `docs/PROTECTED_OPS.md`.
- Placeholder files for a target repository: `templates/project-overlay/`.

Design in brief:
- Herdr is the only orchestrator.
- A workspace-local file channel carries tasks and results, because Codex's sandbox cannot reach the Herdr socket. Acceptance records live in a lead store outside every worker checkout.
- Delegated work is accepted only after deterministic re-runs of every mandatory check in the Codex sandbox (independent checks in parallel). Critical and research-critical work also needs a structured review by a different model family on the same immutable commit; the two run independently. Review findings are claims the lead validates (CONFIRMED / FALSE / UNVERIFIED) before anything is fixed.
- Token usage is recorded per stage from what each agent interface reports; it is observed, not yet optimized.
- Superpowers (allowlist) supplies engineering method. Thin harness skills supply the rest: implementation, cross-model-review, file-channel, research-contract, experiment-loop, math-verification, research-discussion (an advisory cross-family research discussion).
- Human-approved contract payloads and the checker are root-owned and never root-executed.
- Every research simulator or GPU launch is human-operated; bounded implementation checks are the only exceptions.
- Hardware is never operated by an agent.

Tests: `/usr/bin/python3 -I -S -B -m unittest discover -s tests -t .` (stdlib only; integration tests use the `codex sandbox` when the Codex CLI is present).

`refs/` (git-ignored) holds untrusted reference clones and is never executed.
