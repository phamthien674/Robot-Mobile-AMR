import os
import time
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from nav_msgs.msg import OccupancyGrid, Odometry
from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtWidgets import QFileDialog, QGroupBox, QLabel, QPushButton, QVBoxLayout
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformListener

from process_tree import kill_tree, stop_tree, terminate_tree


class MapPanel(QGroupBox):
    def __init__(self, node, stop_robot, *, monitor_only=False):
        super().__init__("Bản đồ SLAM")
        self.stop_robot = stop_robot
        self.monitor_only = monitor_only
        self.scan = None
        self.scan_at = self.odom_at = float("-inf")
        self.has_map = False
        self.saved_base = None
        self.tf = Buffer()
        self.listener = TransformListener(self.tf, node)
        node.create_subscription(LaserScan, "/scan", self.on_scan, qos_profile_sensor_data)
        node.create_subscription(Odometry, "/odometry/filtered", self.on_odom, qos_profile_sensor_data)
        node.create_subscription(OccupancyGrid, "/map", self.on_map,
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        node.create_subscription(Odometry, "/wheel/odometry", self.on_wheel, qos_profile_sensor_data)
        self.wheel_at = float("-inf")

        self.slam = QProcess(self)
        self.saver = QProcess(self)
        for process in (self.slam, self.saver):
            process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
            process.readyReadStandardOutput.connect(lambda p=process: self.read_output(p))
            process.errorOccurred.connect(lambda _, p=process: self.status.setText(p.errorString()))
        self.slam.finished.connect(self.slam_finished)
        self.saver.finished.connect(self.save_finished)
        box = QVBoxLayout(self)
        self.status = QLabel("Chờ scan và odometry đã hiệu chuẩn")
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        self.start_button = QPushButton("Bắt đầu SLAM")
        self.stop_button = QPushButton("Dừng SLAM")
        self.save_button = QPushButton("Lưu bản đồ")
        for button, action in ((self.start_button, self.start_slam),
                               (self.stop_button, self.stop_slam), (self.save_button, self.save_map)):
            box.addWidget(button)
            button.clicked.connect(action)
        self.refresh()

    @staticmethod
    def running(process):
        return process.state() != QProcess.ProcessState.NotRunning

    def on_scan(self, msg):
        self.scan = msg.header.frame_id
        self.scan_at = time.monotonic()

    def on_odom(self, _msg):
        self.odom_at = time.monotonic()

    def on_wheel(self, _msg):
        self.wheel_at = time.monotonic()

    def on_map(self, msg):
        size = msg.info.width * msg.info.height
        if not self.running(self.slam) or msg.header.frame_id != "map" or not size or len(msg.data) != size:
            return
        if not self.has_map:
            self.status.setText("Đang lập bản đồ")
        self.has_map = True

    def ready(self):
        now = time.monotonic()
        # Always a bool: Qt setEnabled() rejects None (no scan yet) and would abort the refresh.
        return bool(self.scan and now - min(self.scan_at, self.odom_at, self.wheel_at) < 1
                    and self.tf.can_transform("odom", self.scan, Time()))

    def refresh(self):
        running = self.running(self.slam)
        # Mapping never commands the motors, so it is allowed while monitoring (robot pushed by hand).
        self.start_button.setEnabled(bool(self.ready()) and not running)
        self.stop_button.setEnabled(running)
        self.save_button.setEnabled(running and self.has_map and not self.running(self.saver))

    def read_output(self, process):
        output = bytes(process.readAllStandardOutput()).decode(errors="replace")
        if output:
            print(output, end="")

    def start_slam(self):
        if not self.ready() or self.running(self.slam):
            return
        self.stop_robot()
        self.has_map = False
        params = Path(get_package_share_directory("robot_bringup")) / "config" / "slam.yaml"
        self.status.setText("Đang chờ bản đồ đầu tiên từ SLAM")
        self.slam.start("ros2", ["launch", "slam_toolbox", "online_async_launch.py",
                                f"slam_params_file:={params}", "use_sim_time:=false"])

    def stop_slam(self):
        self.stop_robot()
        if self.running(self.slam):
            pid = self.slam.processId()
            terminate_tree(self.slam)
            QTimer.singleShot(4000, lambda: self.kill_slam(pid))

    def kill_slam(self, pid):
        if pid and self.slam.processId() == pid:
            kill_tree(pid)

    def slam_finished(self, code, _status):
        self.has_map = False
        self.status.setText("SLAM đã dừng" if code == 0 else f"SLAM đã thoát ({code})")

    def save_map(self):
        self.stop_robot()
        maps = Path.home() / "maps"
        maps.mkdir(exist_ok=True)
        name, _ = QFileDialog.getSaveFileName(self, "Lưu bản đồ", str(maps / "map.yaml"), "YAML (*.yaml)")
        if not name:
            return
        base = Path(name)
        if base.suffix.lower() in (".yaml", ".pgm"):
            base = base.with_suffix("")
        outputs = [Path(f"{base}.{ext}") for ext in ("yaml", "pgm")]
        if any(path.exists() for path in outputs):
            self.status.setText("Tên bản đồ đã tồn tại. Hãy chọn tên mới.")
            return
        self.saved_base = base
        self.status.setText("Đang lưu bản đồ")
        self.saver.start("ros2", ["run", "nav2_map_server", "map_saver_cli", "-f",
                                 os.fspath(base), "--fmt", "pgm", "--ros-args",
                                 "-p", "save_map_timeout:=5.0"])

    def save_finished(self, code, _status):
        if code == 0 and all(Path(f"{self.saved_base}.{ext}").is_file() for ext in ("yaml", "pgm")):
            self.status.setText(f"Đã lưu {self.saved_base}.yaml và .pgm")
        else:
            self.status.setText("Lưu bản đồ thất bại. Xem log trong terminal.")

    def close_processes(self):
        for process in (self.saver, self.slam):
            if self.running(process):
                stop_tree(process)
