"""Stage 01 checks. Imports message types without starting ROS or opening serial."""
import ast
import json
import math
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import yaml
from builtin_interfaces.msg import Time
from geometry_msgs.msg import Twist, Vector3
from rclpy.time import Time as RosTime
from std_msgs.msg import Bool, String

ROOT = Path(__file__).resolve().parents[3]
PACKAGE = ROOT / "src/robot_bringup"
SCRIPTS = PACKAGE / "scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "gui")]

from drive_math import approach, caster_step, wheel_targets
from sample_clock import SampleClock
from trip_distance import TripDistance
from wheel_speed import WheelSpeed

Bridge = runpy.run_path(str(SCRIPTS / "usb_bridge"))["Bridge"]
CONFIG = yaml.safe_load((PACKAGE / "config/robot.yaml").read_text())


def samples(*ticks):
    return [{"us": tick} for tick in ticks]


def frame(**fields):
    data = {"us": 20_000, "left": -5, "right": 9, "imu": [0, 0, 1, 90, 0, 0]}
    data.update(fields)
    return json.dumps(data).encode()


def bridge_state():
    state = SimpleNamespace(
        port=Mock(name="mock_serial"), device="MOCK_ONLY", retry=0.0, opened_at=1.0,
        buffer=bytearray(), sample_clock=SampleClock(), previous=None,
        target=(0., 0.), velocity=(0., 0.), moving=False, full_forward=False,
        nav_motion=False, nav_until=0.0, manual_until=0.0, require_lease=True,
        last_command=1.0, last_sample=1.0, last_update=1.0,
        speed_mode=True, odom_calibrated=True, pose=[0., 0., 0.],
        wheel=CONFIG["wheels"].copy(), kp=CONFIG["speed_kp"], ki=CONFIG["speed_ki"],
        gyro_bias=(0., 0., 0.), gyro_variance=[.01] * 3,
        wheel_joints=["left_wheel_joint", "right_wheel_joint"], wheel_angles=[0., 0.],
        caster_geometry=None, caster_angles=(0., 0.),
        samples=Mock(), odom=Mock(), imu=Mock(), joints=Mock(),
        get_clock=Mock(), get_logger=Mock(),
    )
    state.get_clock.return_value.now.return_value = RosTime(nanoseconds=1_000_000_000)
    state.port.read.return_value = b""
    for name in ("write", "drop", "command", "publish_sample", "publish_wheel_joints", "wheel_sample",
                 "velocity_command", "send_velocity"):
        setattr(state, name, getattr(Bridge, name).__get__(state))
    state.parse_sample = Bridge.parse_sample
    return state


class StaticChecks(unittest.TestCase):
    def test_python_and_yaml_parse(self):
        files = [*SCRIPTS.iterdir(), *(PACKAGE / "launch").glob("*.py"),
                 *(ROOT / "gui").glob("*.py"), ROOT / "app.py",
                 ROOT / "diagnostics/lidar_diagnostic.py"]
        for path in files:
            if path.is_file():
                with self.subTest(path=path.relative_to(ROOT)):
                    ast.parse(path.read_text(), filename=str(path))
        for path in (PACKAGE / "config").glob("*.yaml"):
            with self.subTest(path=path.name):
                self.assertIsInstance(yaml.safe_load(path.read_text()), dict)


