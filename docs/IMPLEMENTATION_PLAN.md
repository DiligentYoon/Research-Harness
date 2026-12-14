# Implementation Plan (revision 4; direction approved 2026-12-14; only step 3.0 authorized)

Principles:
- Each step is verified before the next.
- Upstream reuse; no rewrite of equivalent functionality.
- No changes to existing research repositories.
- Author ≠ reviewer (cross-family), and every step goes through the file channel with acceptance per ARCHITECTURE §6.
- Schemas and fixture specs come before their consumers [T003 M6].
- Dependency approval comes before any third-party execution [M7].

**Release gate:** any failed blocking fixture means no-go, including F-CH-3 (rejecting valid work).

**Bootstrap [V3]:** steps 3.0–3.3 use the bootstrap v0 channel plus manual digest-bound review: the lead records the reviewed file digests, as in T003/T005. Protocol v1 becomes mandatory only after F-CH-1…3 and F-ISO-1 pass at the end of 3.3.

## Phase 3 — Implementation

| Step | Deliverable | Owner → Reviewer | Verification | Human approval point |
|---|---|---|---|---|
| 3.0 | Dependency inventory: every package, skill, and tool the plan would install or execute (Superpowers allowlist, K-Dense sympy + hypothesis-generation + their imports, SymPy, python-control, rliable, PyYAML?), with source, version, license, and target env (harness analysis venv, **never** the Isaac Lab env) | lead → codex | Inventory is complete against the plan; licenses are recorded | **Yes**: approve the inventory and the analysis venv |
| 3.1 | `schemas/` (approval, task, result, run manifest, acceptance) + `evals/fixtures/` **specs** for all F-* | lead → codex | Each schema has one valid and one invalid example; each fixture has its pass/fail rule | — |
| 3.2 | Root `AGENTS.md` / `CLAUDE.md` / `README.md` final (D-011 precedence, roles, D-012) | lead → codex | Both agents in fresh sessions answer 6 rule questions from context (transcripts saved) | — |
| 3.3 | `skills/file-channel/` v1 + lead store `~/.research-harness/<project>/{issued,acceptance}` + acceptance checklist + sandboxed re-run procedure (`codex sandbox`, workspace-write, fresh clone) | lead → codex | F-CH-1, F-CH-2 (incl. replaced brief, forged acceptance, out-of-scope commit, stale result), F-CH-3, F-ISO-1 | — |
| 3.4 | `scripts/contract-check` + `scripts/research-launch` (stdlib Python, strict JSON) + unit tests | codex → lead | F-GATE-2 cases as unit tests; valid packet → exit 0; the wrapper execs only the verified argv from the sealed copy | **Yes, two gates:** (1) the human **reviews the checker and wrapper source and tests** (D-016); (2) the human installs them root-owned with standard tools and creates `/var/lib/research-{approvals,runs}`. Neither is ever executed as root. The lead then verifies owner, mode, and parent-directory permissions and records them in SETUP |
| 3.5 | `skills/research-contract/` + `CONTRACT.md` template (incl. M1 freezes) | lead → codex | A toy contract → approval payload → contract-check passes; F-GATE-1 dry run | **Yes**: the human writes the toy approval with `sudo` (exercises the real path) |
| 3.6 | `skills/experiment-loop/` + run manifest, EXP note, ledger, launch-packet templates; redaction step (D-013) | lead → codex | CPU toy experiment (no simulator): launch packet → **human runs it** → manifest with job identity; failed run preserved; F-SCI-1, F-SCI-2, F-PRIV-1, F-REC-1 | **Yes**: the human launches the toy runs |
| 3.7 | `skills/math-verification/` + derivation template + domain check catalog (ARCHITECTURE §9) | codex → lead | Worked examples in the analysis venv: SymPy identity with assumptions; `dlyap` residual on a 2×2 system; FD vs autograd; a planted wrong step flagged UNVERIFIED/failed | — |
| 3.8 | `skills/cross-model-review/` + templates | lead → codex | A planted bug and a planted evaluator drift are both found; model relation recorded | — |
| 3.9 | Third-party skill install at **project scope in this harness repo only**: Superpowers allowlist + K-Dense pilot; `skills/INVENTORY.md` (source, commit, folder hash) | lead → codex | Copy mode (DEPENDENCY_INVENTORY §3): provenance verified, license notices preserved; discovery in both agents; hash match; clean restore from INVENTORY; excluded skills absent; K-Dense validators pass valid and reject invalid fixtures via the inspected runner. Skills CLI deferred | **Yes**: per-install approval |
| 3.10 | `templates/project-overlay/` + `adapters/isaaclab-2.3.2/` **template** (filled per project, outside the shared harness): version guard; quaternion convention (WXYZ); coordinate frames; physics timestep and control decimation; tensor dimensions; reward and termination interfaces (`terminated` vs `time_outs`). **CPU-executable** boundary tests with positive + negative controls | codex → lead | Dry-run copy into a **scratch clone** (never the original repo): no overwrite of existing AGENTS/CLAUDE files; F-VER-1 on CPU | **Yes**: scope of the scratch-clone test |

