"""Exercise monitor startup and lifecycle without opening serial or initializing DDS."""
import fcntl
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from launch import LaunchContext, LaunchDescription, LaunchService
from launch.actions import ExecuteProcess, IncludeLaunchDescription
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, String

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "diagnostics/reports/stage_02"))
import app
import monitor_launcher as launcher
SCAN = launcher.stuck_flash_tools
from test_regression import Bridge, CONFIG, FIRMWARE, connect, receive


class StartupTest(unittest.TestCase):
    def setUp(self):
        # Tests must not depend on processes running on this machine.
        guard = patch.object(launcher, "stuck_flash_tools", return_value=[])
        guard.start()
        self.addCleanup(guard.stop)

    def test_source_and_dashboard_dispatch_do_not_call_each_other(self):
        with patch.object(sys, "argv", ["app.py"]), patch("monitor_launcher.run", return_value=0) as run:
            self.assertEqual(app.main(), 0)
            run.assert_called_once_with(ROOT, build=False, control=False)
        with patch.object(sys, "argv", ["app.py", "--control"]), patch("monitor_launcher.run", return_value=0) as run:
            self.assertEqual(app.main(), 0)
            run.assert_called_once_with(ROOT, build=False, control=True)
        with patch.object(sys, "argv", ["app.py", "--control", "--build-monitor"]), \
                patch("monitor_launcher.run") as run:
            self.assertEqual(app.main(), 2)
            run.assert_not_called()
        args = ["--ros-args", "-p", "monitor_only:=true"]
        with patch.object(sys, "argv", ["app.py", "--dashboard-only", *args]), \
                patch.object(app, "dashboard", return_value=0) as dashboard, \
                patch("monitor_launcher.run") as run:
            self.assertEqual(app.main(), 0)
            dashboard.assert_called_once_with(args)
            run.assert_not_called()

    def test_missing_and_stale_overlay_do_not_start_any_process(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            with (cache / "test.lock").open("a") as lock, patch("os.execvp") as execute:
                with self.assertRaisesRegex(RuntimeError, "--build-monitor"):
                    launcher.start_overlay(ROOT, cache, "new", lock)
                (cache / "install").mkdir()
                (cache / "install/local_setup.bash").touch()
                (cache / "source.sha256").write_text("old\n")
                with self.assertRaisesRegex(RuntimeError, "--build-monitor"):
                    launcher.start_overlay(ROOT, cache, "new", lock)
                execute.assert_not_called()

    def test_launch_uses_by_id_and_inherits_session_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            node_dir = cache / "install/robot_bringup/lib/robot_bringup"
            node_dir.mkdir(parents=True)
            (cache / "install/local_setup.bash").touch()
            (cache / "source.sha256").write_text("current\n")
            for name in ("usb_bridge", "app.py"):
                path = node_dir / name
                path.touch()
                path.chmod(0o700)

            with (cache / "test.lock").open("a") as lock, patch.dict(os.environ, {}, clear=True), \
                    patch("os.execvp") as execute, patch.object(Path, "is_char_device", return_value=True):
                launcher.start_overlay(ROOT, cache, "current", lock)
                program, args = execute.call_args.args
                self.assertEqual(program, "bash")
                self.assertTrue(os.get_inheritable(lock.fileno()))
                self.assertIn("esp_port:=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00", args)
                self.assertIn("lidar_port:=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B90000071-if00", args)
                self.assertIn("monitor_only:=true", args)
                self.assertIn("main_imu_verified:=false", args)
                self.assertIn("ekf_profile:=wheel", args)
                self.assertIn("rviz_view:=none", args)  # dashboard owns the single 2D RViz
                self.assertNotIn("rviz_view:=3d", args)
                self.assertIn("exec ros2 launch robot_bringup robot.launch.py", args[2])
                self.assertNotIn("monitor_only:=false", args)
                # --control: same checks and ports, only monitor_only flips.
                launcher.start_overlay(ROOT, cache, "current", lock, control=True)
                _, control_args = execute.call_args.args
                self.assertIn("monitor_only:=false", control_args)
                self.assertNotIn("monitor_only:=true", control_args)
                self.assertEqual([a for a in control_args if not a.startswith("monitor_only")],
                                 [a for a in args if not a.startswith("monitor_only")])
        with self.assertRaisesRegex(RuntimeError, "ROBOT_ESP_PORT"):
            launcher.port_arguments({"ROBOT_ESP_PORT": "/dev/ttyACM0"})

    def test_stuck_esptool_on_esp32_blocks_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory)
            for pid, command in ((101, b"python3\0esptool.py\0--port\0/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00\0get_security_info"),
                                 (102, b"hclidar_driver_ros2_node\0usb-1a86_USB_Single_Serial_5B90000071-if00"),
                                 (103, b"python3\0esptool.py\0--port\0/dev/ttyUSB9")):
                (proc / str(pid)).mkdir()
                (proc / str(pid) / "cmdline").write_bytes(command)
            (proc / "self").mkdir()
            self.assertEqual(SCAN(proc=proc), [101])
        with patch.object(launcher, "stuck_flash_tools", return_value=[4242]), \
                patch.object(launcher.os, "execvp") as execvp, \
                tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / "install/robot_bringup/lib/robot_bringup").mkdir(parents=True)
            (cache / "install/local_setup.bash").write_text("")
            (cache / "source.sha256").write_text("sig\n")
            for name in ("app.py", "usb_bridge"):
                path = cache / "install/robot_bringup/lib/robot_bringup" / name
                path.write_text("")
                path.chmod(0o755)
            with self.assertRaisesRegex(RuntimeError, "esptool vẫn giữ cổng ESP32.*4242"):
                launcher.start_overlay(ROOT, cache, "sig", Mock())
            execvp.assert_not_called()

    def test_second_monitor_instance_fails_before_start(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(Path, "home", return_value=Path(directory)):
            cache = Path(directory) / ".cache/doan_robot/monitor"
            cache.mkdir(parents=True)
            with (cache / "session.lock").open("a") as lock, patch.object(launcher, "start_overlay") as start:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertEqual(launcher.run(ROOT), 1)
                start.assert_not_called()

    def test_monitor_launch_routes_gui_and_stops_siblings_when_it_exits(self):
        module = runpy.run_path(str(ROOT / "src/robot_bringup/launch/robot.launch.py"))
        context = LaunchContext()
        context.launch_configurations.update(
            monitor_only="true", main_imu_verified="true", ekf_profile="baseline",
            model_urdf="auto", left_wheel_joint="left_wheel_joint", right_wheel_joint="right_wheel_joint",
            rviz_view="3d", calibration=str(ROOT / "src/robot_bringup/config/robot.yaml"),
            lidar_port="/dev/null")
        definitions = {}
        actions = {}

        def fake_node(**kwargs):
            name = kwargs["executable"]
            definitions[name] = kwargs
            code = ("pass" if name == "app.py" else
                    "import signal, sys, time; signal.signal(signal.SIGINT, lambda *a: sys.exit(0)); time.sleep(60)")
            actions[name] = ExecuteProcess(cmd=[sys.executable, "-c", code])
            return actions[name]

        with patch.dict(module["nodes"].__globals__, {"Node": fake_node,
                        "get_package_share_directory": lambda _: str(ROOT / "src/robot_bringup")}):
            launch_actions = module["nodes"](context)
        self.assertEqual(definitions["app.py"]["arguments"], ["--dashboard-only"])
        self.assertTrue(definitions["app.py"]["parameters"][0]["monitor_only"])
        self.assertTrue(definitions["usb_bridge"]["parameters"][3]["monitor_only"])
        self.assertFalse(definitions["usb_bridge"]["parameters"][3]["main_imu_verified"])
        self.assertNotIn("imu0", definitions["ekf_node"]["parameters"][-1])
        self.assertEqual(dict(launch_actions[-1].launch_arguments)["fixed_frame"], "base_link")
        self.assertFalse(definitions["app.py"]["parameters"][0]["manage_rviz"])
        # rviz_view none: no launch viewer, the dashboard manages RViz; unknown views rejected.
        definitions.clear()
        context.launch_configurations["rviz_view"] = "none"
        with patch.dict(module["nodes"].__globals__, {"Node": fake_node,
                        "get_package_share_directory": lambda _: str(ROOT / "src/robot_bringup")}):
            none_actions = module["nodes"](context)
        self.assertTrue(definitions["app.py"]["parameters"][0]["manage_rviz"])
        includes = [a for a in none_actions if isinstance(a, IncludeLaunchDescription)]
        sources = " ".join(str(a.launch_description_source.location) for a in includes)
        self.assertNotIn("view_lidar", sources)
        self.assertIn("robot_lidar", sources)
        context.launch_configurations["rviz_view"] = "4d"
        with self.assertRaisesRegex(ValueError, "rviz_view"):
            module["nodes"](context)
        context.launch_configurations["rviz_view"] = "3d"
        # Control mode also ends the session when the dashboard closes.
        context.launch_configurations["monitor_only"] = "false"
        with patch.dict(module["nodes"].__globals__, {"Node": fake_node,
                        "get_package_share_directory": lambda _: str(ROOT / "src/robot_bringup")}):
            control_actions = module["nodes"](context)
        self.assertFalse(definitions["app.py"]["parameters"][0]["monitor_only"])
        self.assertEqual(type(control_actions[0]).__name__, "RegisterEventHandler")
        context.launch_configurations["monitor_only"] = "true"
        with patch.dict(module["nodes"].__globals__, {"Node": fake_node,
                        "get_package_share_directory": lambda _: str(ROOT / "src/robot_bringup")}):
            launch_actions = module["nodes"](context)
        # Run the actual dashboard exit handler with two disposable host processes.
        service = LaunchService(argv=[])
        service.include_launch_description(LaunchDescription([
            launch_actions[0], actions["usb_bridge"], actions["app.py"],
        ]))
        self.assertEqual(service.run(), 0)

    def test_monitor_bridge_denies_motion_with_approved_firmware_in_mock(self):
        settings = dict(CONFIG["wheels"], speed_kp=.08, speed_ki=.5, monitor_only=True)
        with patch.multiple(
            Bridge, declare_parameter=lambda _, key, default: SimpleNamespace(value=settings.get(key, default)),
            create_publisher=Mock(side_effect=lambda *a, **k: Mock()),
            create_subscription=Mock(), create_timer=Mock(),
        ), patch.object(Bridge.__bases__[0], "__init__", return_value=None):
            bridge = Bridge()
        self.assertTrue(bridge.speed_calibrated)
        self.assertFalse(bridge.speed_mode)
        bridge.port = Mock()
        bridge.get_clock = Mock()
        bridge.get_clock.return_value.now.return_value = Mock(
            nanoseconds=10_000_000_000, clock_type=bridge.steady_clock.clock_type)
        with patch("serial_protocol.MOTION_APPROVED_FIRMWARE", (FIRMWARE,)), \
                patch("time.monotonic", return_value=1.):
            bridge.reset_session()
        with patch("serial_protocol.MOTION_APPROVED_FIRMWARE", (FIRMWARE,)):
            connect(bridge.link)
            bridge.joints = None
            bridge.odom_calibrated = False
            receive(bridge, 1.03)
            self.assertTrue(bridge.link.motion_supported)
            self.assertTrue(bridge.active_link(1.04))
            with patch("time.monotonic", return_value=1.04):
                bridge.command(String(data="arm_manual:22:1040000000"))
                bridge.command(String(data="arm_ros:22:1040000000"))
            bridge.driver_state = "ARMED"
            bridge.velocity_command(.12, 0, 1.04)
            self.assertFalse(bridge.moving)
            # Nav2 dry run path: lease + /cmd_vel from a ROS node must not move the robot either.
            twist = Twist()
            twist.linear.x = .1
            with patch("time.monotonic", return_value=1.05):
                bridge.navigation_lease(Bool(data=True), {})
                bridge.ros_velocity(twist, {})
            self.assertNotEqual(bridge.mode, "ros")
            self.assertLessEqual(bridge.nav_until, 1.05)
            self.assertFalse(bridge.moving)
            bridge.port.write.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
