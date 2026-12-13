"""Stage 02 regression suite. Never initializes DDS or opens a hardware port."""
import asyncio
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

from builtin_interfaces.msg import Time
from rclpy.time import Time as RosTime
from std_msgs.msg import Bool, String
from geometry_msgs.msg import Twist, Vector3

baseline = runpy.run_path(str(Path(__file__).resolve().parents[1] / "stage_01/test_offline.py"))
StaticChecks = baseline["StaticChecks"]
Bridge = baseline["Bridge"]
CONFIG = baseline["CONFIG"]

from calibration_capture import FIELDS, capture_row
from serial_protocol import FIRMWARE, LineReader, Session, delta32, parse


def frame(**overrides):
    data = dict(type="sample", v=2, boot=11, session=22, us=20_000, seq=1, arm_seq=0,
                left=-5, right=9, imu=[0, 0, 1, 90, 0, 0], state="DISARMED", reason="BOOT",
                target=[0., 0.], actual=[0., 0.], pwm=[0, 0], integral=[0., 0.])
    data.update(overrides)
    return json.dumps(data).encode()


def reply(link, kind="hello", **overrides):
    data = dict(type=kind, boot=11, session=22, fw=FIRMWARE, v=2,
                challenge=link.pending[1], us=0)
    data.update(overrides)
    return data


def connect(link, now=1.):
    assert link.query(now)
    assert link.reply(reply(link), now + .01)


def make_bridge():
    state = object.__new__(Bridge)
    state.port = Mock(name="No hardware")
    state.port.write.side_effect = len
    state.port.read.return_value = b""
    state.status = Mock()
    state.samples = Mock()
    state.imu = Mock()
    state.get_clock = Mock()
    state.get_clock.return_value.now.return_value = RosTime(nanoseconds=10_000_000_000)
    state.odom_calibrated = False
    state.joints = None
    state.wheel = CONFIG["wheels"].copy()
    state.speed_mode = True
    state.main_imu_verified = False
    state.gyro_bias = (0., 0., 0.)
    state.gyro_variance = [.01] * 3
    state.device = "MOCK"
    state.retry = 0.
    state.estop_requested = False
    with patch("time.monotonic", return_value=1.):
        state.reset_session()
    return state


def receive(bridge, now, **data):
    bridge.get_clock.return_value.now.return_value = RosTime(nanoseconds=10_000_000_000 + round((now - 1.03) * 1e9))
    with patch("time.monotonic", return_value=now):
        bridge.handle_serial(frame(**data) + b"\n", now)


class TimeAndKinematics(baseline["TimeAndKinematics"]):
    def test_odometry_and_joint_counter_wrap(self):
        state = make_bridge()
        state.wheel_angles = [0., 0.]
        state.wheel_joints = ["left_wheel_joint", "right_wheel_joint"]
        state.caster_geometry = None
        state.odom = Mock()
        state.joints = Mock()
        previous = (2147483647, 2147483647, 0xffffc000)
        current = (-2147483648, -2147483648, 0x1000)
        state.pose = [0., 0., 0.]
        state.wheel_sample(previous, current, Time())
        state.publish_wheel_joints(previous, current, Time())
        state.odom.publish.assert_called_once()
        self.assertGreater(state.pose[2], 0.)
        self.assertLess(state.wheel_angles[0], 0.)
        self.assertGreater(state.wheel_angles[1], 0.)
        state.wheel_sample((0, 0, 0), (1, 1, 4000), Time())
        state.wheel_sample((0, 0, 0), (9999, 1, 20000), Time())
        state.odom.publish.assert_called_once()


