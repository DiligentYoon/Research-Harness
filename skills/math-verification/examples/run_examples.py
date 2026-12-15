"""CPU-only worked checks for the math-verification skill."""
import numpy as np
import sympy as sp
import torch
from scipy.linalg import solve_discrete_lyapunov


def check_assumptions():
    positive_x = sp.Symbol("x", positive=True)
    real_x = sp.Symbol("x", real=True)
    positive_difference = sp.simplify(sp.sqrt(positive_x**2) - positive_x)
    real_difference = sp.simplify(sp.sqrt(real_x**2) - real_x)
    negative_witness = real_difference.subs(real_x, -1)
    verified = positive_difference == 0
    unrestricted_unproved = real_difference != 0 and negative_witness == 2
    print(f"1a VERIFIED={verified} | positive x: simplify(sqrt(x**2) - x) = {positive_difference}")
    unrestricted_status = "NOT PROVABLE" if unrestricted_unproved else "UNEXPECTED"
    print(f"1b {unrestricted_status} | real x without a sign assumption: difference = {real_difference}, "
          f"at x=-1: {negative_witness}")
    return verified and unrestricted_unproved


def check_lyapunov():
    # Non-normal A makes the two transpose conventions distinguishable.
    a = np.array([[0.8, 0.4], [0.0, 0.6]], dtype=np.float64)
    q = np.eye(2, dtype=np.float64)
    atol = 1e-12
    p = solve_discrete_lyapunov(a.T, q)  # SciPy solves B P B.T - P + Q = 0.
    residual = np.linalg.norm(a.T @ p @ a - p + q, ord="fro")
    symmetry_error = np.linalg.norm(p - p.T, ord="fro")
    spectral_radius = np.max(np.abs(np.linalg.eigvals(a)))
    min_eigenvalue = np.min(np.linalg.eigvalsh(p))
    verified = (residual <= atol and symmetry_error <= atol
                and spectral_radius < 1 and min_eigenvalue > 0)
    print(f"2 VERIFIED={verified} | rho(A)={spectral_radius:.6f}, "
          f"min_eig(P)={min_eigenvalue:.6f}, symmetry={symmetry_error:.3e}, "
          f"residual={residual:.3e}, atol={atol:.1e}")

    wrong_p = solve_discrete_lyapunov(a, q)  # Planted error: omitted transpose.
    wrong_residual = np.linalg.norm(a.T @ wrong_p @ a - wrong_p + q, ord="fro")
    scipy_residual = np.linalg.norm(a @ wrong_p @ a.T - wrong_p + q, ord="fro")
    detected = bool(np.isfinite(wrong_residual) and wrong_residual > atol
                    and scipy_residual <= atol)
    status = "FAILED" if detected else "UNDETECTED"
    print(f"4 {status} (planted omitted transpose) | target residual={wrong_residual:.3e}, "
          f"SciPy convention residual={scipy_residual:.3e}, atol={atol:.1e}")
    return bool(verified), detected


def numpy_function(x):
    u, v = x
    return np.array([u**2 + max(v, 0.0), u * v + abs(u)], dtype=np.float64)


def torch_function(x):
    u, v = x.unbind()
    return torch.stack((u.square() + v.relu(), u * v + u.abs()))


def check_jacobian():
    seed = 202
    count = 16
    margin = 0.25
    step = 1e-5
    atol = 1e-9
    rtol = 1e-8
    rng = np.random.default_rng(seed)
    points = rng.choice([-1, 1], size=(count, 2)) * rng.uniform(margin, 2.0, size=(count, 2))
    offsets = step * np.eye(2, dtype=np.float64)
    max_error = 0.0
    verified = bool(np.min(np.abs(points)) >= margin > step)
    for x in points:
        finite_difference = np.column_stack([
            (numpy_function(x + delta) - numpy_function(x - delta)) / (2 * step)
            for delta in offsets
        ])
        x_torch = torch.tensor(x, dtype=torch.float64, device="cpu")
        autograd = torch.autograd.functional.jacobian(torch_function, x_torch).numpy()
        max_error = max(max_error, float(np.max(np.abs(finite_difference - autograd))))
        verified &= bool(np.allclose(finite_difference, autograd, atol=atol, rtol=rtol))
    print(f"3 VERIFIED={verified} | seed={seed}, points={count}, min_abs={np.min(np.abs(points)):.6f}, "
          f"margin={margin:.2f}, step={step:.1e}, max_abs_error={max_error:.3e}, "
          f"atol={atol:.1e}, rtol={rtol:.1e}")
    return verified


def main():
    assumptions_ok = check_assumptions()
    lyapunov_ok, wrong_step_detected = check_lyapunov()
    jacobian_ok = check_jacobian()
    success = assumptions_ok and lyapunov_ok and jacobian_ok and wrong_step_detected
    print(f"Overall: {'PASS' if success else 'FAIL'}")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
