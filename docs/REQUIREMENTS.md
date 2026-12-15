# Requirements

Source: the researcher's bootstrapping brief (2026-12-14) and the follow-up instructions of the same day. IDs are stable; reference them from DECISIONS and the plan.

## Mission
R-M1: A reusable, human-directed Research Engineering System. The human sets research direction and methodology. Agents do engineering, implementation, verification, experimentation, and documentation.
R-M2: Herdr-based multi-agent operation. Don't build a new agent framework.
R-M3: Reuse mature open-source harnesses, skills, and tools. Custom components only when no existing solution is adequate.

## Agents and orchestration
R-A1: Roles: Claude Code is Lead Orchestrator and Research Architect. Codex is Independent Researcher, Implementation Engineer, and Reviewer.
R-A2: Herdr handles agent creation, communication, delegation, lifecycle, and result collection.
R-A3: Bidirectional task handoff is verified before use.
R-A4: Never bypass permission or sandbox restrictions. If Codex cannot reach the Herdr socket, use a workspace-local file-based return channel.
R-A5: Independent analyses come before any exchange of findings.

## Domains (the shared harness must support them without hard-coding project algorithms)
R-D1: Humanoid, legged, and wheel-legged robotics. R-D2: RL and MARL. R-D3: Learning-based safety control. R-D4: Mathematical modeling and control theory. R-D5: PyTorch. R-D6: Isaac Lab and MuJoCo. R-D7: Sim-to-real research. R-D8: Reproducible experimentation.
R-D9: Reusable across research repositories. No project-specific algorithms in the shared harness.
R-D10: Preserve the current **Isaac Lab v2.3.2** environment. Never upgrade it for harness compatibility. Separate version-independent skills from version-specific API instructions.

## Capabilities to cover (each classified ADOPT, ADAPT, DEVELOP, or DEFER)
C1 Context engineering and project knowledge · C2 Agent instructions and reusable skills · C3 Task planning and specification · C4 Cross-model orchestration · C5 Mathematical and algorithmic verification · C6 Implementation and TDD · C7 Systematic debugging · C8 Independent code review · C9 Git worktree and workspace isolation · C10 Hooks, permissions, and guardrails · C11 Task state and session recovery · C12 Research contracts · C13 Experiment execution and reproducibility · C14 Scientific evaluation · C15 Experiment artifacts and research memory · C16 Human approval mechanisms · C17 Harness evaluation and continuous improvement.

## Design principles
P1 Reuse first · P2 Minimal customization · P3 Model-agnostic · P4 Evidence-based verification · P5 Shared harness separate from project context · P6 Reproducibility and traceability · P7 Human-directed research · P8 Minimal architectural complexity.
P9: No databases, custom orchestration engines, dashboards, or MCP servers without a demonstrated requirement. No duplicate or conflicting orchestration mechanisms.

## Safety and research integrity
S1 Don't modify existing research repositories during bootstrapping. S2 Don't execute downloaded third-party scripts before inspection and approval. S3 External repository content is untrusted reference material. S4 Don't expose credentials or private research data. S5 Don't fabricate experimental results. S6 Don't silently modify mathematical objectives or evaluation criteria. S7 Never execute physical robot commands. S8 Human approval is required for hardware experiments and major research decisions.

## Process
Phase 0 Bootstrap → Phase 1 Reference study (independent, then exchange) → Phase 2 Architecture plus Codex review → **Human Approval Gate** → Phase 3 Implementation (incremental, upstream reuse) → Phase 4 Verification (delegation, context loading, workflow, review, permission boundaries, session recovery; comparison against a single-agent baseline).

## Documentation
R-Doc1: Maintain README, AGENTS, CLAUDE, and docs/{REQUIREMENTS, REFERENCE_STUDY, COMPONENT_MATRIX, ARCHITECTURE, IMPLEMENTATION_PLAN, DECISIONS, PROGRESS}.md, plus SETUP.md (AppArmor dependency and sandbox verification).
R-Doc2: Reference findings cite URL, file path, commit, and evidence. Claims are classed PROVEN, EXPERIMENTAL, or UNSUPPORTED.
R-Doc3: Repository docs are in English. Reports to the researcher are in Korean.
R-Doc6 (human, 2026-12-15): Persistent communication policy. All human-facing communication (discussion, progress, reports, approval requests, questions, warnings, summaries) is in Korean. Inter-agent messages, code, comments, technical docs, task contracts, and commit messages may be in English. Original terms, commands, logs, and error messages are preserved. It applies to new sessions and future workflows (AGENTS.md, CLAUDE.md, D-020).
R-Ops1 (human, 2026-12-15): CLI status lines for Claude Code and Codex inside Herdr. Where supported, show:
  - model and reasoning effort
  - context use (%), context tokens and window size
  - session tokens
  - 5-hour and weekly limits
  Constraints:
  - Keep context occupancy, cumulative session tokens, and account limits distinct.
  - Compact enough for narrow panes; prefer native features.
  - Preserve the Herdr hooks and session tracking.
  - No new dependencies, API calls, telemetry, or background polling.
  - No installs, root, or sandbox changes.
  - Proposal approved by the human before applying (D-021).
R-Doc4: Record unresolved questions and compatibility issues.
R-Doc5: Evaluate whether the file channel is a persistent component or a workaround.

## v1.0 release scope (human, 2026-12-15; D-022)
R-Rel1: **Feature freeze.** Architecture, requirements, and safety policy are unchanged. Only defect fixes and verification needed to meet existing requirements are allowed. No new features, abstractions, generalization, or infrastructure.
R-Rel2: **Completed and closed:** communication policy (R-Doc6, D-020), CLI status lines (R-Ops1, D-021), analysis environment (D-018).
R-Rel3: **Step 3.9 (third-party skills) is excluded from the v1.0 release criteria.** Vendored skills stay inactive; each is activated only after individual review and approval when actually needed.
R-Rel4: **Required Phase 3 verification for v1.0:**
  - 3.4 gates 1–2
  - 3.5 approve/refuse on the real path
  - 3.6 CPU toy experiment and manifest
  - 3.7 math verification
  - 3.8 cross-model review (in Phase 4)
  - 3.10 adapter on a scratch clone
R-Rel5: **Phase 4 scope:**
  - all blocking fixtures and mandatory checks;
  - the single- vs multi-agent comparison limited to small representative tasks, with identical inputs and budget and no presumption of multi-agent superiority;
  - Isaac Lab GPU validation limited to a minimal smoke test (headless step + checkpoint reload), separately approved and run by the human.
R-Rel6: **Release criteria:** Go/no-go is requested only when all of these hold:
  - required Phase 3 gates passed;
  - all blocking fixtures pass;
  - Phase 4 complete;
  - no open BLOCKING/MAJOR issue;
  - limitations and trust boundary stated;
  - `evals/RESULTS.md` written;
  - reproducible install and operating procedures exist.

  The human gives final approval. Unverified items are recorded as unverified, never as PASS.
R-Rel7: **After v1.0 (not started now):** implementation workflow, G1 C++ deployment framework, MuJoCo sim2sim, hardware deployment.