class ParserAndFraming(unittest.TestCase):
    def test_telemetry_parser(self):
        self.assertEqual(parse(frame(us=0xffffffff))["us"], 0xffffffff)
        self.assertIsNone(parse(frame(imu=None))["imu"])
        for bad in (b"{", b"OK", b"[]", frame(us=-1), frame(us=2**32), frame(left=True),
                    frame(imu=[1, 2]), frame(imu=[0, 0, 1, float("nan"), 0, 0]),
                    frame(imu=[float("inf"), 0, 0, 0, 0, 0]), frame(pwm=[101, 0]),
                    frame(state=[]), frame(reason={}), b'{"us":1,"us":2}', frame(v=True),
                    b"[" * 1500):
            with self.subTest(bad=bad):
                self.assertIsNone(parse(bad))

    def test_serial_split_lines_and_ignored_messages(self):
        state = make_bridge()
        connect(state.link)
        data = frame()
        with patch("time.monotonic", return_value=1.03):
            state.handle_serial(b"DOAN_BENCH_1\n" + data[:20], 1.03)
            state.samples.publish.assert_not_called()
            state.handle_serial(data[20:] + b"\n", 1.03)
        state.samples.publish.assert_called_once()
        msg = state.imu.publish.call_args.args[0]
        self.assertEqual(msg.header.frame_id, "imu_link")
        self.assertEqual(msg.header.stamp.sec, 10)
        self.assertAlmostEqual(msg.linear_acceleration.z, 9.80665)
        self.assertAlmostEqual(msg.angular_velocity.x, 1.5707963267948966)
        self.assertEqual(msg.orientation_covariance[0], -1.)

    def test_unterminated_buffer_limit(self):
        reader = LineReader()
        self.assertEqual(list(reader.feed(b"x" * 1025)), [])
        self.assertFalse(reader.buffer)
        valid = frame()
        self.assertEqual(list(reader.feed(valid + b"\n" + valid + b"\n")), [valid])


class DefectRegression(unittest.TestCase):
    def test_parser_rejects_counter_outside_int32(self):
        self.assertIsNone(parse(frame(left=-2147483649)))
        self.assertIsNone(parse(frame(right=2147483648)))

    def test_parser_rejects_boolean_imu_axis(self):
        self.assertIsNone(parse(frame(imu=[True, 0, 1, 0, 0, 0])))

    def test_reconnect_revokes_previous_lease(self):
        state = make_bridge()
        state.nav_until = 2.
        state.drop()
        self.assertEqual(state.nav_until, 0.)

    def test_stale_batch_does_not_refresh_motor_eligibility(self):
        state = make_bridge()
        connect(state.link)
        receive(state, 1.03)
        self.assertEqual(state.last_sample, 1.03)
        receive(state, 4., us=40_000, seq=2)
        self.assertEqual(state.last_sample, 1.03)
        state.samples.publish.assert_called_once()
        self.assertEqual(state.link.sequence, 1)


