#!/usr/bin/env python3
"""Offline tests for tools/imu_calibration.py (synthetic samples, no ROS, no hardware)."""
import ast
import importlib.util
import json
import math
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("imu_calibration", ROOT / "tools/imu_calibration.py")
ic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ic)


def window(n=900, accel=(0.03, 0.035, 1.004), bias=(-0.4, 2.16, -0.86), noise=0.12, seed=1, **over):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        s = dict(boot=1, session=7, us=i * 30000, left=-31043, right=128204, pwm=[0, 0],
                 imu=[*(a + rng.gauss(0, 0.002) for a in accel), *(b + rng.gauss(0, noise) for b in bias)])
        out.append(s)
    for key, value in over.items():
        out[n // 2][key] = value
    return out


def tilted(angle_deg, axis, sign=1):
    a = [0.0, 0.0, math.cos(math.radians(angle_deg))]
    a[axis] = sign * math.sin(math.radians(angle_deg))
    return a


class Bias(unittest.TestCase):
    def test_bias_and_variance(self):
        r = ic.stationary_stats(ic.check_window(window(), 100))
        for got, want in zip(r["gyro_bias_deg_s"], (-0.4, 2.16, -0.86)):
            self.assertAlmostEqual(got, want, delta=0.02)
        self.assertAlmostEqual(r["gyro_variance_rad2_s2"][2], math.radians(0.12) ** 2, delta=1e-6)
        self.assertAlmostEqual(r["accel_norm_g"], 1.005, delta=0.003)

    def test_rejects_touch_motion_and_motors(self):
        with self.assertRaisesRegex(ic.ImuError, "dao động"):
            ic.stationary_stats(window(noise=1.0))
        with self.assertRaisesRegex(ic.ImuError, "bánh xe"):
            ic.check_window(window(left=-31000), 100)
        with self.assertRaisesRegex(ic.ImuError, "PWM"):
            ic.check_window(window(pwm=[30, 0]), 100)
        with self.assertRaisesRegex(ic.ImuError, "boot/session"):
            ic.check_window(window(session=8), 100)
        with self.assertRaisesRegex(ic.ImuError, "IMU"):
            ic.check_window(window(imu=None), 100)
        with self.assertRaisesRegex(ic.ImuError, "mẫu"):
            ic.check_window(window(n=10), 100)


class Axes(unittest.TestCase):
    def test_matching_axes(self):
        v = ic.axes_verdict([0, 0, 1], tilted(15, 0), tilted(12, 1))
        self.assertTrue(v["matches_urdf"], v["problems"])
        self.assertEqual((v["base_x"]["angle_deg"], v["base_y"]["angle_deg"]), (15.0, 12.0))

    def test_swapped_or_inverted_axes_detected(self):
        swapped = ic.axes_verdict([0, 0, 1], tilted(15, 1), tilted(15, 0))
        self.assertFalse(swapped["matches_urdf"])
        self.assertEqual(len(swapped["problems"]), 2)
        s15, c15 = math.sin(math.radians(15)), math.cos(math.radians(15))
        # Sensor z mounted down and x backwards: gravity reads -z, nose-up reads -x.
        inverted = ic.axes_verdict([0, 0, -1], [-s15, 0, -c15], [0, s15, -c15])
        self.assertEqual(len(inverted["problems"]), 2)

    def test_too_small_tilt(self):
        v = ic.axes_verdict([0, 0, 1], tilted(3, 0), tilted(12, 1))
        self.assertFalse(v["matches_urdf"])
        self.assertIn("kê cao hơn", v["problems"][0])


class Tap(unittest.TestCase):
    def test_shake_level_separates_rest_and_tap(self):
        rest = ic.shake_level(window(n=15))
        tapped = ic.shake_level(window(n=15, noise=3.0))
        self.assertLess(rest, 0.3)
        self.assertGreater(tapped, 1.0)
        self.assertIsNone(ic.shake_level(window(n=2)))


class Capture(unittest.TestCase):
    def test_record_needs_fresh_telemetry(self):
        clock = [10.0]
        cap = ic.Capture(clock=lambda: clock[0])
        with self.assertRaisesRegex(ic.ImuError, "telemetry"):
            cap.record(0.0, sleep=lambda _s: None)

        def feed(_s):
            for s in window(n=20):
                cap.on_telemetry(json.dumps(dict(s, imu=s["imu"])))
        cap.on_telemetry(json.dumps(window(n=1)[0]))
        self.assertEqual(len(cap.record(0.0, sleep=feed)), 20)


class ReadOnly(unittest.TestCase):
    def test_no_publisher_serial_or_config_write(self):
        source = (ROOT / "tools/imu_calibration.py").read_text()
        tree = ast.parse(source)
        calls = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        self.assertFalse({"create_publisher", "publish"} & calls)
        self.assertNotIn("import serial", source)
        self.assertNotIn("robot.yaml\").write", source)
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "write_text":
                self.assertEqual(n.func.value.left.id, "path")

    def test_cli_requires_power_off(self):
        with self.assertRaises(SystemExit):
            ic.main(["bias"])


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
