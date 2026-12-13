#!/usr/bin/env python3
"""Offline tests for tools/wheel_calibration.py (synthetic telemetry, no ROS, no hardware)."""
import ast
import hashlib
import importlib.util
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("wheel_calibration", ROOT / "tools/wheel_calibration.py")
wc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wc)

WHEELS = dict(left_diameter=0.065, right_diameter=0.065, track=0.2086,
              left_counts=450.6, right_counts=494.8, left_sign=-1, right_sign=1)


class Board:
    """Fake ESP32: raw uint32 counters plus telemetry JSON, as the bridge republishes it."""

    def __init__(self, capture, left=4_294_967_000, right=10):
        self.capture, self.counts, self.seq, self.t = capture, {"left": left, "right": right}, 0, 0.0
        self.boot, self.session, self.pwm, self.state = 1, 7, [0, 0], "DISARMED"

    def clock(self):
        return self.t

    def tick(self, dt=0.03):
        self.t += dt
        self.seq += 1
        self.capture.on_telemetry(json.dumps(dict(
            boot=self.boot, session=self.session, seq=self.seq, us=int(self.t * 1e6),
            left=self.counts["left"] & 0xFFFFFFFF, right=self.counts["right"] & 0xFFFFFFFF,
            state=self.state, pwm=self.pwm)))

    def turn(self, side, counts):
        self.counts[side] += counts
        self.tick()


def scripted(board, moves):
    """ask() replacement: each prompt performs the next hand movement (or nothing) then a sample."""
    queue = list(moves)

    def ask(_prompt):
        action = queue.pop(0)
        if action:
            action()
        board.tick()
        return ""
    return ask


class Summaries(unittest.TestCase):
    def test_cpr_mean_sign_and_change(self):
        runs = [dict(wheel="left", direction=1, revolutions=10, delta=-4690),
                dict(wheel="left", direction=-1, revolutions=10, delta=4688),
                dict(wheel="right", direction=1, revolutions=10, delta=4702),
                dict(wheel="right", direction=-1, revolutions=10, delta=-4699)]
        s = wc.summarize_cpr(runs, WHEELS)
        self.assertTrue(s["left"]["ok"] and s["right"]["ok"])
        self.assertEqual((s["left"]["sign"], s["right"]["sign"]), (-1, 1))
        self.assertAlmostEqual(s["left"]["counts_per_rev"], 468.9)
        self.assertAlmostEqual(s["right"]["change"], 470.05 / 494.8 - 1, places=4)

    def test_sign_mismatch_is_reported_not_proposed(self):
        runs = [dict(wheel="left", direction=1, revolutions=10, delta=4690)]
        s = wc.summarize_cpr(runs, WHEELS)
        self.assertFalse(s["left"]["ok"])
        self.assertIn("firmware", s["left"]["problems"][0])
        self.assertNotIn("left_counts", wc.proposal(WHEELS, cpr=s).get("wheels", {}))

    def test_inconsistent_repeats_and_dead_encoder_rejected(self):
        spread = [dict(wheel="right", direction=1, revolutions=10, delta=4700),
                  dict(wheel="right", direction=1, revolutions=10, delta=4900)]
        self.assertFalse(wc.summarize_cpr(spread, WHEELS)["right"]["ok"])
        dead = [dict(wheel="right", direction=1, revolutions=10, delta=3)]
        self.assertIn("không đếm", wc.summarize_cpr(dead, WHEELS)["right"]["problems"][0])

    def test_rollout_diameter(self):
        cpr = {"left": 470.0, "right": 470.0}
        delta = round(2.0 * 470.0 / (math.pi * 0.0652))
        runs = [dict(distance_m=2.0, direction=1, left=-delta, right=delta)] * 2
        s = wc.summarize_rollout(runs, cpr)
        self.assertAlmostEqual(s["left"]["diameter_m"], 0.0652, places=4)
        self.assertEqual(wc.proposal(WHEELS, rollout=s)["wheels"]["right_diameter"], s["right"]["diameter_m"])


