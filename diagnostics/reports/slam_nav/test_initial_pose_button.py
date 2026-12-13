#!/usr/bin/env python3
"""'Đặt xe tại điểm xuất phát SLAM': /initialpose at the map origin, only on a click."""
import ast
import sys
import textwrap
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = (ROOT / "gui/navigation_panel.py").read_text()
sys.path.insert(0, str(ROOT / "gui"))


def method(name):
    tree = ast.parse(SRC)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(SRC, node)
    raise AssertionError(name)


class InitialPoseButton(unittest.TestCase):
    def run_click(self, amcl_running):
        from geometry_msgs.msg import PoseWithCovarianceStamped  # noqa: F401  (ROS sourced)
        sent = []
        ns = {}
        exec("from geometry_msgs.msg import PoseWithCovarianceStamped\n"
             + textwrap.dedent("    " + method("pose_at_origin")), ns)
        clock = types.SimpleNamespace(now=lambda: types.SimpleNamespace(
            to_msg=lambda: __import__("builtin_interfaces.msg", fromlist=["Time"]).Time(sec=5)))
        fake = types.SimpleNamespace(
            running=lambda name: amcl_running and name == "AMCL",
            node=types.SimpleNamespace(get_clock=lambda: clock),
            initial_pose=types.SimpleNamespace(publish=sent.append),
            status=types.SimpleNamespace(setText=lambda _t: None))
        ns["pose_at_origin"](fake)
        return sent

    def test_click_publishes_origin_in_map_frame(self):
        (msg,) = self.run_click(True)
        self.assertEqual(msg.header.frame_id, "map")
        p = msg.pose.pose
        self.assertEqual((p.position.x, p.position.y, p.orientation.z, p.orientation.w), (0, 0, 0, 1))
        self.assertEqual((msg.pose.covariance[0], msg.pose.covariance[7]), (0.25, 0.25))
        self.assertAlmostEqual(msg.pose.covariance[35], 0.0685)

    def test_no_pose_without_amcl(self):
        self.assertEqual(self.run_click(False), [])

    def test_never_sent_automatically(self):
        self.assertNotIn("pose_at_origin", method("refresh"))
        self.assertNotIn("initial_pose.publish", method("refresh"))
        self.assertNotIn("pose_at_origin", method("start_amcl"))
        self.assertEqual(SRC.count("initial_pose.publish"), 1)
        # AMCL itself still never guesses a pose.
        self.assertIn("set_initial_pose=False", (ROOT / "gui/nav_config.py").read_text())

    def test_stuck_nomotion_request_is_dropped(self):
        refresh, start = method("refresh"), method("start_amcl")
        self.assertIn("now - self.last_nomotion > 2.", refresh)
        self.assertIn("self.nomotion_request = None", start)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
