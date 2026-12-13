"""The single 2D RViz window of the dashboard (monitoring, SLAM, AMCL and Nav2).

The fixed frame follows the mode: `odom` while only monitoring, `map` while SLAM or AMCL
publishes map->odom (AMCL accepts "2D Pose Estimate" only in the map frame). Changing the
frame restarts rviz2 with `-f <frame>`. A window the user closed is not reopened until the
frame changes or reopen() is called. When the launch file shows its own viewer
(rviz_view 2d/3d), the dashboard only asks for the map-frame window (hide() otherwise).
"""
from pathlib import Path

from PyQt6.QtCore import QProcess, QTimer

from process_tree import kill_tree


def default_config():
    from ament_index_python.packages import get_package_share_directory
    return Path(get_package_share_directory("robot_bringup")) / "config" / "slam_nav_2d.rviz"


class RvizWindow:
    STOP_GRACE_MS = 3000

    def __init__(self, parent=None, *, config=None, process=None, later=QTimer.singleShot):
        self.config = Path(config) if config else default_config()
        self.process = process if process is not None else QProcess(parent)
        self.process.finished.connect(self.finished)
        self.later = later
        self.frame = None        # frame of the window that is running now
        self.wanted = None       # frame the dashboard asks for
        self.dismissed = False   # user closed the window (or rviz2 exited by itself)
        self.stopping = False
        self.closing = False

    def running(self):
        return self.process.state() != QProcess.ProcessState.NotRunning

    def show(self, frame):
        if frame != self.wanted:
            self.wanted, self.dismissed = frame, False
        if self.dismissed or self.closing:
            return
        if not self.running():
            self.start()
        elif self.frame != frame and not self.stopping:
            self.stop()

    def hide(self):
        """No window wanted (launch file already shows its own viewer)."""
        self.wanted, self.dismissed = None, False
        if self.running() and not self.stopping:
            self.stop()

    def reopen(self):
        self.dismissed = False
        if self.wanted and not self.running() and not self.closing:
            self.start()

    def start(self):
        self.frame = self.wanted
        self.process.start("rviz2", ["-d", str(self.config), "-f", self.wanted])

    def stop(self):
        self.stopping = True
        pid = self.process.processId()
        self.process.terminate()
        self.later(self.STOP_GRACE_MS, lambda: self.force(pid))

    def force(self, pid):
        if pid and self.running() and self.process.processId() == pid:
            kill_tree(pid)

    def finished(self, *_):
        restart, self.stopping, self.frame = self.stopping, False, None
        if self.closing:
            return
        if restart and self.wanted:
            self.start()
        elif not restart:
            self.dismissed = True

    def close(self):
        self.closing = True
        if self.running():
            self.process.terminate()
            if not self.process.waitForFinished(self.STOP_GRACE_MS):
                kill_tree(self.process.processId())
