#!/usr/bin/env python3
"""Offline tests for the RViz MPU display (src/robot_bringup/scripts/imu_markers)."""
import importlib.machinery
import importlib.util
import math
import time
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "src/robot_bringup/scripts/imu_markers"
loader = importlib.machinery.SourceFileLoader("imu_markers", str(SCRIPT))
spec = importlib.util.spec_from_loader("imu_markers", loader)
im = importlib.util.module_from_spec(spec)
loader.exec_module(im)

from visualization_msgs.msg import Marker  # noqa: E402

REST = ((0.29, 0.39, 9.83), (math.radians(-0.4), math.radians(2.2), math.radians(-0.9)))


def by_id(markers):
    return {m.id: m for m in markers}


class BuildMarkers(unittest.TestCase):
    def test_stale_shows_only_warning(self):
        markers = im.build_markers(None, None, 0.0)
        self.assertEqual(len(markers), 1)
        self.assertEqual(markers[0].type, Marker.TEXT_VIEW_FACING)
        self.assertIn("NO DATA", markers[0].text)

    def test_rest_sample_arrows_and_text(self):
        m = by_id(im.build_markers(REST, None, 24.8))
        accel = m[1]
        self.assertEqual((accel.type, accel.header.frame_id), (Marker.ARROW, "imu_link"))
        end = accel.points[1]
        self.assertAlmostEqual(end.z, 9.83 * im.ACCEL_SCALE, places=6)  # gravity reaction points up
        self.assertEqual(m[2].type, Marker.ARROW)
        self.assertIn("24.8 Hz", m[0].text)
        self.assertIn("+9.83", m[0].text)
        self.assertIn("+2.20", m[0].text)  # gyro shown in deg/s
        self.assertIn("no /imu/data", m[0].text)
        self.assertTrue(all(x.lifetime.nanosec == int(im.STALE_S * 1e9) for x in m.values()))

    def test_marker_text_is_ascii(self):
        half = math.radians(10) / 2
        for markers in (im.build_markers(None, None, 0.0),
                        im.build_markers(REST, None, 33.0),
                        im.build_markers(REST, (math.sin(half), 0.0, 0.0, math.cos(half)), 33.0)):
            for marker in markers:
                self.assertTrue(marker.text.isascii(), marker.text)

    def test_arrow_is_capped(self):
        m = by_id(im.build_markers(((0, 0, 200.0), (0, 0, 10.0)), None, 1.0))
        for marker_id in (1, 2):
            p = m[marker_id].points[1]
            self.assertAlmostEqual(math.sqrt(p.x ** 2 + p.y ** 2 + p.z ** 2), im.ARROW_MAX, places=6)

    def test_attitude_triad_and_euler(self):
        half = math.radians(30) / 2
        q = (math.sin(half), 0.0, 0.0, math.cos(half))  # roll 30 deg
        roll, pitch, yaw = im.euler(q)
        self.assertAlmostEqual(roll, 30.0, places=6)
        self.assertAlmostEqual(pitch, 0.0, places=6)
        self.assertAlmostEqual(yaw, 0.0, places=6)
        m = by_id(im.build_markers(REST, q, 25.0))
        for marker_id in (10, 11, 12):
            axis = m[marker_id]
            self.assertEqual(axis.header.frame_id, "base_link")
            self.assertAlmostEqual(axis.pose.orientation.x, q[0])
            self.assertAlmostEqual(axis.pose.position.z, im.ATTITUDE_OFFSET)
        self.assertIn("+30.0", m[0].text)


class Configs(unittest.TestCase):
    def test_rviz_configs_show_imu_markers(self):
        for name in ("robot_model_2d.rviz", "robot_model_3d.rviz", "robot.rviz", "slam_nav_2d.rviz"):
            config = yaml.safe_load((ROOT / "src/robot_bringup/config" / name).read_text())
            topics = [d.get("Topic", {}).get("Value") for d in config["Visualization Manager"]["Displays"]
                      if d["Class"] == "rviz_default_plugins/MarkerArray"]
            self.assertIn("/robot/imu_markers", topics, name)

    def test_launch_and_install(self):
        launch = (ROOT / "src/robot_bringup/launch/robot.launch.py").read_text()
        self.assertIn('executable="imu_markers"', launch)
        self.assertIn("scripts/imu_markers", (ROOT / "src/robot_bringup/CMakeLists.txt").read_text())


class LiveNode(unittest.TestCase):
    def test_node_republishes_imu_as_markers(self):
        import rclpy
        from rclpy.qos import qos_profile_sensor_data
        from sensor_msgs.msg import Imu
        from visualization_msgs.msg import MarkerArray
        rclpy.init()
        try:
            node = im.ImuMarkers()
            probe = rclpy.create_node("imu_markers_probe")
            raw = probe.create_publisher(Imu, "/imu/data_raw", qos_profile_sensor_data)
            received = []
            probe.create_subscription(MarkerArray, "/robot/imu_markers", received.append, 10)
            executor = rclpy.executors.SingleThreadedExecutor()
            executor.add_node(node)
            executor.add_node(probe)
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                msg = Imu()
                msg.linear_acceleration.z = 9.8
                raw.publish(msg)
                executor.spin_once(timeout_sec=0.02)
                if any(len(a.markers) > 1 for a in received):
                    break
            self.assertTrue(received, "no MarkerArray published")
            full = [a for a in received if len(a.markers) > 1]
            self.assertTrue(full, "IMU sample did not produce arrows")
            self.assertTrue(any("MPU 0x69" in m.text for m in full[-1].markers))
            node.destroy_node()
            probe.destroy_node()
        finally:
            rclpy.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)
