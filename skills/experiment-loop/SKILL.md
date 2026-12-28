---
name: experiment-loop
description: Use when running a research iteration under an approved contract, preparing a launch packet, recording a run, auditing experiment results, or deciding keep/discard/inconclusive. Requires an approved research contract first.
---

# Experiment loop (W2 steps 1–8; D-012, D-013)

**Agents never launch simulator, GPU, or budgeted runs in V1.** They prepare packets; the human seals, reserves, and launches (docs/PROTECTED_OPS.md §3).

## One iteration
1. **EXP note:** `experiments/notes/EXP-<n>.md` from `templates/EXP.md`, linking the approval sha256 and the hypothesis.
1a. **Math (before implementation):** if a derivation, gradient, stability or safety condition is involved, run W3 (`math-verification`) first. A non-VERIFIED step blocks the claim that depends on it.
2. **Implement** via W1 (file channel) through acceptance only; no merge before evaluation.
3. **Offline evidence:** unit and CPU tests, adapter boundary tests, and the relevant domain checks (ARCHITECTURE §9).
4. **Launch packet:** `experiments/runs/<RUN>.json` (`run/1`, `launch: null`, `outcome: null`), one per run, smoke first. The packet is **immutable** after this point; its sha256 binds every later record. Append one `plan/1` line to `experiments/ledger.jsonl` (`templates/ledger.md`). Then stop: `NEEDS-INPUT — launch packet <RUN> ready (human seal/reserve/launch)`.
5. **After the human reports the launch:**
   - Check `<runs-root>/<RUN>/launch.json` and `launch_failed.json`.
   - `launch.json` records intent before exec, so it is not proof that the job ran. Reconcile it with `launch_failed.json` and the job state the human observed.
   - A reserved RUN without `launch.json` is **ambiguous**: hold for the human. Never relaunch or release budget on your own (F-REC-1).
6. **Collect:**
   - Write `experiments/outcomes/<RUN>.json` (`outcome/1`): exit code, metric name and value (null unless the run succeeded), and artifact paths under the run dir with sha256. **Never edit the packet.**
   - Check the persisted records: `/usr/bin/python3 -I -S -B scripts/redact.py --check <runs-root>/<RUN>/launch.json experiments/outcomes/<RUN>.json`. Exit 1 → hold and tell the human. Restricted originals stay outside the repo; evidence keeps redacted copies (`redact.py --json` for structured records).
   - Failed or crashed runs are recorded, never deleted.
7. **Audit before any claim:**
   ```
   /usr/bin/python3 -I -S -B scripts/exp_audit.py --plan experiments/ledger.jsonl --packets experiments/runs \
       --outcomes experiments/outcomes --budget <protected budget.jsonl> --runs-root <runs-root> \
       --primary-metric <CONTRACT primary metric> --eval-split <CONTRACT held-out split> --arms <CONTRACT arms> --seeds <CONTRACT eval seeds> --claim claim.json
   ```
   This is structural only. It checks:
   - every reserved RUN is classified;
   - each claimed value equals the evidence value by RUN ID;
   - required arms and seeds are covered, with no duplicate seeds;
   - no training or selection on test data.

   Ambiguous or pending runs hold the claim.
8. **Evaluate** per the contract:
   - paired per-run comparison on the same seeds and scenarios;
   - aggregate per run, then across runs;
   - interval estimate (CI method fixed in CONTRACT.md).

   The decision is **inconclusive** when the interval crosses the decision threshold.

   When an independent reading of the results would help, run a research discussion (skill `research-discussion`) with the evidence. It is advisory and does not replace step 9.
9. **Review** (`cross-model-review`): the cross-family reviewer **independently reconstructs at least one reported number from raw logs** on the sealed snapshot and checks the baseline, the frozen evaluator, and failure accounting. A claim with missing evidence is held, not softened.
10. **Decide** keep / discard / crash / invalid / inconclusive in `experiments/decisions.md`. The outcome records hold the facts, decisions.md the interpretation. End with `NEEDS-INPUT` for the next research decision.

## Never
- Change metrics, seeds, the evaluator, budgets, or splits (→ research-contract, new approval).
- Report a subset of seeds, or a best-of-N without saying so.
- Persist secrets, tokens, or private paths in notes, manifests, or logs.
