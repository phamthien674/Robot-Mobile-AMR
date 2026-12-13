#!/usr/bin/env python3
"""Offline tests for robot_bringup slam.launch.py and navigation.launch.py (no devices, no processes)."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from launch import LaunchContext
from launch.utilities import perform_substitutions
from launch.actions import IncludeLaunchDescription, OpaqueFunction

ROOT = Path(__file__).resolve().parents[3]
LAUNCH = ROOT / "src/robot_bringup/launch"
sys.path.insert(0, str(ROOT / "gui"))


def load(name):
    spec = importlib.util.spec_from_file_location(name, LAUNCH / f"{name}.launch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SlamLaunch(unittest.TestCase):
    def test_includes_online_async_with_project_params(self):
        entities = load("slam").generate_launch_description().entities
        include = next(e for e in entities if isinstance(e, IncludeLaunchDescription))
        context = LaunchContext()
        include.launch_description_source.get_launch_description(context)  # resolves the path
        source = include.launch_description_source.location
        self.assertTrue(source.endswith("slam_toolbox/launch/online_async_launch.py"))
        arguments = {}
        for key, value in include.launch_arguments:
            key = key if isinstance(key, str) else perform_substitutions(context, list(key))
            value = value if isinstance(value, str) else perform_substitutions(
                context, list(value) if isinstance(value, (list, tuple)) else [value])
            arguments[key] = value
        self.assertTrue(str(arguments["slam_params_file"]).endswith("config/slam.yaml"))
        self.assertEqual(arguments["use_sim_time"], "false")


class NavigationLaunch(unittest.TestCase):
    def setUp(self):
        self.module = load("navigation")
        # Use the source tree's nav_config (the installed copy is identical after build).
        self.module.get_package_prefix = lambda _pkg: str(ROOT / "_unused_prefix")

    def test_parameters_follow_robot_yaml(self):
        config = self.module.nav2_parameters(ROOT / "src/robot_bringup/config/robot.yaml")
        local = config["local_costmap"]["local_costmap"]["ros__parameters"]
        self.assertEqual(json.loads(local["footprint"])[0], [0.235, 0.131])
        self.assertEqual(local["robot_base_frame"], "base_link")
        self.assertEqual(config["bt_navigator"]["ros__parameters"]["odom_topic"], "/odometry/filtered")
        self.assertEqual(config["amcl"]["ros__parameters"]["scan_topic"], "/scan")
        self.assertLessEqual(config["velocity_smoother"]["ros__parameters"]["max_velocity"][0], .20)

    def execute(self, map_path):
        description = self.module.generate_launch_description()
        context = LaunchContext()
        context.launch_configurations["map"] = str(map_path)
        for entity in description.entities:
            if not isinstance(entity, OpaqueFunction):
                entity.visit(context)
        opaque = next(e for e in description.entities if isinstance(e, OpaqueFunction))
        return opaque.execute(context)

    def test_actions_include_localization_and_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            map_file = Path(directory) / "demo.yaml"
            map_file.write_text("image: demo.pgm\nresolution: 0.05\norigin: [0, 0, 0]\n")
            actions = self.execute(map_file)
            includes = [a for a in actions if isinstance(a, IncludeLaunchDescription)]
            context = LaunchContext()
            for include in includes:
                include.launch_description_source.get_launch_description(context)
            sources = [a.launch_description_source.location for a in includes]
            self.assertTrue(sources[0].endswith("localization_launch.py"))
            self.assertTrue(sources[1].endswith("navigation_launch.py"))
            arguments = dict(includes[0].launch_arguments)
            self.assertEqual(arguments["map"], str(map_file))
            params = yaml.safe_load(Path(arguments["params_file"]).read_text())
            self.assertIn("footprint", params["global_costmap"]["global_costmap"]["ros__parameters"])
            self.assertNotIn("navigation_enabled", (LAUNCH / "navigation.launch.py").read_text().split('"""', 2)[2])

    def test_missing_map_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Không thấy bản đồ"):
            self.execute("/nonexistent/map.yaml")

class AmclParameters(unittest.TestCase):
    def setUp(self):
        import nav_config
        self.nav_config = nav_config
        self.defaults = yaml.safe_load(
            (Path("/opt/ros/humble/share/nav2_bringup/params/nav2_params.yaml")).read_text())

    def build(self, robot):
        return self.nav_config.parameters(self.defaults, robot)[0]["amcl"]["ros__parameters"]

    def test_robot_specific_values_replace_nav2_defaults(self):
        robot = yaml.safe_load((ROOT / "src/robot_bringup/config/robot.yaml").read_text())
        amcl = self.build(robot)
        self.assertEqual((amcl["laser_min_range"], amcl["laser_max_range"]), (0.12, 8.0))
        self.assertGreater(amcl["alpha1"], amcl["alpha3"])  # rotation noisier than translation
        self.assertEqual(amcl["robot_model_type"], "nav2_amcl::DifferentialMotionModel")
        self.assertEqual(amcl["base_frame_id"], "base_link")
        self.assertLessEqual(amcl["update_min_d"], 0.10)
        self.assertGreater(amcl["recovery_alpha_fast"], 0)
        self.assertFalse(amcl["set_initial_pose"])

    def test_overrides_are_validated(self):
        robot = {"footprint_m": [0.235, 0.1, 0.131, 0.131]}
        self.assertEqual(self.build(dict(robot, amcl={"alpha1": 0.5}))["alpha1"], 0.5)
        self.assertEqual(self.build(dict(robot, amcl={"max_particles": 3000}))["max_particles"], 3000)
        for bad in ({"unknown": 1}, {"alpha1": -1}, {"alpha1": "x"}, {"alpha1": float("nan")},
                    {"laser_min_range": 9.0}, {"min_particles": 5000}):
            with self.assertRaises(ValueError, msg=bad):
                self.build(dict(robot, amcl=bad))


if __name__ == "__main__":
    unittest.main(verbosity=2)
