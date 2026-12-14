---
name: experiment-loop
description: Use when running a research iteration under an approved contract, preparing a launch packet, recording a run, auditing experiment results, or deciding keep/discard/inconclusive. Requires an approved research contract first.
---

# Experiment loop (W2 steps 1–8; D-012, D-013)

**Agents never launch simulator, GPU, or budgeted runs in V1.** They prepare packets; the human seals, reserves, and launches (docs/PROTECTED_OPS.md §3).

## One iteration
1. **EXP note:** `experiments/notes/EXP-<n>.md` from `templates/EXP.md`, linking the approval sha256 and the hypothesis.
2. **Implement** via W1 (file channel) through acceptance only; no merge before evaluation.
3. **Offline evidence:** unit and CPU tests, adapter boundary tests, and the relevant domain checks (ARCHITECTURE §9).
4. **Launch packet:** `experiments/runs/<RUN>.json` (`run/1`, `launch: null`, `outcome: null`), one per run, smoke first. Append a `planned` line to `experiments/ledger.jsonl` (format in `templates/ledger.md`). Then stop: `NEEDS-INPUT — launch packet <RUN> ready (human seal/reserve/launch)`.
5. **After the human reports the launch:** check that `<run-dir>/launch.json` exists. A reserved RUN without it is **ambiguous**: hold for the human. Never relaunch or release budget on your own (F-REC-1).
6. **Collect:**
   - Copy the metrics and log *paths* and their sha256 into the manifest `outcome`.
   - Run `scripts/redact.py` over anything you persist (D-013).
   - Failed or crashed runs are recorded, never deleted.
7. **Audit before any claim:** `/usr/bin/python3 -I -S -B scripts/exp_audit.py --ledger experiments/ledger.jsonl --claim claim.json --primary-metric <metric named in CONTRACT.md>`. It enforces:
   - every reserved RUN is in the denominator;
   - no selection on test data;
   - ambiguous runs are flagged.
8. **Review** (cross-model-review), then **decide** keep / discard / crash / invalid / inconclusive in `experiments/decisions.md`. End with `NEEDS-INPUT` for the next research decision.

## Never
- Change metrics, seeds, the evaluator, budgets, or splits (→ research-contract, new approval).
- Report a subset of seeds, or a best-of-N without saying so.
- Persist secrets, tokens, or private paths in notes, manifests, or logs.