class ParserAndFraming(unittest.TestCase):
    def test_telemetry_parser(self):
        self.assertEqual(Bridge.parse_sample(frame(us=0xffffffff))["us"], 0xffffffff)
        self.assertIsNone(Bridge.parse_sample(frame(imu=None))["imu"])
        for bad in (b"{", b"OK", b"[]", frame(us=-1), frame(us=2**32), frame(left=True),
                    frame(imu=[1, 2]), frame(imu=[0, 0, 1, float("nan"), 0, 0])):
            with self.subTest(bad=bad):
                self.assertIsNone(Bridge.parse_sample(bad))

    def test_serial_split_lines_and_ignored_messages(self):
        state = bridge_state()
        telemetry = frame()
        state.port.read.side_effect = [b"DOAN_BENCH_1\n" + telemetry[:20], telemetry[20:] + b"\n"]
        with patch("time.monotonic", return_value=1.0):
            Bridge.poll(state)
            state.samples.publish.assert_not_called()
            Bridge.poll(state)
        state.samples.publish.assert_called_once()
        msg = state.imu.publish.call_args.args[0]
        self.assertEqual(msg.header.frame_id, "imu_link")
        self.assertEqual(msg.header.stamp, Time(sec=1))
        self.assertAlmostEqual(msg.linear_acceleration.z, 9.80665)
        self.assertAlmostEqual(msg.angular_velocity.x, math.pi / 2)
        self.assertEqual(msg.orientation_covariance[0], -1.0)

    def test_unterminated_buffer_limit(self):
        state = bridge_state()
        state.port.read.return_value = b"x" * 1025
        with patch("time.monotonic", return_value=1.0):
            Bridge.poll(state)
        self.assertFalse(state.buffer)
        state.samples.publish.assert_not_called()


class TimeAndKinematics(unittest.TestCase):
    def test_microsecond_wrap_and_duplicate(self):
        clock = SampleClock()
        rows = clock.stamp_batch(samples(0xffffc000, 0x1000, 0x1000), 1_000_000_000)
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0][2])
        self.assertEqual(rows[1][1] - rows[0][1], 20_480_000)
        self.assertEqual(clock.stamp_batch(samples(0x1000), 1_020_000_000), [])

    def test_device_reset_and_ros_clock_backwards(self):
        clock = SampleClock()
        clock.stamp_batch(samples(100_000), 1_000_000_000)
        self.assertTrue(clock.stamp_batch(samples(10), 1_020_000_000)[0][2])
        sample, stamp, reset = clock.stamp_batch(samples(20_010), 900_000_000)[0]
        self.assertTrue(reset)
        self.assertEqual((sample["us"], stamp), (20_010, 900_000_000))

    def test_forward_wall_jump_reanchors_ros_stamp(self):
        clock = SampleClock()
        first = clock.stamp_batch(samples(20_000), 10_000_000_000)[0]
        rows = clock.stamp_batch(samples(40_000, 60_000, 80_000), 12_760_000_000)
        self.assertTrue(rows[0][2])
        self.assertEqual(rows[-1][1] - first[1], 2_760_000_000)
        self.assertEqual(rows[1][1] - rows[0][1], 20_000_000)

    def test_targets_slew_and_caster(self):
        track = CONFIG["wheels"]["track"]
        self.assertEqual(wheel_targets(.2, 0., track, .25), (.2, .2))
        left, right = wheel_targets(0., 1., track, .25)
        self.assertLess(left, 0.)
        self.assertGreater(right, 0.)
        self.assertLessEqual(max(map(abs, wheel_targets(1., 2., track, .25))), .25)
        self.assertAlmostEqual(approach(0., .2, .007), .007)
        geometry = (.2, 0., -.0185, 0., .02)
        self.assertEqual(caster_step(.2, .4, 0., 0., geometry), (.2, .4))
        for distance in (.02, -.02):
            yaw, roll = caster_step(0., 0., distance, 0., geometry)
            self.assertAlmostEqual(yaw, 0.)
            self.assertAlmostEqual(roll, distance / .02)

    def test_odometry_and_joint_counter_wrap(self):
        state = bridge_state()
        previous = (2147483647, 2147483647, 0xffffc000)
        current = (-2147483648, -2147483648, 0x1000)
        Bridge.wheel_sample(state, previous, current, Time())
        Bridge.publish_wheel_joints(state, previous, current, Time())
        state.odom.publish.assert_called_once()
        self.assertGreater(state.pose[2], 0.)
        self.assertLess(state.wheel_angles[0], 0.)
        self.assertGreater(state.wheel_angles[1], 0.)
        Bridge.wheel_sample(state, (0, 0, 0), (1, 1, 4000), Time())
        Bridge.wheel_sample(state, (0, 0, 0), (9999, 1, 20000), Time())
        state.odom.publish.assert_called_once()

    def test_gui_encoder_estimates(self):
        trip, speed = TripDistance(), WheelSpeed()
        w = CONFIG["wheels"]
        counts = [w["left_counts"], w["right_counts"]]
        signs = [w["left_sign"], w["right_sign"]]
        dia = [w["left_diameter"], w["right_diameter"]]
        for i in range(11):
            rpm = speed.update(i * 20_000, -9 * i, 10 * i, counts, signs)
            trip.update(dict(us=i * 20_000, left=-9 * i, right=10 * i,
                             wheel_counts=counts, wheel_signs=signs, wheel_diameters=dia))
        self.assertAlmostEqual(rpm[0], 60 * 90 / (counts[0] * .2))
        self.assertAlmostEqual(trip.total[1], math.pi * dia[0] * 90 / counts[0])
        trip.interrupt()
        self.assertTrue(trip.interrupted)


