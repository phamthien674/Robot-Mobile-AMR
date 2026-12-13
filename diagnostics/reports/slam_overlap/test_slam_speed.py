#!/usr/bin/env python3
"""SLAM mapping speed: while SLAM runs the GUI sends F/B/L/R and the bridge maps them to slow
speeds. ARM/clear/disarm must never be rewritten. Source-level check; no ROS or hardware."""
import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BRIDGE = (ROOT / "src/robot_bringup/scripts/usb_bridge").read_text()
GUI = (ROOT / "gui/qt_robot_panel.py").read_text()


def manual_table():
    start = BRIDGE.index("manual = {")
    end = BRIDGE.index("}", start) + 1
    text = re.sub(r"#[^\n]*", "", BRIDGE[start + len("manual = "):end])
    return ast.literal_eval(text)


class SlamSpeed(unittest.TestCase):
    def test_slow_entries_are_slower(self):
        m = manual_table()
        for fast, slow in zip("fblr", "FBLR"):
            self.assertIn(slow, m)
            self.assertLess(abs(m[slow][0]) + abs(m[slow][1]), abs(m[fast][0]) + abs(m[fast][1]))
        # 7 Hz LiDAR: at most ~5 deg of rotation per scan.
        self.assertLessEqual(abs(m["L"][1]) / 7.0, 0.09)
        self.assertLessEqual(abs(m["F"][0]), 0.2)

    def test_gui_only_rewrites_directions(self):
        self.assertIn('if direction in ("f", "b", "l", "r") and self.slam_slow():', GUI)

    def test_arrows_drive_from_map_tab(self):
        # SLAM is started on tab 1 ("Bản đồ & Điều hướng"); arrows must drive there too,
        # and both entry points (key filter and start) must use the same rule.
        self.assertIn("return self.tabs.currentIndex() in (0, 1)", GUI)
        self.assertNotIn("currentIndex() == 0", GUI)
        self.assertNotIn("currentIndex() != 0", GUI)
        self.assertEqual(GUI.count("self.drive_tab()"), 2)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
