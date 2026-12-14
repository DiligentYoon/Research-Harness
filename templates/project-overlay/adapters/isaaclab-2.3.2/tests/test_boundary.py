"""F-VER-1: CPU boundary tests with positive and negative controls (no simulator imports).
Run from the adapter directory: /usr/bin/python3 -I -S -B -m unittest discover -s tests -t .
(-I drops the script dir, so the test adds the adapter dir explicitly.)
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import conventions as cv  # noqa: E402
import version_guard as vg  # noqa: E402

A = math.pi / 2


class Quaternion(unittest.TestCase):
    def test_positive_control_wxyz(self):
        ok, why = cv.check_quat_convention(cv.yaw_quat_wxyz(A), A)
        self.assertTrue(ok, why)

    def test_negative_control_xyzw_is_caught(self):
        w, x, y, z = cv.yaw_quat_wxyz(A)
        ok, _ = cv.check_quat_convention((x, y, z, w), A)  # XYZW fed where WXYZ is expected
        self.assertFalse(ok)

    def test_non_unit_rejected(self):
        self.assertFalse(cv.check_quat_convention((2.0, 0, 0, 0), 0.0)[0])


class Timing(unittest.TestCase):
    def test_policy_period_and_steps(self):
        self.assertAlmostEqual(cv.policy_period(0.005, 4), 0.02)
        self.assertEqual(cv.episode_steps(20.0, 0.005, 4), 1000)

    def test_negative_control_bad_decimation(self):
        with self.assertRaises(ValueError):
            cv.policy_period(0.005, 0)


class Interfaces(unittest.TestCase):
    def test_batch_shape(self):
        self.assertTrue(cv.check_batch_shape((4096, 48), 4096, (48,))[0])
        self.assertFalse(cv.check_batch_shape((48, 4096), 4096, (48,))[0])

    def test_joint_order_negative_control(self):
        sim = ["hip_l", "knee_l", "hip_r", "knee_r"]
        self.assertTrue(cv.check_joint_order(sim, list(sim))[0])
        ok, why = cv.check_joint_order(sim, ["hip_l", "hip_r", "knee_l", "knee_r"])
        self.assertFalse(ok)
        self.assertIn("permutation", why)

    def test_termination_vs_truncation(self):
        self.assertEqual(cv.bootstrap_mask([True, False, False], [False, True, False]), [0.0, 1.0, 1.0])


class VersionGuard(unittest.TestCase):
    LOCK = {"isaaclab_repo_version": "2.3.2", "distributions": {"isaaclab": "0.54.2", "torch": "2.7.0+cu128"}}

    def test_positive_control(self):
        have = {"isaaclab": {"version": "0.54.2", "editable": None}, "torch": {"version": "2.7.0+cu128", "editable": None}}
        self.assertEqual(vg.guard(self.LOCK, have, "2.3.2"), ([], []))

    def test_negative_controls(self):
        have = {"isaaclab": {"version": "0.60.0", "editable": "file:///home/u/IsaacLab/source/isaaclab"}}
        problems, warnings = vg.guard(self.LOCK, have, "3.0.0")
        self.assertEqual(len(problems), 3)  # repo version, isaaclab version, torch missing
        self.assertTrue(any("editable" in w for w in warnings))


if __name__ == "__main__":
    unittest.main()
