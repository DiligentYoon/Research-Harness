---
name: math-verification
description: Use when a derivation, control-theoretic claim, gradient, stability or safety condition, reward/dynamics formula, or any mathematical step will influence code or a research claim. Produces a derivation ledger where every step is checked or marked UNVERIFIED.
---

# Math verification (W3; D-018, analysis env only)

A derivation is a ledger, not prose. Every step has its assumptions and **one** check, or is marked **UNVERIFIED**. An UNVERIFIED step blocks any claim that depends on it.

## Procedure
1. Copy `templates/derivation.md` to the project (`research/math/<topic>.md`).
2. For each step, write:
   - the statement;
   - its assumptions: domains and signs, frames, units, dimensions, sample time `dt`, continuous vs discrete, singular cases;
   - the check type, plus the code path that runs it.
3. Check types, strongest first:
   - **Exact (SymPy):** declare assumptions on symbols (`positive=True`, `real=True`). Prove `simplify(lhs - rhs) == 0`, or solve-and-substitute. Treat singular cases separately. A result of `None`/unknown is **inconclusive**, not true.
   - **Numerical oracle:** e.g. a discrete Lyapunov solve (`scipy.linalg.solve_discrete_lyapunov`, with its transpose convention checked) plus the residual `‖AᵀPA − P + Q‖` and the spectral radius `ρ(A) < 1`; finite differences vs autograd, in float64, at random points **away from** contact switches or `abs`/`clip` kinks, with stated tolerances.
   - **Property test:** invariants over random inputs (shapes, symmetry, positive-definiteness, conservation).
   - **UNVERIFIED:** state why. This is visible in the ledger and blocks claims.
4. Run checks only in the **analysis env** (`~/.research-harness/envs/harness-analysis`), CPU only, never in a project environment (D-018). Until that env is installed, checks needing SymPy, SciPy, or torch stay `PENDING-ENV`.
5. Record exact outputs (residuals, tolerances, seeds) in the ledger. Don't paraphrase.

## Rules
- Conclusions hold only under the modeled assumptions. Say so.
- A changed objective, constraint, or criterion found while deriving → `NEEDS-INPUT`. Never adjust it to make a proof go through (S6).
- Domain checks (frames, quaternion order, `dt × decimation`, termination vs truncation) come from ARCHITECTURE §9 and the project adapter. The shared skill holds no version-specific API facts.
