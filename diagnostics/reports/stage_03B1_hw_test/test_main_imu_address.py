"""Offline bridge and launch checks. No ROS nodes or hardware are started."""
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import yaml
from launch import LaunchContext

REPORTS = Path(__file__).resolve().parents[1]
ROOT = REPORTS.parents[1]
sys.path.insert(0, str(REPORTS / "stage_02"))
from test_regression import FIRMWARE, Session, connect, make_bridge, receive, reply


class MainImuAddress(unittest.TestCase):
    def test_hello_without_a_first_sample_starts_a_new_session(self):
        bridge = make_bridge()
        connect(bridge.link)
        with patch("time.monotonic", return_value=1.2):
            bridge.poll()
        self.assertEqual(bridge.link.id, 22)
        bridge.port.write.assert_not_called()
        with patch("time.monotonic", return_value=1.32):
            bridge.poll()
        self.assertIsNone(bridge.link.id)
        self.assertEqual(bridge.link.pending[0], "hello")
        writes = [call.args[0] for call in bridge.port.write.call_args_list]
        self.assertEqual(writes[0], b"~")
        self.assertTrue(writes[1].startswith(b"H,2,"))
        bridge.port.close.assert_not_called()

        self.assertTrue(bridge.link.reply(reply(bridge.link, session=44), 1.33))
        receive(bridge, 1.35, session=44)
        bridge.imu.publish.assert_called_once()

    def test_status_distinguishes_open_serial_from_missing_telemetry(self):
        bridge = make_bridge()
        bridge.report_status(1.0)
        self.assertIn('"reason": "WAITING_HELLO"', bridge.status.publish.call_args.args[0].data)
        connect(bridge.link)
        bridge.report_status(1.02)
        self.assertIn('"reason": "WAITING_TELEMETRY"', bridge.status.publish.call_args.args[0].data)

    def test_iot_firmware_lines_are_reported_without_publishing(self):
        # Exact lines captured by the 21:40 operator probe while app0 held the IoT sketch.
        lines = (b"L:0 R:-1 | RPM L:0.00 R:0.00 | PWM L:0 R:0 | I2C_FAULT\n"
                 b"VIB DROP #2181: no WiFi client\n")
        bridge = make_bridge()
        bridge.get_logger = Mock()
        with patch("time.monotonic", return_value=1.0):
            bridge.handle_serial(lines, 1.0)
        bridge.report_status(1.05)
        status = bridge.status.publish.call_args.args[0].data
        self.assertIn('"reason": "IOT_FIRMWARE_DETECTED"', status)
        self.assertIn('"connected": false', status)
        bridge.get_logger.return_value.warning.assert_called()
        self.assertIn("switch_firmware.py robot", bridge.get_logger.return_value.warning.call_args.args[0])
        bridge.imu.publish.assert_not_called()
        bridge.samples.publish.assert_not_called()
        bridge.port.write.assert_not_called()
        self.assertIsNone(bridge.link.id)
        bridge.report_status(3.1)
        self.assertIn('"reason": "WAITING_HELLO"', bridge.status.publish.call_args.args[0].data)

    def test_robot_frames_and_noise_are_not_reported_as_iot(self):
        from serial_protocol import foreign_firmware
        from test_regression import frame
        self.assertIsNone(foreign_firmware(frame()))
        self.assertIsNone(foreign_firmware(b"robot-io-check-mpu-v1 mke_probe_status=0"))
        self.assertIsNone(foreign_firmware(b"garbage \xff\x00"))
        self.assertEqual(foreign_firmware(b"VIB MPU 0x68 READY | nominal 200 Hz | axis z"), "iot")
        self.assertEqual(foreign_firmware(b"MKE-M18 detected at 0x40, all motors stopped"), "iot")
        bridge = make_bridge()
        bridge.get_logger = Mock()
        connect(bridge.link)
        receive(bridge, 1.03)
        bridge.get_logger.return_value.warning.assert_not_called()
        bridge.imu.publish.assert_called_once()

    def test_preview_launch_states_it_has_no_imu(self):
        module = runpy.run_path(str(ROOT / "src/robot_bringup/launch/robot_preview.launch.py"))
        context = LaunchContext()
        context.launch_configurations.update(dict(rviz_view="3d", model="schematic", lidar_port=""))
        with patch.object(Path, "read_text", return_value="<robot name='x'/>"), \
                patch.dict(module["preview_nodes"].__globals__,
                           get_package_share_directory=lambda _name: "/nonexistent"):
            actions = module["preview_nodes"](context)
        messages = [a.msg[0].text for a in actions if type(a).__name__ == "LogInfo"]
        self.assertEqual(len(messages), 1)
        self.assertIn("không có /imu", messages[0])
        self.assertIn("python3 app.py", messages[0])
        executables = [getattr(a, "node_executable", None) for a in actions]
        self.assertNotIn("usb_bridge", executables)

    def test_candidate_known_but_not_approved_for_motion(self):
        for version in ("doan-drive-2.0", "doan-drive-2.0.1", "doan-drive-2.0.2",
                        "doan-drive-2.0.3", FIRMWARE, "doan-drive-2.1.0-iot"):
            with self.subTest(version=version):
                link = Session()
                link.query(1.0)
                self.assertTrue(link.reply(reply(link, fw=version), 1.01))
                self.assertTrue(link.fresh_tick(0, 1.02))
                self.assertFalse(link.motion_supported)
                self.assertIsNone(link.command("A", 1.02, reference=0))
                self.assertIsNone(link.command("V", 1.02, (1.0, 1.0), reference=0))

    def test_missing_sample_is_never_published_as_raw_imu(self):
        bridge = make_bridge()
        bridge.get_logger = Mock()
        connect(bridge.link)
        receive(bridge, 1.03, imu=None)
        bridge.imu.publish.assert_not_called()
        bridge.get_logger.return_value.warning.assert_called_once()
        self.assertIn('"imu": null', bridge.samples.publish.call_args.args[0].data)

    def test_unverified_imu_is_not_selected_by_ekf(self):
        package = ROOT / "src/robot_bringup"
        module = runpy.run_path(str(package / "launch/robot.launch.py"))
        config = yaml.safe_load((package / "config/robot.yaml").read_text())
        config.update(gyro_bias=[0, 0, 0], imu_pose=[0, 0, 0, 0, 0, 0])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config.yaml"
            path.write_text(yaml.safe_dump(config))
            for profile in ("gyro", "baseline"):
                for verified in (False, True):
                    with self.subTest(profile=profile, verified=verified):
                        context = LaunchContext()
                        context.launch_configurations.update(dict(
                            calibration=str(path), model_urdf="", rviz_view="2d",
                            main_imu_verified=str(verified).lower(), ekf_profile=profile))
                        with patch.dict(module["nodes"].__globals__, {
                            "get_package_share_directory": lambda _: str(package),
                            "Node": lambda **kwargs: kwargs,
                        }):
                            actions = module["nodes"](context)
                        ekf = next(n for n in actions if isinstance(n, dict) and n["executable"] == "ekf_node")
                        imu_settings = ekf["parameters"][-1]
                        self.assertEqual("imu0" in imu_settings, verified)
                        self.assertNotIn("imu0", yaml.safe_load(
                            (package / "config" / ("ekf_baseline.yaml" if profile == "baseline"
                                                   else "ekf.yaml")).read_text()
                        )["ekf_filter_node"]["ros__parameters"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
