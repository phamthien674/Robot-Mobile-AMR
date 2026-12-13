#!/usr/bin/env python3
"""gui/process_tree.kill_tree: a force-stopped launcher must not leave orphan nodes.
Uses real throwaway processes (sh + sleep); touches no ROS, serial or hardware."""
import os
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "gui"))
from process_tree import descendants, kill_pids, kill_tree, stop_tree  # noqa: E402


def alive(pid):
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def launcher():
    # Parent shell ("ros2 launch") with two long-running children ("nodes").
    p = subprocess.Popen(["sh", "-c", "sleep 300 & sleep 300 & wait"])
    for _ in range(50):
        kids = descendants(p.pid)
        if len(kids) == 2:
            return p, kids
        time.sleep(0.05)
    raise AssertionError("children did not start")


class KillTree(unittest.TestCase):
    def test_parent_only_kill_leaves_orphans(self):
        # The pre-fix behaviour (QProcess.kill on the launcher only).
        p, kids = launcher()
        try:
            p.kill(); p.wait()
            time.sleep(0.1)
            self.assertTrue(all(alive(k) for k in kids), "expected orphans with parent-only kill")
        finally:
            for k in kids:
                try:
                    os.kill(k, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_kill_tree_removes_children(self):
        p, kids = launcher()
        kill_tree(p.pid)
        p.wait(timeout=5)
        time.sleep(0.1)
        self.assertFalse(any(alive(k) for k in kids))

    def test_stop_tree_reaps_nodes_after_launcher_exits(self):
        # 2026-12-07: the launcher stopped on terminate but its node kept running
        # (re-parented to init) and held the session lock. stop_tree must still reap it.
        p, kids = launcher()

        class FakeQProcess:
            def processId(self):
                return p.pid

            def terminate(self):
                p.kill()  # launcher dies at once, children survive

            def waitForFinished(self, _ms):
                p.wait(timeout=5)
                return True

        try:
            stop_tree(FakeQProcess())
            time.sleep(0.1)
            self.assertFalse(any(alive(k) for k in kids))
        finally:
            kill_pids(kids)

    def test_no_pid_and_vanished_pid(self):
        kill_tree(0)
        kill_tree(None)
        sent = []
        def gone(pid, sig):
            sent.append(pid)
            raise ProcessLookupError
        kill_tree(999999999, kill=gone)
        self.assertEqual(sent, [999999999])


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
