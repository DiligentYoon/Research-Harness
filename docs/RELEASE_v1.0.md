# Research Harness v1.0: Release Report (2026-12-15)

**Status: RELEASED. Human decision GO, 2026-12-15 (R-Rel7, D-026).**
- Baseline: commit `a44c35b`, master, local only, never pushed.
- Scope: D-022 feature freeze. Step 3.9 vendored skills are out of scope and inactive.

## 1. Release criteria (R-Rel1–7)

| Criterion | Status | Evidence |
|---|---|---|
| Required Phase 3 gates passed | MET | Steps 3.1–3.8 and 3.10 PASS. Gate 1 (D-024) and gate 2 (SETUP) passed. 3.5 and 3.6 were accepted on the real protected path |
| All blocking fixtures pass | MET | 13/13 fixtures in `evals/RESULTS.md`; F-GATE-2 and F-REC-1 were also run live |
| Phase 4 end-to-end validation done | MET | Delegation, context loading, independent review, permission re-probe, session recovery, S vs H comparison, GPU smoke S002 |
| No open BLOCKING or MAJOR issue | MET | Last review T021: 0 / 0. The gate-1 files are byte-identical to the approved digests, and the installed tools match D-024 |
| Limitations and trust boundary stated | MET | §3 below, `docs/review/GATE1_REVIEW.md` §§2 and 6, `docs/PROTECTED_OPS.md` §4 |
| `evals/RESULTS.md` | MET | Final tables |
| Reproducible install and operating procedure | MET | `docs/SETUP.md` (AppArmor, sandbox flags, status lines, resume), `docs/PROTECTED_OPS.md` (install, approve, seal, reserve, launch, consume), `docs/DEPENDENCY_INVENTORY.md` (60-package offline env) |
| Human final approval | MET: GO (2026-12-15) | D-026 |

## 2. Results summary
- **Steps and gates:**
  - 3.1 schemas, 3.2 rule quiz 6/6 ×2, 3.3 channel, 3.4 gates 1 and 2: PASS.
  - 3.5: 4 approved runs passed; 10 tampered requests and 1 over-budget request were refused.
  - 3.6: 4 CPU runs with admissible audit and rejected negative controls. The toy decision was "inconclusive" per the contract.
  - 3.7 math (planted transpose detected), 3.8 cross-model review (T022 drill plus 2 real review catches), 3.10 adapter on CPU: PASS.
- **Comparison (n = 3, descriptive):**
  - Both conditions: 3/3 success, 5/5 planted errors found, 0 false alarms, 0 interventions.
  - S was 2–5× faster and used no Codex quota.
  - H's review loop caught 2 additional real defects.
  - H recovered correctly from a mid-task kill; S recovery was not exercised.
  - No superiority claim is made.
- **GPU smoke (Isaac Lab 2.3.2):**
  - S001 FAIL, kept: the smoke script omitted `multi_agent=False`.
  - S002 PASS: headless G1-loco with 2 envs and 64 steps, finite; checkpoint reload exact; scratch-clone imports.
- **Permission boundary:**
  - Sandbox denies writes outside the cwd and to protected paths, and blocks IP sockets and the Herdr socket.
  - Incident D-025: an agent sudo attempt was blocked before execution. Agents never use sudo.

## 3. Known limitations (V1; not security guarantees)
1. **Acceptance and launch:** the link between acceptance and launch is procedural. The checker does not read acceptance records.
2. **TOCTOU:** the windows are covered by operator procedure: one operator per project, and release only for never-launched runs.
3. **Lead has no OS sandbox:** its boundary is the Claude Code permission layer plus the rules (D-025).
4. **Codex sandbox:**
   - it can read `~/.codex/auth.json` and most of `$HOME`;
   - AF_UNIX sockets can be created;
   - device isolation is untested.
5. **Redaction is best-effort:**
   - a home-path leak was caught and amended twice;
   - `redact.py` masks a JSON key named `pass` (false positive).
6. **Wrapper enforcement:** the launch wrapper cannot stop direct launches outside it (operator discipline).
7. **Comparison:** small n; the lead was both grader and key author; the H prompt conflicted with lead-store use.
8. **Smoke output:** the console PASS line is lost to stdout buffering; `report.json` is the record.

## 4. Mandatory before Phase 5 (real research use)
1. **Editable installs** in `risk_flow` load the original checkouts, so they are outside the sealed snapshot. Must be resolved before any real experiment (D-023).
2. **`tree_files` rejects git submodules** (mode 160000), so a Risk-Flow-Control snapshot with AISL-RL cannot be sealed (D-024).
3. **`.gitignore` excludes `**/*.md`:** add exceptions only for the needed files (D-023).
4. **Control rates:** p01 runs at 100 Hz and p02/p03 at 50 Hz. A research-code consistency review is needed (D-023).
5. **Project adapter binding:**
   - frames, joint order, and reward/termination interface (reward shape `[4, 1]` for 2 envs seen in S002);
   - quaternion convention;
   - dt and decimation per task.

## 5. Recommendation
**GO for Research Harness v1.0**, scoped as the validated V1 harness. Under it:
- humans launch all simulator and GPU runs;
- 3.9 is inactive;
- the §3 limitations are accepted.

**Real research experiments stay blocked** until the §4 items are resolved under separate approval. Hardware remains prohibited.
