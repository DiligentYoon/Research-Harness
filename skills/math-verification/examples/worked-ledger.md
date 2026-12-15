# Derivation ledger — Analysis environment examples

Context — Step 3.7 checks the math-verification workflow using standalone examples. The two negative controls are the unrestricted identity and the planted transpose error.

Conventions — State coordinates are the standard basis of a dimensionless real two-vector. No orientation or quaternion convention applies. The Lyapunov example is discrete, with one unit of time per update. The identity and Jacobian are static and have no sample time. The numerical examples use float64 on CPU.

| # | Statement | Assumptions | Check (type + command/test id) | Result (verbatim) | Status |
|---|---|---|---|---|---|
| 1a | √(x²) = x | Positive real scalar x. Zero is excluded by the declared domain and also satisfies the equality by direct substitution. | Exact · `run_examples.py`, `check_assumptions` | Output line 1a below | VERIFIED |
| 1b | √(x²) = x for unrestricted real x | Real scalar with no sign assumption. Negative values are included. | Exact · `run_examples.py`, `check_assumptions` | Output line 1b below | FAILED |
| 2 | AᵀPA − P + Q = 0 with ρ(A) < 1 and P ≻ 0 | xₖ₊₁ = Axₖ. A = [[0.8, 0.4], [0, 0.6]], Q = I₂. SciPy solves B P Bᵀ − P + Q = 0, so B = Aᵀ. Check the Frobenius residual and symmetry before using the smallest symmetric eigenvalue. | Numerical oracle · `run_examples.py`, `check_lyapunov` | Output line 2 below | VERIFIED |
| 3 | The central-difference Jacobian agrees with torch autograd | f(u,v) = (u² + max(v,0), uv + abs(u)). Both coordinates have magnitude at least 0.25 in the sampled set. The finite-difference stencil stays in one smooth region because the step is smaller than that margin. The derivative at either kink is outside scope. | Numerical oracle · `run_examples.py`, `check_jacobian` | Output line 3 below | VERIFIED |
| 4 | Planted wrong step substitutes B = A and claims the result satisfies the target in step 2 | Same A and Q. The wrong solve should satisfy SciPy's equation while violating the target equation. | Numerical oracle · `run_examples.py`, `check_lyapunov` | Output line 4 below | FAILED |

Run from the repository root with the analysis interpreter.

```bash
/home/aisl_hong/.research-harness/envs/harness-analysis/bin/python -I -B skills/math-verification/examples/run_examples.py
```

Verbatim output

```text
1a VERIFIED=True | positive x: simplify(sqrt(x**2) - x) = 0
1b NOT PROVABLE | real x without a sign assumption: difference = -x + Abs(x), at x=-1: 2
2 VERIFIED=True | rho(A)=0.800000, min_eig(P)=1.407125, symmetry=0.000e+00, residual=3.140e-16, atol=1.0e-12
4 FAILED (planted omitted transpose) | target residual=2.088e+00, SciPy convention residual=4.578e-16, atol=1.0e-12
3 VERIFIED=True | seed=202, points=16, min_abs=0.251802, margin=0.25, step=1.0e-05, max_abs_error=5.096e-11, atol=1.0e-09, rtol=1.0e-08
Overall: PASS
```

Dependent claims — The positive identity, the discrete Lyapunov result for the stated A and Q, and Jacobian agreement on the sampled smooth points depend on 1a, 2 and 3 respectively. Step 1b blocks the unrestricted real identity, and step 4 blocks using the untransposed solve for the target equation. The overall exit status verifies the expected positive and negative outcomes.
