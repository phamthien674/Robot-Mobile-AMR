#!/usr/bin/env python3
"""RViz goes to the map frame only when that frame exists (SLAM map, or AMCL with a pose)."""
import ast
import sys
import textwrap
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = (ROOT / "gui/qt_robot_panel.py").read_text()


def load(name):
    for node in ast.walk(ast.parse(SRC)):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            ns = {"Time": lambda: 0}
            exec(textwrap.dedent("    " + ast.get_source_segment(SRC, node)), ns)
            return ns[name]
    raise AssertionError(name)


def panel(has_map, amcl, tf_ok):
    def can(*_):
        if tf_ok is None:
            raise RuntimeError("tf down")
        return tf_ok
    return types.SimpleNamespace(
        map_panel=types.SimpleNamespace(has_map=has_map, tf=types.SimpleNamespace(can_transform=can)),
        navigation=types.SimpleNamespace(running=lambda name: amcl and name == "AMCL"))


class RvizMapFrame(unittest.TestCase):
    def test_cases(self):
        f = load("rviz_map_frame")
        self.assertTrue(f(panel(True, False, False)))     # SLAM map published
        self.assertFalse(f(panel(False, False, True)))    # monitoring only
        self.assertFalse(f(panel(False, True, False)))    # AMCL waiting for a pose
        self.assertTrue(f(panel(False, True, True)))      # AMCL localized
        self.assertFalse(f(panel(False, True, None)))     # TF error -> stay in odom

    def test_update_rviz_uses_it(self):
        self.assertIn("if self.rviz_map_frame():", SRC)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