class MockSafety(unittest.TestCase):
    def test_timeout_and_lease_stop(self):
        for updates in (
            dict(last_command=.79),
            dict(last_sample=.69),
            dict(nav_motion=True, nav_until=.99),
        ):
            with self.subTest(updates=updates), patch("time.monotonic", return_value=1.):
                state = bridge_state()
                state.moving = True
                vars(state).update(updates)
                Bridge.poll(state)
                state.port.write.assert_called_once_with(b"s")
                self.assertFalse(state.moving)

    def test_reconnect_clears_motion_and_first_write_is_stop(self):
        state = bridge_state()
        state.moving = state.full_forward = True
        state.target = (.2, 0.)
        state.previous = (1, 1, 1)
        first_port = state.port
        new_port = Mock()
        with patch("time.monotonic", return_value=1.), patch("serial.Serial", return_value=new_port) as opener:
            Bridge.drop(state)
            Bridge.poll(state)
            opener.assert_not_called()
        with patch("time.monotonic", return_value=2.), patch("serial.Serial", return_value=new_port):
            Bridge.poll(state)
        first_port.close.assert_called_once()
        new_port.write.assert_called_once_with(b"s")
        self.assertFalse(state.moving or state.full_forward)
        self.assertEqual(state.target, (0., 0.))
        self.assertIsNone(state.previous)

    def test_twist_limits_invalid_and_revoked_lease(self):
        state = bridge_state()
        with patch("time.monotonic", return_value=1.):
            command = Twist(linear=Vector3(x=2.), angular=Vector3(z=2.))
            Bridge.velocity_command(state, command)
            self.assertFalse(state.moving)
            Bridge.navigation_lease(state, Bool(data=True))
            Bridge.velocity_command(state, command)
            self.assertEqual(state.target, (.2, .7))
            Bridge.navigation_lease(state, Bool(data=False))
            state.port.write.assert_called_once_with(b"s")
            Bridge.navigation_lease(state, Bool(data=True))
            Bridge.velocity_command(state, Twist(linear=Vector3(x=float("nan"))))
            self.assertEqual(state.port.write.call_args.args, (b"s",))


class KnownDefects(unittest.TestCase):
    @unittest.expectedFailure
    def test_parser_rejects_counter_outside_int32(self):
        self.assertIsNone(Bridge.parse_sample(frame(left=-2147483649)))

    @unittest.expectedFailure
    def test_parser_rejects_boolean_imu_axis(self):
        self.assertIsNone(Bridge.parse_sample(frame(imu=[True, 0, 1, 0, 0, 0])))

    @unittest.expectedFailure
    def test_reconnect_revokes_previous_lease(self):
        state = bridge_state()
        with patch("time.monotonic", return_value=1.):
            Bridge.navigation_lease(state, Bool(data=True))
            Bridge.drop(state)
        self.assertEqual(state.nav_until, 0.0)

    @unittest.expectedFailure
    def test_stale_batch_does_not_refresh_motor_eligibility(self):
        state = bridge_state()
        state.get_clock.return_value.now.return_value = RosTime(nanoseconds=4_000_000_000)
        state.sample_clock.stamp_batch(samples(20_000), 1_000_000_000)
        state.last_sample = 1.0
        state.port.read.return_value = frame(us=40_000) + b"\n"
        with patch("time.monotonic", return_value=4.):
            Bridge.poll(state)
        self.assertEqual(state.last_sample, 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