class ControlAndSession(unittest.TestCase):
    def test_timeout_and_lease_stop(self):
        for updates in (dict(last_command=.79), dict(last_sample=.69), dict(mode="ros", nav_until=.99)):
            with self.subTest(updates=updates), patch("time.monotonic", return_value=1.08):
                state = make_bridge()
                connect(state.link)
                receive(state, 1.03)
                state.mode = "manual"
                state.last_command = 1.03
                state.moving = True
                vars(state).update(updates)
                state.poll()
                writes = [call.args[0] for call in state.port.write.call_args_list]
                self.assertEqual(writes[0], b"~")
                self.assertEqual(writes.count(b"~"), 1)
                self.assertTrue(all(wire.startswith(b"H,") for wire in writes[1:]))
                self.assertFalse(state.moving)

    def test_reconnect_clears_motion_and_first_write_is_stop(self):
        state = make_bridge()
        state.mode = "manual"
        state.target = (.2, 0.)
        state.moving = True
        state.previous = (1, 1, 1)
        first, new = state.port, Mock()
        new.write.side_effect = len
        with patch("time.monotonic", return_value=1.), patch("serial.Serial", return_value=new) as opener:
            state.drop()
            state.poll()
            opener.assert_not_called()
        with patch("time.monotonic", return_value=2.), patch("serial.Serial", return_value=new):
            state.poll()
        first.close.assert_called_once()
        new.write.assert_called_once_with(b"~")
        self.assertIsNone(state.mode)
        self.assertEqual(state.target, (0., 0.))
        self.assertIsNone(state.previous)
        self.assertFalse(state.active_link(2.))

    def test_twist_limits_invalid_and_revoked_lease(self):
        state = make_bridge()
        connect(state.link)
        receive(state, 1.03, state="ARMED")
        state.mode = "ros"
        state.nav_until = 2.
        with patch("time.monotonic", return_value=1.04):
            state.velocity_command(.75, 8., 1.04)
            self.assertEqual(state.target, (.5, 3.))  # bridge caps for firmware 2.0.9
            state.navigation_lease(Bool(data=False), {})
            state.port.write.assert_called_once_with(b"~")
            state.driver_state = "ARMED"
            state.velocity_command(float("nan"), 0., 1.04)
            self.assertEqual(state.port.write.call_args.args, (b"^",))

    def test_hello_requires_challenge_version_and_bounded_rtt(self):
        link = Session()
        link.query(1.)
        self.assertFalse(link.reply(reply(link, challenge=0), 1.01))
        self.assertFalse(link.reply(reply(link), 1.09))
        self.assertFalse(link.reply(reply(link, v=1), 1.01))
        self.assertTrue(link.incompatible)
        self.assertIsNone(link.id)
        self.assertIsNone(link.query(2.))

    def test_duplicate_out_of_order_and_previous_session(self):
        state = make_bridge()
        connect(state.link)
        receive(state, 1.04, us=30_000, seq=3)
        receive(state, 1.05, us=40_000, seq=3)
        receive(state, 1.06, us=50_000, seq=2)
        receive(state, 1.06, us=50_000, seq=4, session=999)
        receive(state, 1.07, us=29_000, seq=4)
        self.assertEqual(state.link.sequence, 3)
        state.samples.publish.assert_called_once()

    def test_reset_discards_authority_and_requires_fresh_handshake(self):
        state = make_bridge()
        connect(state.link)
        receive(state, 1.03)
        state.mode = "ros"
        state.nav_until = 2.
        state.previous = (1, 2, 3)
        receive(state, 1.04, boot=12)
        self.assertIsNone(state.link.id)
        self.assertIsNone(state.previous)
        self.assertEqual(state.nav_until, 0.)
        self.assertIsNone(state.mode)
        state.port.write.assert_called_once_with(b"~")

    def test_manual_arm_ack_governs_motion_and_stale_commands_rejected(self):
        state = make_bridge()
        connect(state.link)
        receive(state, 1.03)
        with patch("time.monotonic", return_value=1.04):
            state.command(String(data="arm_manual:22:1040000000"))
        state.port.write.assert_called_once()
        self.assertTrue(state.port.write.call_args.args[0].startswith(b"A,22,"))
        receive(state, 1.06, us=40_000, seq=2, state="ARMED", arm_seq=123)
        self.assertIsNone(state.mode)
        receive(state, 1.07, us=50_000, seq=3, state="ARMED", arm_seq=1)
        self.assertEqual(state.mode, "manual")
        self.assertFalse(state.moving)
        with patch("time.monotonic", return_value=1.08):
            state.command(String(data="f"))
            state.command(String(data="f:22:1030000000"))
            state.command(String(data="f:99:1080000000"))
            self.assertFalse(state.moving)
            state.command(String(data="f:22:1080000000"))
            self.assertTrue(state.moving)
        self.assertEqual(state.port.write.call_count, 1)
        state.send_velocity(1.10)
        self.assertTrue(state.port.write.call_args.args[0].startswith(b"V,"))
        self.assertLess(state.velocity[0], .12)

    def test_no_motion_without_firmware_ack_and_estop_clears_authority(self):
        state = make_bridge()
        connect(state.link)
        receive(state, 1.03)
        state.mode = "manual"
        with patch("time.monotonic", return_value=1.04):
            state.emergency_stop(Bool(data=True))
        self.assertIsNone(state.mode)
        state.port.write.assert_called_once_with(b"!")
        receive(state, 1.05, us=40_000, seq=2, state="ESTOP", reason="ESTOP")
        with patch("time.monotonic", return_value=1.06):
            state.command(String(data="arm_manual:22:1060000000"))
        state.port.write.assert_called_once()

    def test_emergency_intent_survives_reconnect(self):
        state = make_bridge()
        new = Mock()
        new.write.side_effect = len
        with patch("time.monotonic", return_value=1.):
            state.emergency_stop(Bool(data=True))
            state.drop()
        with patch("time.monotonic", return_value=2.), patch("serial.Serial", return_value=new):
            state.poll()
        new.write.assert_called_once_with(b"!")
        self.assertTrue(state.estop_requested)

    def test_ros_forward_and_backward_2_7_seconds(self):
        from sample_clock import SampleClock
        clock = SampleClock()
        clock.stamp_batch([{"us": 20_000}], 10_000_000_000)
        forward = clock.stamp_batch([{"us": 40_000}], 12_700_000_000)
        backward = clock.stamp_batch([{"us": 60_000}], 10_000_000_000)
        self.assertEqual(forward[0][1:], (12_700_000_000, True))
        self.assertEqual(backward[0][1:], (10_000_000_000, True))

    def test_humble_executor_preserves_command_metadata(self):
        executor_type = Bridge.ros_velocity.__globals__["BridgeExecutor"]
        executor = SimpleNamespace(_timed_topics=executor_type._timed_topics)
        handle = MagicMock()
        callback = Mock()
        msg = Twist()
        info = {"source_timestamp": 1_000_000_000}
        handle.take_message.return_value = (msg, info)
        sub = SimpleNamespace(topic_name="/cmd_vel", handle=handle, msg_type=Twist,
                              raw=False, callback=callback)
        event = executor_type._take_subscription(executor, sub)
        asyncio.run(executor_type._execute_subscription(executor, sub, event))
        callback.assert_called_once_with(msg, info)

    def test_ros_owner_and_delayed_twist(self):
        state = make_bridge()
        connect(state.link)
        receive(state, 1.03, state="ARMED")
        state.mode = "ros"
        state.arm_wall_ns = 990_000_000
        state.motion_wall_ns = 990_000_000
        state.nav_until = 2.
        state.get_publishers_info_by_topic = Mock(return_value=[SimpleNamespace(endpoint_gid=[1])])
        twist = Twist(linear=Vector3(x=.12))
        with patch("time.monotonic", return_value=1.05), patch("time.time_ns", return_value=1_010_000_000):
            state.ros_velocity(twist, {"source_timestamp": 900_000_000})
            self.assertFalse(state.moving)
            state.ros_velocity(twist, {"source_timestamp": 1_000_000_000})
            self.assertTrue(state.moving)
            # The reference is the clock-anchored bound at the issue time (1.04 s), never
            # older than the newest sample tick minus the 10 ms source age.
            self.assertEqual(state.command_reference, state.link.reference_at(1.04))
            self.assertGreaterEqual(delta32(state.command_reference, state.link.tick - 10_000), 0)
            state.get_publishers_info_by_topic.return_value.append(SimpleNamespace(endpoint_gid=[2]))
            state.ros_velocity(twist, {"source_timestamp": 1_001_000_000})
            self.assertFalse(state.moving)
            self.assertIsNone(state.mode)
        state.port.write.assert_called_once_with(b"~")

    def test_periodic_sync_and_tick_wrap(self):
        link = Session()
        link.query(1.)
        self.assertTrue(link.reply(reply(link, us=0xffffd000), 1.01))
        data = parse(frame(us=0xfffff000, seq=0xffffffff))
        self.assertTrue(link.accept_sample(data, 1.03))
        self.assertTrue(link.accept_sample(parse(frame(us=0x1000, seq=0)), 1.04))
        self.assertTrue(link.query(3.02).startswith("P,22,"))
        self.assertTrue(link.reply(reply(link, "sync", us=(0xffffd000 + 2_020_000) & 0xffffffff), 3.03))
        self.assertEqual(link.sequence, 0)

    def test_calibration_csv_excludes_unverified_imu(self):
        data = parse(frame(actual=[450.6, 494.8]))
        data["wheel_counts"] = [450.6, 494.8]
        row = dict(zip(FIELDS, capture_row(data)))
        self.assertEqual(row["left_rpm"], 60)
        self.assertEqual(row["right_rpm"], 60)
        self.assertIsNone(row["ax_g"])
        data["main_imu_verified"] = True
        self.assertEqual(dict(zip(FIELDS, capture_row(data)))["az_g"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
