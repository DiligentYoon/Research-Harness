## Research harness (appended section)
- Shared rules: the Research Harness `AGENTS.md` (safety, permission levels, file channel). This file ranks above it for project matters and below safety rules, human instructions, and an approved contract.
- Build and test: `<BUILD COMMAND>`; `<TEST COMMAND>`. Every warning-free build and test command an agent may run as an L0 check is listed here.
- Pinned frameworks and libraries: `<FRAMEWORK>` `<VERSION>` (never upgraded for harness compatibility). Version guard: `<VERSION GUARD COMMAND>`.
- Environments: `<ENVIRONMENT>` at `<PATH>`. Harness tools never run inside it.
- Conventions the code relies on: `<INVARIANT>` (e.g. rotation order, units, frames, rates). Checked by `<VERIFICATION COMMAND>`.
- Contract (research work only): `research/CONTRACT.md`. Approval digests are in run packets. Changing anything frozen → `NEEDS-INPUT`.
- Hardware boundary: `<WHAT AGENTS MAY AND MAY NOT RUN>`. Agents never launch research runs or touch hardware; the human does.
- Researcher-managed dependencies (agents read only): `<DEPENDENCY>`.
