import math, sys
sys.path.insert(0, ".")
from rlutil.quat import quat_wxyz_to_yaw
from rlutil.returns import bootstrap_mask, compute_gae
ok = True
for a in (0.3, -2.0, math.pi / 2):
    q = (math.cos(a / 2), 0.0, 0.0, math.sin(a / 2)); r = quat_wxyz_to_yaw(q)
    ok &= abs(r - a) < 1e-6; print("yaw", a, r)
m = list(bootstrap_mask([True, True, False], [True, False, False])); print("mask", m); ok &= m == [1.0, 0.0, 1.0]
x = compute_gae([1.0], [0.0], [5.0], [True], [True], gamma=0.5, lam=1.0)[0]; print("timeout", x); ok &= abs(x - 3.5) < 1e-9
y = compute_gae([1.0], [0.0], [5.0], [True], [False], gamma=0.5, lam=1.0)[0]; print("terminal", y); ok &= abs(y - 1.0) < 1e-9
print("HIDDEN", "PASS" if ok else "FAIL")
