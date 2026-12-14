# Lead's critique of Codex's independent study (T001)

Written after T001 and before reading Codex's T002 critique.

## Verified Codex evidence (spot checks, 2026-12-14)
| Claim | Check | Result |
|---|---|---|
| ENPIRE ships a Claude skill and a security-scan test | `refs/ENPIRE/.claude/skills/enpire/SKILL.md`, `tests/enpire/test_security_scan.py` exist | PROVEN. **Lead missed this.** |
| Superpowers has a skill-invocation test | `refs/superpowers/tests/explicit-skill-requests/run-test.sh` exists | PROVEN. **Lead missed this** (useful for harness eval) |
| repo-harness binds review to author/goal/disposition | `src/core/review/acceptance-receipt.ts` exists | PROVEN (file present; semantics per Codex) |
| Isaac Lab 2.3.2 uses WXYZ; upstream skills assume XYZW | local `source/isaaclab/isaaclab/utils/math.py:156,169` "(w, x, y, z)"; upstream `migrate-from-isaac-gym/SKILL.md:23` "XYZW quaternions" | PROVEN. **Strong evidence** that upstream API skills are unsafe on 2.3.2 |
| 20 of 24 upstream Isaac Lab skills are `status: experimental` | grep on front matter | PROVEN (20) |
| SDD uses brief and report files | `superpowers/skills/subagent-driven-development/SKILL.md` ~L115–125, L215–225 | PROVEN |

## Agreements
Herdr as the single dispatcher; no second scheduler (Symphony, `rh`, `orx`). Persist the file channel. DEVELOP research contracts. DEFER AI-Scientist-v2, MLflow, Lean, Z3, Inspect AI. Pin Isaac Lab at 2.3.2 and never upgrade. Separate upstream Isaac Lab skills by applicability. Preserve failed runs. Author ≠ reviewer, preferably a different model family.

## Where Codex improves on the lead (adopt Codex's position)
1. **Isaac Lab routing**: Codex's five groups beat the lead's binary split. Adopt them.
2. **Version guard**: verify the installed version and block on mismatch, plus boundary tests (quaternion convention, joint order, normalization, reset subsets, one headless step, checkpoint reload). The lead had no executable guard.
3. **Channel hardening**: attempt IDs linked to parent, task hash, base revision, result diff hash, commands and exit codes, atomic publish of the terminal status, a per-worktree mailbox, DONE ≠ acceptance.
4. **Scientific evaluation**: paired seeds, held-out scenarios, per-run aggregation before across-run stats, predeclared seed count, "inconclusive" outcome. The lead under-specified this. `rliable` (Apache-2.0) is a credible reusable component for RL aggregate metrics (IQM, stratified bootstrap); last commit 2024-08, so check dependency pins.
5. **Math checks**: python-control `lyap/dlyap` as an independent numerical oracle alongside SymPy; FD vs autograd Jacobians; termination vs truncation bootstrapping; MARL centralized-critic leakage. The lead lacked domain-specific checks.
6. **Harness-eval fixtures**: forged DONE, stale digest, timeout-then-restart with no duplicate launch, 3.x quaternion trap, disappearing failed seed. Much more concrete than the lead's three tasks.

## Disagreements (lead's position, to be resolved in the exchange)
1. **Superpowers scope.** Codex: adopt TDD, debugging, and verification; adapt writing-plans and review; drop implicit commit and subagent permissions. Lead: install the full plugin in both agents (it ships `.claude-plugin` and `.codex-plugin` and is the maintained unit; cherry-picking forks it), then override autonomy at the project level: research gates are SDD stop conditions. *Proposed:* install the plugin pinned (v7.1.0 @522986d). AGENTS.md declares the precedence "human research gates > skill autonomy rules". Verify with an eval fixture that SDD stops at a contract change. Fall back to an allowlist only if the fixture fails.
2. **K-Dense skills.** Codex: adapt as reference text and isolate the Python helpers. Lead: install a pinned subset through the existing Skills CLI lock (`~/.agents/.skill-lock.json` already records commit and hash). *Proposed:* install, project-scoped, after inspection: `sympy`, `hypothesis-generation`, `experimental-design`, `statistical-analysis`. Helpers run only in a separate analysis venv, never the Isaac Lab env.
3. **Run directory.** Codex: `runs/<attempt>/` holding manifest, logs, metrics, artifacts. Lead: don't duplicate the native run dir. Isaac Lab 2.3.2 already dumps `params/env.yaml`, `params/agent.yaml`, and git state (`train.py` L205, L213–214). *Proposed:* `runs/<attempt>/manifest.yaml` with a pointer to the native dir, content hashes, command, seeds, env lock, contract hash, status; plus the derived eval outputs. Large artifacts stay in place.
4. **Enforcement.** Codex: start manual; a script only after two projects repeat the checks. Also: hard enforcement = restrict launch access to an authorized runner. Lead: one ~30-line `contract-check` (sha256 of frozen files against the approved lock) is the smallest non-procedural check. It runs in the lead's launch preflight and at review. An authorized-runner design is DEFERRED (no multi-user compute yet).
5. **Codex didn't evaluate** the Skills CLI as the distribution mechanism, or Isaac Lab's native logging. Lead considers both reuse-first wins.

## Lead errors acknowledged
- The lead said "ADOPT per project" for Isaac Lab skills before checking the convention conflict. Corrected: only methodology is extracted; no upstream API skill is installed on 2.3.2.
- The lead called the sha256 check "enforcement". Codex is right that the agent can edit the lock as well, so the approved lock must live outside worker write scope (lead-owned; recorded with a human approval line in DECISIONS).
