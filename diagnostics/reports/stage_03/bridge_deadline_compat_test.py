"""Protocol v2 compatibility without a serial port or DDS context."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stage_02"))
from test_regression import FIRMWARE, String, Session, frame, make_bridge, parse, receive, reply
from serial_protocol import MONITOR_ONLY_FIRMWARE


class DeadlineCompatibility(unittest.TestCase):
    def test_old_firmware_reports_telemetry_but_never_gets_arm_or_velocity(self):
        bridge = make_bridge()
        bridge.link.query(1.)
        self.assertTrue(bridge.link.reply(reply(bridge.link, fw=MONITOR_ONLY_FIRMWARE), 1.01))
        receive(bridge, 1.03)
        with patch("time.monotonic", return_value=1.04):
            bridge.command(String(data="arm_manual:22:1040000000"))
            bridge.mode = "manual"
            bridge.driver_state = "ARMED"
            bridge.command(String(data="f:22:1040000000"))
        self.assertIsNone(bridge.link.command("V", 1.04, (100, 100)))
        self.assertFalse(bridge.moving)
        bridge.port.write.assert_not_called()
        self.assertIn('"speed_mode": false', bridge.samples.publish.call_args.args[0].data)
        bridge.command(String(data="disarm"))
        bridge.port.write.assert_called_once_with(b"~")

    def test_sync_cannot_switch_firmware_capability_mid_session(self):
        link = Session()
        link.query(1.)
        self.assertTrue(link.reply(reply(link, fw=MONITOR_ONLY_FIRMWARE), 1.01))
        link.query(4.)
        self.assertFalse(link.reply(reply(link, kind="sync", fw=FIRMWARE), 4.01))
        self.assertFalse(link.motion_supported)

    def test_motor_io_diagnostics_do_not_replace_requested_pwm(self):
        data = parse(frame(pwm=[0, 0], motor_ack_pwm=[25, None], motor_i2c=[5, 2],
                           state="FAULT", reason="MOTOR_I2C"))
        self.assertEqual(data["pwm"], [0, 0])
        self.assertEqual(data["motor_ack_pwm"], [25, None])
        self.assertEqual(data["motor_i2c"], [5, 2])
        self.assertIsNone(parse(frame(motor_ack_pwm=[True, None], motor_i2c=[0, -1])))
        self.assertIsNone(parse(frame(motor_ack_pwm=[10, None])))
        self.assertIsNotNone(parse(frame()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
