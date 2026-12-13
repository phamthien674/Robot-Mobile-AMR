#!/usr/bin/env python3
"""Nav2 must leave exactly one /cmd_vel publisher (velocity_smoother): usb_bridge DISARMs on
more than one. Stock Humble navigation_launch.py also lets behavior_server publish /cmd_vel
(measured 2026-12-08: 5 behavior_server + 1 velocity_smoother publishers)."""
import difflib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OURS = ROOT / "src/robot_bringup/launch/single_cmd_vel_navigation_launch.py"
STOCK = Path("/opt/ros/humble/share/nav2_bringup/launch/navigation_launch.py")


class SingleCmdVel(unittest.TestCase):
    def test_only_behavior_server_remap_differs(self):
        def code(path):
            return [l for l in path.read_text().splitlines() if not l.startswith("#")]
        diff = [l for l in difflib.ndiff(code(STOCK), code(OURS)) if l[:1] in "+-"]
        added = [l for l in diff if l.startswith("+")]
        removed = [l for l in diff if l.startswith("-")]
        self.assertEqual(len(added), 2, diff)
        self.assertEqual(len(removed), 2, diff)
        for line in added:
            self.assertIn("remappings=remappings + [('cmd_vel', 'cmd_vel_nav')]", line)

    def test_both_behavior_server_variants_remapped(self):
        text = OURS.read_text()
        for marker in ("executable='behavior_server'", "plugin='behavior_server::BehaviorServer'"):
            block = text[text.index(marker):text.index(marker) + 600]
            self.assertIn("('cmd_vel', 'cmd_vel_nav')", block.split("),")[0] + ")")

    def test_gui_and_standalone_launch_use_it(self):
        gui = (ROOT / "gui/navigation_panel.py").read_text()
        self.assertIn('"robot_bringup", "single_cmd_vel_navigation_launch.py"', gui)
        self.assertNotIn('"navigation_launch.py"', gui)
        launch = (ROOT / "src/robot_bringup/launch/navigation.launch.py").read_text()
        self.assertIn("single_cmd_vel_navigation_launch.py", launch)
        self.assertNotIn('bringup / "navigation_launch.py"', launch)

    def test_bridge_still_requires_single_publisher(self):
        bridge = (ROOT / "src/robot_bringup/scripts/usb_bridge").read_text()
        self.assertIn("if len(publishers) != 1:", bridge)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