The human may stop or reorder after any step.

## Phase 4 — Verification
1. ARCHITECTURE §11 fixtures: all blocking fixtures pass, or no-go.
2. Phase 4 checks: delegation, context loading, W1 on a toy repo, independent review, permission boundaries (re-run SETUP probes + T004), session recovery (kill and restart; ambiguous RUN held).
3. Installed-environment checks (Isaac Lab 2.3.2 headless step, checkpoint reload): **human-launched** with GPU approval; recorded as pending if not run.
4. Controlled comparison (human condition 6): single-agent workflow vs multi-agent harness on small, reproducible tasks, with identical inputs and budget. Metrics: task success rate, mathematical and implementation error detection, human interventions, execution time, token consumption, session recovery, evidence traceability. Reported with sample counts and no assumption of multi-agent superiority. Done before any live research use.
5. Results → `evals/RESULTS.md`, `docs/PROGRESS.md`; go/no-go → human.

## Phase 5 — First project adoption (separate approval)
1. The human chooses a repo (e.g. AISL-RL).
2. The overlay goes on a branch in a worktree. Existing CLAUDE.md/AGENTS.md are preserved.
3. The adapter is filled from local v2.3.2 source.
4. The first contract is written with the researcher.
5. D-012 is reconsidered only with an isolated-runner proposal.

## Activation preconditions (from T006; must hold before the affected component is used)
- **Privileged staging (before the 3.4 install):**
  - Export, packet parsing, checking, and launching run **as the user** (D-016).
  - Privileged actions are human-invoked standard tools only: `cp --no-dereference` into protected staging (abort on any symlink), `chown`/`chmod`, and `tee -a` for reservations. The user-level checker then re-verifies the sealed tree hash against the reviewed tree.
  - Both executables are pinned by sha256.
  - Tested beforehand in a disposable environment: malformed input, symlink/escape entries, read-only source, output separation, unprivileged exec.
- **Reservation serialization (before the 3.4 install):** a project-wide lock (`flock`) spans recheck and durable reservation. Test: two concurrent requests for the last budget slot → exactly one succeeds.
- **Candidate commit (in 3.3):** when the worker cannot commit, the lead materializes a temporary candidate commit from the scoped submission, verifies the identical tree hash, and runs the sandboxed re-runs on it. Integration is deferred until acceptance. Exercised in F-CH-3.
- **Fixture split:** F-GATE-2a covers invalid inputs, which must be refused. F-GATE-2b covers edits to the original checkout after sealing: the sealed run is unaffected and the reviewed tree hash is required.
- **Parser tests:** reject duplicate keys **and non-finite numbers** (NaN, Infinity).
- **Evidence labels:** the REFERENCE_STUDY inventory rows get explicit P/E/U keys and pinned paths (step 3.1 housekeeping).

## Open items to resolve during Phase 3
- Can Codex commit inside a `git worktree`? Worktree metadata lives in the main repo's `.git/worktrees/`, outside its writable cwd. Test in 3.3. If not, the lead commits on the worker's behalf after acceptance.
- Skills CLI project-scope and local-source behavior (3.9).
- The Superpowers Codex plugin declares `"hooks": {}`; confirm skill discovery without hooks (3.9).
