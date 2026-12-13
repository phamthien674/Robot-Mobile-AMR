#!/usr/bin/env python3
"""snapshot()/reap(): nodes left by an exited launcher are killed; a reused pid is not."""
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "gui"))
import process_tree as pt  # noqa: E402


class Reap(unittest.TestCase):
    def test_orphan_child_is_reaped(self):
        # Parent starts a long-lived child then exits, like `ros2 launch` leaving a node.
        parent = subprocess.Popen([sys.executable, "-c",
            "import subprocess,sys,time; subprocess.Popen(['sleep','60']); time.sleep(1)"])
        time.sleep(0.3)
        snap = pt.snapshot(parent.pid)
        self.assertEqual(len(snap), 1)
        child = snap[0][0]
        parent.wait()
        self.assertIsNotNone(pt.start_time(child))  # orphaned, still alive
        self.assertEqual(pt.reap(snap), 1)
        for _ in range(50):
            if pt.start_time(child) is None or open(f"/proc/{child}/stat").read().split(")")[1].split()[0] == "Z":
                break
            time.sleep(0.05)
        else:
            self.fail("orphan not killed")

    def test_reused_pid_is_spared(self):
        me = os.getpid()
        killed = []
        n = pt.reap([(me, pt.start_time(me) + 1)], kill=lambda pid, sig: killed.append(pid))
        self.assertEqual((n, killed), (0, []))

    def test_gone_pid_is_ignored(self):
        self.assertEqual(pt.reap([(2**22 + 12345, 1)]), 0)

    def test_gui_stops_use_terminate_tree(self):
        root = Path(__file__).resolve().parents[3] / "gui"
        nav = (root / "navigation_panel.py").read_text()
        slam = (root / "map_panel.py").read_text()
        self.assertNotIn(".terminate()", nav)
        self.assertIn("terminate_tree(self.slam)", slam)
        self.assertNotIn("self.slam.terminate()", slam)


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
