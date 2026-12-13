#!/usr/bin/env python3
"""Offline tests for tools/bench_motor_test.py against a simulated ESP32 that follows the
2.0.8 safety state machine (HELLO/SYNC, A, V, C, '^' '~' '!', 200 ms watchdog, fences).
Tests the TOOL only: no serial port, no motor power. PASS here is not hardware evidence."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src/robot_bringup/scripts"))
import bench_motor_test as bench  # noqa: E402
import serial_protocol  # noqa: E402

MASK = 0xffffffff


class FakeEsp:
    """Serial port + firmware model. Wheel speed follows the command; after RUNNING ends the
    wheel keeps turning for `coast_s` (driver pulse expiry + inertia)."""

    def __init__(self, fw=bench.BENCH_FIRMWARE, watchdog_s=0.2, coast_s=0.06, reverse_left=False,
                 estop_lock=True, period_s=0.03):
        self.fw, self.watchdog_s, self.coast_s = fw, watchdog_s, coast_s
        self.reverse_left, self.estop_lock, self.period = reverse_left, estop_lock, period_s
        self.t, self.next_sample, self.out, self.line = 100.0, 100.0, bytearray(), bytearray()
        self.state, self.reason, self.session, self.boot = "DISARMED", "BOOT", 0, 77
        self.seq = self.cmd_seq = 0
        self.fence = self.last_ref = 0
        self.speed, self.counts, self.stop_at, self.pwm = [0.0, 0.0], [0.0, 0.0], None, 0
        self.silent, self.silent_at, self.writes, self.ct = False, None, [], 0
        # One pending line, handled ~4 ms after it completes; a second line completing in
        # that window is dropped (robot_drive.ino readCommands/pendingCommand).
        self.pending_until, self.dropped = float("-inf"), []

    def us(self, t=None):
        return int((self.t if t is None else t) * 1e6) & MASK

    def transition(self, state, reason):
        if self.state == "RUNNING" and state != "RUNNING":
            self.stop_at = self.t
        self.state, self.reason = state, reason
        if state != "RUNNING":
            self.fence = self.us()

    def advance(self, t):
        while self.t < t:
            dt = min(0.002, t - self.t)
            self.t += dt
            if self.state == "RUNNING" and (self.us() - self.last_ref) & MASK > self.watchdog_s * 1e6:
                self.transition("DISARMED", "WATCHDOG")
            moving = self.state == "RUNNING" or (self.stop_at is not None and self.t - self.stop_at < self.coast_s)
            for w in (0, 1):
                v = self.speed[w] if moving else 0.0
                self.counts[w] += v * dt * (-1 if (w == 0 and self.reverse_left) else 1)
            self.pwm = 30 if self.state == "RUNNING" else 0
            if self.silent_at is not None and self.t >= self.silent_at:
                self.silent = True
            if self.t >= self.next_sample and not self.silent:
                self.next_sample += self.period
                self.emit()

    def emit(self):
        self.seq += 1
        actual = [(self.speed[w] if self.state == "RUNNING" else 0.0) * (-1 if w == 0 and self.reverse_left else 1)
                  for w in (0, 1)]
        self.send(dict(type="sample", v=2, boot=self.boot, session=self.session or 1, seq=self.seq, us=self.us(),
                       left=-int(self.counts[0]), right=int(self.counts[1]), imu=[0, 0, 1, 0, 0, 0],
                       state=self.state, reason=self.reason, arm_seq=0, target=[0.0, 0.0],
                       actual=actual, pwm=[self.pwm, self.pwm], integral=[0.0, 0.0],
                       motor_ack_pwm=[self.pwm, -self.pwm], motor_i2c=[0, 0],
                       ct=self.ct, i2c_max_us=700, imu_max_us=1800, drop=len(self.dropped), bus=0))

    def send(self, data):
        if self.session or data["type"] != "sample":
            self.out += json.dumps(data).encode() + b"\n"

    def read(self, _n):
        data, self.out = bytes(self.out), bytearray()
        return data

    def write(self, data):
        self.writes.append(bytes(data))
        for byte in data:
            c = chr(byte)
            if c in "!~^":
                self.line.clear()
                if c == "!":
                    self.transition("ESTOP", "ESTOP")
                elif c == "~" and self.state not in ("ESTOP", "FAULT"):
                    self.transition("DISARMED", "MANUAL")
                elif c == "^" and self.state in ("RUNNING", "ARMED"):
                    self.transition("ARMED", "MANUAL")
            elif c == "\n":
                text = self.line.decode()
                self.line.clear()
                if self.t < self.pending_until:
                    self.dropped.append(text)
                    continue
                self.pending_until = self.t + 0.004
                self.handle(text.split(","))
            else:
                self.line.append(byte)
        return len(data)

    def accept(self, f):
        sid, seq, tick = int(f[1]), int(f[2]), int(f[3])
        ok = (sid == self.session and seq > self.cmd_seq and (self.us() - tick) & MASK <= 150000
              and 0 < (tick - self.fence) & MASK < 1 << 31)
        if ok:
            self.cmd_seq = seq
        return ok, tick

    def handle(self, f):
        op = f[0]
        if op == "H":
            self.session += 1
            if self.state not in ("ESTOP", "FAULT"):
                self.transition("DISARMED", "SESSION")
            self.send(dict(type="hello", v=2, fw=self.fw, boot=self.boot, session=self.session,
                           challenge=int(f[2]), us=self.us()))
        elif op == "P":
            self.send(dict(type="sync", v=2, fw=self.fw, boot=self.boot, session=self.session,
                           challenge=int(f[2]), us=self.us()))
        else:
            ok, tick = self.accept(f)
            if not ok:
                return
            if op == "A" and self.state == "DISARMED":
                self.transition("ARMED", "NONE")
            elif op == "C" and self.state in ("ESTOP", "FAULT"):
                self.transition("DISARMED", "CLEARED")
            elif op == "V" and (self.state in ("ARMED", "RUNNING") or (self.state == "ESTOP" and not self.estop_lock)):
                l, r = float(f[4]), float(f[5])
                if self.state != "RUNNING":
                    self.state, self.reason = "RUNNING", "NONE"
                self.speed, self.last_ref = [l, r], tick


def make(esp, answer="c", think_s=0.0):
    link = bench.Link(esp, clock=lambda: esp.t, sleep=lambda dt: esp.advance(esp.t + dt))
    link.connect()

    def ask(_q):  # a real user blocks the tool while telemetry keeps arriving
        esp.advance(esp.t + think_s)
        return answer
    return bench.Bench(link, ask=ask, say=lambda *_: None)


class Sequence(unittest.TestCase):
    def test_healthy_board_passes_and_separates_four_stop_times(self):
        b = make(FakeEsp())
        result = b.sequence(repeats=2)
        self.assertTrue(result["ok"], result["problems"])
        kinds = [e["kind"] for e in result["events"]]
        self.assertEqual(kinds, ["direction", "watchdog", "watchdog", "stop", "stop", "disarm", "disarm",
                                 "estop", "estop_lock", "estop"])
        for e in result["events"]:
            if e["kind"] == "watchdog":
                self.assertLessEqual(e["state_ms"], bench.WATCHDOG_STATE_MS)
                self.assertGreater(e["state_ms"], 150)  # really waited for the watchdog
            if "still_ms" in e:
                self.assertIsNotNone(e["ack0_ms"])
                self.assertGreaterEqual(e["still_ms"], e["state_ms"])
        self.assertEqual(b.link.last["state"], "DISARMED")

    def test_reversed_wheel_stops_after_direction_check(self):
        b = make(FakeEsp(reverse_left=True))
        with self.assertRaisesRegex(bench.BenchError, "chiều quay"):
            b.sequence()
        self.assertFalse(b.events[0]["encoder_forward"])

    def test_user_sees_wrong_direction(self):
        with self.assertRaisesRegex(bench.BenchError, "chiều quay"):
            make(FakeEsp(), answer="k").sequence()

    def test_late_watchdog_fails(self):
        result = make(FakeEsp(watchdog_s=0.35)).sequence(repeats=1)
        self.assertFalse(result["ok"])
        self.assertTrue(any(p.startswith("watchdog") for p in result["problems"]))

    def test_slow_wheel_stop_fails(self):
        result = make(FakeEsp(coast_s=0.6)).sequence(repeats=1)
        self.assertFalse(result["ok"])
        self.assertTrue(any("still_ms" in p for p in result["problems"]))

    def test_estop_that_does_not_lock_is_caught(self):
        b = make(FakeEsp(estop_lock=False))
        try:
            result = b.sequence(repeats=1)
        except bench.BenchError:
            result = b.verdict()
        self.assertFalse(result["ok"])
        self.assertTrue(any(p.startswith("estop_lock") for p in result["problems"]), result["problems"])

    def test_wrong_firmware_refused(self):
        esp = FakeEsp(fw="doan-drive-2.0.7")  # drops a 2nd pending command line: refused
        link = bench.Link(esp, clock=lambda: esp.t, sleep=lambda dt: esp.advance(esp.t + dt))
        with self.assertRaisesRegex(bench.BenchError, "2.0.8"):
            link.connect()
        self.assertFalse(any(w[:1] in (b"A", b"V") for w in esp.writes))

    def test_lost_telemetry_aborts_motion(self):
        esp = FakeEsp()
        b = make(esp)
        esp.silent_at = esp.t + 0.4  # USB/telemetry dies while the wheels turn
        with self.assertRaisesRegex(bench.BenchError, "telemetry"):
            b.drive(1.0)
        self.assertTrue(b.active)  # main() then sends ESTOP

    def test_abort_leaves_board_estopped_then_disarmed_and_still(self):
        esp = FakeEsp()
        b = make(esp)
        b.drive(0.5)
        bench.finish(b.link, aborted=True)
        self.assertIn(b"!!!", esp.writes)
        self.assertEqual((esp.state, esp.reason), ("DISARMED", "CLEARED"))
        before = list(esp.counts)
        esp.advance(esp.t + 0.5)
        self.assertEqual(esp.counts, before)


class SlowUser(unittest.TestCase):
    """2026-12-06 14:40 hardware run aborted: the 'BAT DAU' prompt blocked reading for ~90 s."""

    def test_long_prompts_do_not_abort(self):
        esp = FakeEsp()
        b = make(esp, think_s=8.0)
        esp.advance(esp.t + 90.0)  # waiting at BAT DAU
        b.link.resume()
        result = b.sequence(repeats=1)
        self.assertTrue(result["ok"], result["problems"])

    def test_estop_left_by_aborted_run_is_cleared_with_power_off(self):
        esp = FakeEsp()
        esp.state, esp.reason = "ESTOP", "ESTOP"
        b = make(esp)
        b.link.clear_latched()
        self.assertEqual(b.link.last["state"], "DISARMED")
        self.assertTrue(b.sequence(repeats=1)["ok"])

    def test_abort_after_stale_wait_still_clears(self):
        esp = FakeEsp()
        b = make(esp)
        b.drive(0.4)
        esp.advance(esp.t + 5.0)  # tool blocked; firmware watchdog already stopped the wheels
        bench.finish(b.link, aborted=True)
        self.assertEqual((esp.state, esp.reason), ("DISARMED", "CLEARED"))


class LineSpacing(unittest.TestCase):
    """15:18 hardware run: the firmware disarmed (WATCHDOG) while V was still being sent."""

    def test_no_command_line_is_dropped_and_no_sync_during_motion(self):
        esp = FakeEsp()
        b = make(esp, think_s=6.5)  # long prompts force SYNCs between runs
        result = b.sequence(repeats=2)
        self.assertTrue(result["ok"], result["problems"])
        self.assertEqual(esp.dropped, [])
        lines = [e for e in b.link.log if "tx" in e and e["tx"].endswith("\n")]
        gaps = [b2["host"] - a["host"] for a, b2 in zip(lines, lines[1:])]
        self.assertGreaterEqual(min(gaps), bench.MIN_LINE_GAP_S - 1e-9)
        # No SYNC between two V lines of the same run (V lines < 100 ms apart).
        v_times = [e["host"] for e in lines if e["tx"][0] == "V"]
        p_times = [e["host"] for e in lines if e["tx"][0] == "P"]
        self.assertTrue(p_times)
        for t1, t2 in zip(v_times, v_times[1:]):
            if t2 - t1 < 0.1:
                self.assertFalse([t for t in p_times if t1 < t < t2], (t1, t2))

    def test_firmware_stopping_while_commanded_is_a_failure(self):
        esp = FakeEsp(watchdog_s=0.03)  # shorter than the 50 ms V period
        b = make(esp)
        with self.assertRaisesRegex(bench.BenchError, "tự dừng"):
            b.drive(1.0)

    def test_early_watchdog_flagged(self):
        metrics = dict(state_ms=40.1, pwm0_ms=40.1, ack0_ms=40.1, still_ms=40.1,
                       last_state="DISARMED", last_reason="WATCHDOG")
        self.assertEqual(bench.judge("watchdog", metrics, ("DISARMED", "WATCHDOG")), [])
        b = make(FakeEsp())
        with patch.object(bench, "stop_metrics", return_value=metrics):
            event = b.watchdog()
        self.assertTrue(any("sớm" in p for p in event["problems"]))


class Diagnostics(unittest.TestCase):
    def test_control_timing_cause_is_named(self):
        esp = FakeEsp()
        b = make(esp)
        b.link.command("A")
        b.link.until(lambda s: s["state"] == "ARMED", 0.6, "arm")
        esp.ct = 1
        esp.transition("FAULT", "CONTROL_TIMING")
        with self.assertRaisesRegex(bench.BenchError, "ghi I2C động cơ"):
            b.drive(0.5)

    def test_parser_accepts_2_0_6_fields_and_rejects_bad_ones(self):
        esp = FakeEsp()
        make(esp)
        esp.advance(esp.t + 0.05)
        line = bytes(esp.out).split(b"\n")[0]
        good = json.loads(line)
        self.assertIsNotNone(serial_protocol.parse(line))
        for key, value in (("ct", 9), ("ct", "1"), ("i2c_max_us", -1)):
            bad = dict(good, **{key: value})
            self.assertIsNone(serial_protocol.parse(json.dumps(bad).encode()), key)
        for key, value in (("drop", -1), ("drop", 1.5), ("bus", 10), ("bus", -2), ("bus", "0")):
            bad = dict(good, **{key: value})
            self.assertIsNone(serial_protocol.parse(json.dumps(bad).encode()), key)
        self.assertIsNotNone(serial_protocol.parse(json.dumps(dict(good, bus=-1, drop=3)).encode()))
        legacy = {k: v for k, v in good.items() if k not in ("ct", "i2c_max_us", "imu_max_us", "drop", "bus")}
        self.assertIsNotNone(serial_protocol.parse(json.dumps(legacy).encode()))  # 2.0.5 frames still parse


class DroppedLines(unittest.TestCase):
    def test_firmware_drop_counter_increase_fails_the_run(self):
        esp = FakeEsp()
        b = make(esp)
        b.link.samples = [dict(s, drop=0) for s in [esp_sample(0)]] + [dict(esp_sample(1), drop=2)]
        result = b.verdict()
        self.assertFalse(result["ok"])
        self.assertEqual(result["dropped_lines"], 2)


def esp_sample(seq):
    return dict(seq=seq, state="DISARMED", reason="SESSION", pwm=[0, 0], motor_i2c=[0, 0],
                left=0, right=0, bus=0)


class Guards(unittest.TestCase):
    def test_bridge_still_refuses_motion_for_2_0_5(self):
        self.assertEqual(serial_protocol.MOTION_APPROVED_FIRMWARE, ())
        session = serial_protocol.Session()
        session.firmware = bench.BENCH_FIRMWARE
        self.assertFalse(session.motion_supported)

    def test_speed_is_small_and_within_firmware_limit(self):
        left, right = bench.wheel_speed(bench.MAX_SPEED_MPS)
        firmware_max = 0.25 * 451.75 / bench.CIRCUMFERENCE
        self.assertLess(left, 0.5 * firmware_max)
        self.assertAlmostEqual(bench.wheel_speed(0.08)[0], 177.0, delta=0.5)

    def test_cli_requires_bench_confirmations(self):
        for argv in ([], ["--wheels-lifted"], ["--plug-cutoff"],
                     ["--wheels-lifted", "--plug-cutoff", "--speed", "0.3"],
                     ["--wheels-lifted", "--plug-cutoff", "--repeats", "9"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit), \
                    patch("sys.stderr"), patch("builtins.input", side_effect=AssertionError("no prompt")):
                bench.main(argv)

    def test_cli_cancels_without_typed_power_off(self):
        with patch.object(bench.Path, "is_char_device", return_value=True), \
                patch("builtins.input", return_value="ok"), patch.dict(sys.modules, {"serial": None}):
            self.assertEqual(bench.main(["--wheels-lifted", "--plug-cutoff"]), 2)

    def test_stop_metrics(self):
        t0 = 1_000_000
        rows = [dict(us=t0 + 30000 * i, state="RUNNING" if i < 3 else "ARMED", reason="MANUAL",
                     pwm=[20, 20] if i < 3 else [0, 0], motor_ack_pwm=[20, -20] if i < 4 else [0, 0],
                     left=min(i, 5) * 10, right=min(i, 5) * 10) for i in range(12)]
        m = bench.stop_metrics(rows, t0)
        self.assertEqual((m["state_ms"], m["pwm0_ms"], m["ack0_ms"], m["still_ms"]), (90.0, 90.0, 120.0, 150.0))
        self.assertEqual(bench.judge("byte", m, ("ARMED", "MANUAL")), ["state_ms=90.0 > 80 ms", "pwm0_ms=90.0 > 80 ms",
                                                                      "ack0_ms=120.0 > 80 ms"])


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
