#!/usr/bin/env python3
"""Single dashboard RViz 2D: frame switching, user close, shutdown; and the slam_nav_2d.rviz
config. Fake QProcess, no rviz2, no ROS graph, no hardware. Run with the PyQt6 venv python."""
import sys
import unittest
from pathlib import Path

import yaml
from PyQt6.QtCore import QProcess

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "gui"))
import rviz_window  # noqa: E402
from rviz_window import RvizWindow  # noqa: E402

CONFIG = ROOT / "src/robot_bringup/config/slam_nav_2d.rviz"


class Signal:
    def __init__(self):
        self.slots = []

    def connect(self, slot):
        self.slots.append(slot)

    def emit(self, *args):
        for slot in self.slots:
            slot(*args)


class FakeProcess:
    def __init__(self):
        self.finished = Signal()
        self.alive, self.pid, self.starts, self.terminated = False, 0, [], 0

    def state(self):
        return QProcess.ProcessState.Running if self.alive else QProcess.ProcessState.NotRunning

    def processId(self):
        return self.pid if self.alive else 0

    def start(self, program, arguments):
        assert not self.alive, "started twice"
        self.alive, self.pid = True, self.pid + 100
        self.starts.append([program, *arguments])

    def terminate(self):
        self.terminated += 1

    def exit(self):  # rviz2 process ends (after terminate, or user closed the window)
        self.alive = False
        self.finished.emit(0, None)

    def waitForFinished(self, _ms):
        self.exit()
        return True


class Window(unittest.TestCase):
    def setUp(self):
        self.process, self.timers = FakeProcess(), []
        self.window = RvizWindow(config=CONFIG, process=self.process,
                                 later=lambda ms, fn: self.timers.append((ms, fn)))

    def frames(self):
        return [start[start.index("-f") + 1] for start in self.process.starts]

    def test_monitoring_opens_one_odom_window(self):
        for _ in range(5):
            self.window.show("odom")
        self.assertEqual(self.frames(), ["odom"])
        self.assertEqual(self.process.starts[0][:3], ["rviz2", "-d", str(CONFIG)])

    def test_slam_switches_to_map_after_old_window_exits(self):
        self.window.show("odom")
        self.window.show("map")
        self.window.show("map")  # refresh while the old window is still closing
        self.assertEqual(self.process.terminated, 1)
        self.assertEqual(self.frames(), ["odom"])
        self.process.exit()
        self.assertEqual(self.frames(), ["odom", "map"])
        self.window.show("odom")  # SLAM stopped
        self.process.exit()
        self.assertEqual(self.frames(), ["odom", "map", "odom"])

    def test_stuck_window_is_force_killed(self):
        killed = []
        rviz_window.kill_tree, original = killed.append, rviz_window.kill_tree
        try:
            self.window.show("odom")
            pid = self.process.processId()
            self.window.show("map")
            (ms, force), = self.timers
            self.assertEqual(ms, RvizWindow.STOP_GRACE_MS)
            force()
            self.assertEqual(killed, [pid])
        finally:
            rviz_window.kill_tree = original

    def test_user_closed_window_stays_closed_until_frame_change_or_reopen(self):
        self.window.show("odom")
        self.process.exit()  # user closed it
        for _ in range(3):
            self.window.show("odom")
        self.assertEqual(self.frames(), ["odom"])
        self.window.reopen()
        self.assertEqual(self.frames(), ["odom", "odom"])
        self.process.exit()
        self.window.show("map")  # mode change brings it back
        self.assertEqual(self.frames(), ["odom", "odom", "map"])

    def test_hide_stops_without_restart(self):
        self.window.show("map")
        self.window.hide()
        self.process.exit()
        self.window.hide()
        self.assertEqual(self.frames(), ["map"])
        self.assertFalse(self.window.running())

    def test_close_on_dashboard_exit(self):
        self.window.show("odom")
        self.window.close()
        self.assertFalse(self.window.running())
        self.window.show("map")
        self.window.reopen()
        self.assertEqual(self.frames(), ["odom"])


class Config(unittest.TestCase):
    def setUp(self):
        self.rviz = yaml.safe_load(CONFIG.read_text())
        self.manager = self.rviz["Visualization Manager"]

    def topics(self):
        out = {}
        for display in self.manager["Displays"]:
            topic = display.get("Topic") or display.get("Description Topic") or {}
            if topic.get("Value"):
                out[topic["Value"]] = display["Class"]
        return out

    def test_top_down_view(self):
        self.assertEqual(self.manager["Views"]["Current"]["Class"], "rviz_default_plugins/TopDownOrtho")
        self.assertNotIn("Orbit", CONFIG.read_text())

    def test_slam_amcl_and_nav_displays(self):
        topics = self.topics()
        for topic in ("/map", "/scan", "/plan", "/local_plan", "/global_costmap/costmap",
                      "/local_costmap/costmap", "/robot_description", "/robot/imu_markers",
                      "/odometry/filtered"):
            self.assertIn(topic, topics)
        self.assertEqual(topics["/particle_cloud"], "nav2_rviz_plugins/ParticleCloud")

    def test_pose_and_goal_tools(self):
        tools = {tool["Class"]: tool for tool in self.manager["Tools"]}
        self.assertEqual(tools["rviz_default_plugins/SetInitialPose"]["Topic"]["Value"], "/initialpose")
        self.assertIn("nav2_rviz_plugins/GoalTool", tools)
        self.assertIn("nav2_rviz_plugins/Navigation 2", [p["Class"] for p in self.rviz["Panels"]])

    def test_plugins_exist_in_ros_humble(self):
        plugins = Path("/opt/ros/humble/share/nav2_rviz_plugins/plugins_description.xml").read_text()
        for name in ("ParticleCloud", "GoalTool"):
            self.assertIn(f'name="nav2_rviz_plugins/{name}"', plugins)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
