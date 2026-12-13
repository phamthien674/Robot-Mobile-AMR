"""Verify the real monitoring UI using mocked ROS endpoints."""
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import time
from unittest.mock import Mock, patch

from PyQt6.QtWidgets import QApplication
from sensor_msgs.msg import LaserScan

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "gui"))
from qt_robot_panel import Panel

app = QApplication([])
node = Mock()
# monitor_launcher passes rviz_view:=none, so robot.launch.py sets manage_rviz true.
node.declare_parameter.side_effect = lambda name, default: SimpleNamespace(
    value=True if name == "manage_rviz" else default)
with patch("map_panel.TransformListener"), patch("qt_robot_panel.RvizWindow") as rviz_class:
    panel = Panel(app, node, monitor_only=True)
    rviz = rviz_class.return_value
    panel.timer.stop()
    now = time.monotonic()
    assert panel.device_labels["ESP32"].text() == "Đang chờ ESP32"
    assert panel.device_labels["LiDAR"].text() == "Đang chờ scan"
    # The shared ESP32 still runs the IoT sketch: say so instead of "waiting".
    panel.safety = {"connected": False, "reason": "IOT_FIRMWARE_DETECTED"}
    panel.safety_at = now
    panel.update_device_states(now, False)
    assert panel.device_labels["ESP32"].text() == "ESP32 đang chạy firmware IoT"
    assert "switch_firmware.py robot" in panel.device_labels["IMU"].text()
    panel.update_device_states(now + 1, False)  # stale status falls back to normal text
    assert panel.device_labels["ESP32"].text() == "Đang chờ ESP32"
    panel.safety = {}

    sample = {"speed_mode": True, "imu": None}
    panel.sample = sample
    panel.last_sample = panel.safety_at = now
    # Even a simulated stale dashboard state claiming manual authority cannot start motion.
    panel.safety = {"connected": True, "session": 22, "state": "ARMED", "mode": "manual"}
    assert not panel.manual_ready(now)
    panel.safety["mode"] = "ros"
    assert not panel.navigation_ready()
    panel.send("arm_manual")
    panel.send("arm_ros")
    panel.send("f")
    panel.send("clear")
    panel.command.publish.assert_not_called()
    panel.stop()
    assert panel.command.publish.call_args.args[0].data == "s"

    panel.update_device_states(now, True)
    assert panel.device_labels["ESP32"].text() == "Đang nhận telemetry"
    assert panel.device_labels["IMU"].text() == "ESP32 chưa gửi mẫu IMU hợp lệ"
    msg = LaserScan()
    msg.header.frame_id = "laser_scan_frame"
    panel.map_panel.on_scan(msg)
    panel.update_device_states(time.monotonic(), True)
    assert panel.device_labels["LiDAR"].text() == "Đang nhận scan"
    panel.update_device_states(now + 2, False)
    assert panel.device_labels["LiDAR"].text() == "Mất scan"

    for sequence, session in enumerate((22, 23)):
        panel.telemetry(SimpleNamespace(data=json.dumps(dict(
            boot=11, session=session, us=2_000 + sequence * 20_000, left=1, right=2,
            imu=None, speed_mode=True,
        ))))
        assert panel.sample_identity == (11, session)
    panel.send("arm_manual")
    assert all(call.args[0].data == "s" for call in panel.command.publish.call_args_list)

    # Monitoring allows mapping, localization and a Nav2 dry run, but never grants the motion lease.
    from PyQt6.QtCore import QProcess
    from std_msgs.msg import Bool
    started, running = [], set()

    def fake_start(process, program, arguments):
        started.append([program, *arguments])
        running.add(process)

    def is_running(process):
        return process in running

    nav = panel.navigation
    assert nav.nav.text() == "Bật Nav2 (chạy thử, không lái)"
    with patch.object(QProcess, "start", fake_start), \
            patch.object(panel.map_panel, "running", is_running), \
            patch.object(panel.map_panel, "ready", return_value=True):
        panel.map_panel.refresh()
        assert panel.map_panel.start_button.isEnabled()
        panel.map_panel.start_slam()
        assert any("online_async_launch.py" in part for part in started[-1])
        panel.update_rviz()
        rviz.show.assert_called_with("map")  # SLAM publishes map->odom: one 2D window in map frame
        running.clear()  # SLAM stopped before localization
        nav.maps = Mock(root=Path("/maps"), load=Mock(return_value=(None, .05, None)),
                        inside=Mock(return_value=Path("/maps/demo.yaml")))
        nav.choice.addItem("demo.yaml")
        nav.choice.setCurrentText("demo.yaml")
        nav.refresh()
        assert nav.amcl.isEnabled()
        nav.start_amcl()
        assert any("localization_launch.py" in part for part in started[-1])
        assert not any(cmd[0] == "rviz2" for cmd in started), "AMCL must not open a second RViz"
        nav.allow.publish.reset_mock()
        with patch.object(nav, "ready", return_value=True):
            nav.refresh()
            assert nav.nav.isEnabled()
            nav.start_nav()
            assert any("navigation_launch.py" in part for part in started[-1])
            assert nav.running("Nav2")
            for _ in range(20):
                nav.next_heartbeat = 0.
                nav.refresh()
        leases = [c.args[0] for c in nav.allow.publish.call_args_list if isinstance(c.args[0], Bool)]
        assert leases and not any(lease.data for lease in leases), "monitor dry run granted a motion lease"
        assert nav.running("Nav2")  # dry run is not stopped for lacking motor authority
        with patch.object(nav, "ready", return_value=False):
            nav.refresh()  # localization lost -> stop Nav2
        assert nav.stopping_all
        running.clear()
    # Regression 2026-12-06 04:16: a map is selected but no scan has arrived yet. ready() must stay
    # boolean, or setEnabled(None) raises and aborts every dashboard refresh (cards stuck "waiting").
    panel.map_panel.scan = None
    assert nav.choice.currentText() == "demo.yaml"
    assert panel.map_panel.ready() is False and nav.ready() is False
    with patch("rclpy.spin_once"):
        panel.refresh()  # must not raise
    rviz.show.assert_called_with("odom")  # only monitoring: same window back in odom frame
    assert not nav.amcl.isEnabled() and not nav.nav.isEnabled()
    panel.send("arm_ros")
    assert not any(c.args[0].data in ("arm_ros", "arm_manual") for c in panel.command.publish.call_args_list
                   if hasattr(c.args[0], "data") and isinstance(c.args[0].data, str))
    panel.close()
    rviz.close.assert_called()
    panel.navigation.temp.cleanup()

print("PASS monitor dashboard: IoT notice, missing IMU, scan loss, no ARM/move/clear; SLAM/AMCL allowed; Nav2 dry run without lease")