class GuidedRuns(unittest.TestCase):
    def setUp(self):
        self.capture = wc.Capture()
        self.board = Board(self.capture)
        self.capture.clock = self.board.clock
        self.board.tick()

    def test_cpr_session_with_counter_rollover(self):
        b = self.board
        moves = []
        for side, raw in (("left", -469), ("right", 470)):
            for direction in (1, -1):
                for _ in range(2):
                    moves += [None, lambda s=side, n=raw * 10 * direction: b.turn(s, n)]
        runs = wc.run_cpr(self.capture, scripted(b, moves), 10, 2, say=lambda *_: None)
        s = wc.summarize_cpr(runs, WHEELS)
        self.assertEqual(len(runs), 8)
        self.assertEqual((s["left"]["counts_per_rev"], s["right"]["counts_per_rev"]), (469.0, 470.0))
        self.assertTrue(all(c == 0 for side in s.values() for c in side["crosstalk"]))

    def test_single_wheel_remeasure(self):
        b = self.board
        moves = []
        for direction in (1, -1):
            for _ in range(3):
                moves += [None, lambda n=4517 * direction: b.turn("right", n)]
        runs = wc.run_cpr(self.capture, scripted(b, moves), 10, 3, say=lambda *_: None, sides=("right",))
        s = wc.summarize_cpr(runs, WHEELS)
        self.assertEqual(list(s), ["right"])
        self.assertEqual((len(runs), s["right"]["counts_per_rev"], s["right"]["ok"]), (6, 451.7, True))

    def test_motor_command_aborts_run(self):
        b = self.board

        def powered():
            b.pwm = [40, 40]
            b.turn("right", 4700)
        with self.assertRaisesRegex(wc.CalibrationError, "động cơ có lệnh"):
            wc.run_cpr(self.capture, scripted(b, [None, powered]), 10, 1, say=lambda *_: None)

    def test_reboot_and_stale_telemetry_abort(self):
        b = self.board

        def reboot():
            b.boot += 1
        with self.assertRaisesRegex(wc.CalibrationError, "boot/session"):
            wc.run_cpr(self.capture, scripted(b, [None, reboot]), 10, 1, say=lambda *_: None)
        b.t += 5  # no samples for 5 s
        with self.assertRaisesRegex(wc.CalibrationError, "telemetry"):
            self.capture.mark()

    def test_rollout_session(self):
        b = self.board
        moves = []
        for direction in (1, -1):
            for _ in range(2):
                moves += [None, lambda d=direction: (b.turn("left", -9790 * d), b.turn("right", 9800 * d))]
        runs = wc.run_rollout(self.capture, scripted(b, moves), 2.0, 2, say=lambda *_: None)
        self.assertEqual([abs(r["right"]) for r in runs], [9800] * 4)


class ReadOnly(unittest.TestCase):
    def test_tool_never_publishes_or_writes_config(self):
        source = (ROOT / "tools/wheel_calibration.py").read_text()
        tree = ast.parse(source)
        calls = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        self.assertNotIn("create_publisher", calls)
        self.assertNotIn("publish", calls)
        self.assertNotIn("serial", source.lower().replace("serial_protocol", ""))
        writes = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                  and n.func.attr == "write_text"]
        for call in writes:  # every write goes under the per-run results directory
            self.assertIsInstance(call.func.value, ast.BinOp)
            self.assertEqual(call.func.value.left.id, "path")

    def test_cli_requires_power_off_flag(self):
        with self.assertRaises(SystemExit):
            wc.main(["cpr"])

    def test_config_untouched_by_tests(self):
        before = hashlib.sha256(wc.CONFIG.read_bytes()).hexdigest()
        wc.summarize_cpr([dict(wheel="right", direction=1, revolutions=10, delta=4700)], wc.load_wheels())
        self.assertEqual(before, hashlib.sha256(wc.CONFIG.read_bytes()).hexdigest())


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
