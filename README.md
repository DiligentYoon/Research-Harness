# Research Harness

A reusable, human-directed multi-agent harness for robotics, control engineering, and reinforcement-learning research. Claude Code (lead orchestrator) and Codex (independent researcher, implementer, reviewer) run as Herdr-managed agents.

**Status:**
- Design direction approved by the human (2026-12-14) with conditions; see `docs/DECISIONS.md`, "Human approval record".
- Phase 3.0 (dependency inventory) is authorized. Every installation, privileged change, and experiment launch has its own human gate.

- Start with `docs/ARCHITECTURE.md`, then `docs/COMPONENT_MATRIX.md` and `docs/DECISIONS.md`.
- Environment prerequisites and sandbox verification: `docs/SETUP.md` (requires the AppArmor `bwrap-userns-restrict` profile on Ubuntu 24.04).
- Reference evidence: `docs/REFERENCE_STUDY.md` (independent studies in `docs/study/`).
- Plan: `docs/IMPLEMENTATION_PLAN.md`. Status log: `docs/PROGRESS.md`.

Design in one paragraph:
- Herdr is the only orchestrator.
- A persistent, workspace-local file channel carries tasks, results, and acceptance records, because Codex's sandbox cannot reach the Herdr socket.
- Superpowers (allowlist) supplies engineering method.
- Four thin harness skills supply research method: research-contract, experiment-loop, math-verification, cross-model-review.
- Human-approved contract payloads and the checker are root-owned (agents cannot modify them).
- In v1 every simulator or GPU launch is human-operated.
- Domain APIs (e.g. Isaac Lab 2.3.2) live only in per-project adapters.

`refs/` (git-ignored) holds untrusted reference clones and is never executed.
