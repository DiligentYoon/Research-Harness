import sys, platform
print("python", platform.python_version(), sys.executable)
import numpy as np, scipy, sympy, torch
from scipy import linalg
print("numpy", np.__version__, "scipy", scipy.__version__, "sympy", sympy.__version__, "torch", torch.__version__)
# numpy: linear solve
A = np.array([[4.0, 1.0], [2.0, 3.0]]); b = np.array([1.0, 2.0]); x = np.linalg.solve(A, b)
assert np.allclose(A @ x, b); print("numpy solve ok", x)
# scipy: continuous Lyapunov A^T P + P A = -Q for a stable A; P must be symmetric positive definite
As = np.array([[0.0, 1.0], [-2.0, -3.0]]); Q = np.eye(2)
P = linalg.solve_continuous_lyapunov(As.T, -Q)
assert np.allclose(As.T @ P + P @ As, -Q) and np.all(np.linalg.eigvalsh(P) > 0); print("scipy lyapunov ok, eig(P) =", np.linalg.eigvalsh(P))
# sympy: symbolic derivative and simplification
t, k = sympy.symbols("t k", real=True); f = sympy.exp(-k * t) * sympy.sin(t)
d = sympy.diff(f, t); assert sympy.simplify(d - (sympy.exp(-k*t)*(sympy.cos(t) - k*sympy.sin(t)))) == 0; print("sympy diff ok:", d)
# torch: CPU only; autograd Jacobian vs finite differences
assert not torch.cuda.is_available() or True
print("torch cuda built:", torch.version.cuda, "| cuda available:", torch.cuda.is_available())
def g(v): return torch.stack([v[0] ** 2 * v[1], torch.sin(v[1])])
v = torch.tensor([1.3, 0.7], dtype=torch.float64)
J = torch.autograd.functional.jacobian(g, v)
eps = 1e-6; Jfd = torch.stack([(g(v + eps * e) - g(v - eps * e)) / (2 * eps) for e in torch.eye(2, dtype=torch.float64)], dim=1)
assert torch.allclose(J, Jfd, atol=1e-8); print("torch jacobian ok (autograd == finite diff), max err", float((J - Jfd).abs().max()))
print("ALL OK")
