#!/usr/bin/env python3
"""slam_nav_2d.rviz: the EKF odometry display must not cover the SLAM map (no covariance
ellipse, no arrow history) and the other displays must still be present."""
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "src/robot_bringup/config/slam_nav_2d.rviz"


class RvizConfig(unittest.TestCase):
    def setUp(self):
        self.displays = {d["Name"]: d for d in yaml.safe_load(CONFIG.read_text())
                         ["Visualization Manager"]["Displays"]}

    def test_odometry_does_not_cover_map(self):
        odom = self.displays["Odometry EKF"]
        self.assertEqual(odom["Keep"], 1)
        self.assertFalse(odom["Covariance"]["Value"])
        self.assertFalse(odom["Covariance"]["Position"]["Value"])
        self.assertEqual(odom["Topic"]["Value"], "/odometry/filtered")

    def test_other_displays_kept(self):
        d = self.displays
        self.assertEqual(d["Bản đồ SLAM"]["Topic"]["Value"], "/map")
        self.assertEqual(d["LiDAR"]["Topic"]["Value"], "/scan")
        self.assertEqual(d["Global costmap"]["Topic"]["Value"], "/global_costmap/costmap")
        self.assertEqual(d["Local costmap"]["Topic"]["Value"], "/local_costmap/costmap")
        self.assertEqual(d["Hạt AMCL"]["Topic"]["Value"], "/particle_cloud")


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
