#!/usr/bin/env python3
"""monitor_launcher.release_stale_holders: an orphan viewer holding session.lock is stopped,
anything else (bridge, dashboard, build) is left alone. Throwaway processes only."""
import fcntl
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import monitor_launcher as ml  # noqa: E402


def holder(lock, comm):
    # Child holds an flock on `lock` with a chosen comm name (exec -a does not change comm,
    # so set it through prctl via python).
    code = (f"import fcntl,ctypes,time;f=open({str(lock)!r},'a');fcntl.flock(f,fcntl.LOCK_EX);"
            f"ctypes.CDLL(None).prctl(15,{comm!r}.encode(),0,0,0);time.sleep(60)")
    p = subprocess.Popen([sys.executable, "-c", code])
    for _ in range(50):
        if p.pid in ml.lock_holders(lock):
            return p
        time.sleep(.05)
    raise AssertionError("holder did not start")


class LockCleanup(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.lock = Path(self.dir.name) / "session.lock"
        self.lock.touch()

    def tearDown(self):
        self.dir.cleanup()

    def test_orphan_rviz_is_released(self):
        p = holder(self.lock, "rviz2")
        try:
            self.assertTrue(ml.release_stale_holders(self.lock, wait=3))
            p.wait(timeout=3)
            with self.lock.open("a") as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            p.kill()

    def test_bridge_is_not_touched(self):
        p = holder(self.lock, "usb_bridge")
        try:
            self.assertFalse(ml.release_stale_holders(self.lock, wait=1))
            self.assertIsNone(p.poll())
        finally:
            p.kill(); p.wait()

    def test_mixed_holders_are_not_touched(self):
        a, b = holder(self.lock.parent / "x", "rviz2"), None
        a.kill(); a.wait()
        a = holder(self.lock, "rviz2")
        try:
            b = subprocess.Popen([sys.executable, "-c",
                                  f"import ctypes,time;f=open({str(self.lock)!r},'a');"
                                  "ctypes.CDLL(None).prctl(15,b'python3',0,0,0);time.sleep(60)"])
            for _ in range(50):
                if b.pid in ml.lock_holders(self.lock):
                    break
                time.sleep(.05)
            self.assertFalse(ml.release_stale_holders(self.lock, wait=1))
            self.assertIsNone(a.poll())
        finally:
            for p in (a, b):
                if p:
                    p.kill(); p.wait()


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=2))
