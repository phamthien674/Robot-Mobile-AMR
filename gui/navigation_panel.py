import errno
import platform
import shutil
import tempfile
import time
from pathlib import Path
from threading import Thread

import yaml
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseWithCovarianceStamped
from PyQt6.QtCore import QProcess, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QComboBox, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout
from rclpy.time import Time
from std_msgs.msg import Bool
from urllib.parse import urlencode
from std_srvs.srv import Empty

from editor_server import Maps, make_server
from nav_config import footprint_data, parameters
from process_tree import stop_tree, terminate_tree


class NavigationPanel(QGroupBox):
    map_saved = pyqtSignal(str)

    def __init__(self, node, mapper, stop_robot, telemetry, *, monitor_only=False):
        super().__init__("Chỉnh bản đồ và Navigation")
        self.mapper, self.stop_robot, self.telemetry = mapper, stop_robot, telemetry
        self.monitor_only = monitor_only
        self.allow = node.create_publisher(Bool, "/robot/navigation_enabled", 1)
        self.initial_pose = node.create_publisher(PoseWithCovarianceStamped, "/initialpose", 1)
        self.node = node
        node.create_subscription(PoseWithCovarianceStamped, "/amcl_pose", self.on_pose, 5)
        self.pose_at = float("-inf")
        self.last_nomotion = 0.
        self.nomotion = node.create_client(Empty, "/request_nomotion_update")
        self.nomotion_request = None
        self.pending = None
        self.stopping_all = False
        self.server = None
        self.editor_url = None
        self.next_heartbeat = 0.
        share = Path(get_package_share_directory("robot_bringup"))
        default = share / "config" / "robot.yaml"
        calibration = Path(node.declare_parameter("calibration_file", str(default)).value)
        self.robot = yaml.safe_load(calibration.read_text())
        _, radius = footprint_data(self.robot.get("footprint_m"))
        self.maps = Maps(Path.home() / "maps", dict(
            inscribed_radius=radius, inflation_radius=float(self.robot.get("inflation_radius", .30)),
            cost_scaling_factor=float(self.robot.get("cost_scaling_factor", 10.))))
        self.assets = share / "map_editor"
        self.temp = tempfile.TemporaryDirectory(prefix="doan-nav-")
        self.processes = {}
        for name in ("AMCL", "Nav2"):
            process = QProcess(self)
            process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
            process.readyReadStandardOutput.connect(lambda p=process: self.output(p))
            process.finished.connect(lambda code, _, label=name: self.finished(label, code))
            process.errorOccurred.connect(lambda _, p=process: self.status.setText(p.errorString()))
            self.processes[name] = process

        box = QVBoxLayout(self)
        row = QHBoxLayout()
        box.addLayout(row)
        self.choice = QComboBox()
        row.addWidget(self.choice, 1)
        self.add_button(row, "Tải lại", self.reload)
        self.add_button(row, "Mở Map Editor", self.open_editor)
        self.copy_editor_button = self.add_button(row, "Sao chép liên kết", self.copy_editor_url)
        self.copy_editor_button.setEnabled(False)
        self.editor_status = QLabel()
        self.editor_status.setWordWrap(True)
        self.editor_status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.editor_status.hide()
        box.addWidget(self.editor_status)
        row = QHBoxLayout()
        box.addLayout(row)
        self.amcl = self.add_button(row, "Bật AMCL", self.start_amcl)
        # RViz in the map frame draws nothing, not even the map, until AMCL has a pose and
        # publishes map->odom (2026-12-08: "bật AMCL thì RViz không có map"). The user puts
        # the robot back where SLAM started (the map origin) and says so with this button;
        # it is the same /initialpose as RViz "2D Pose Estimate", sent only on a click.
        self.origin = self.add_button(row, "Đặt xe tại điểm xuất phát SLAM", self.pose_at_origin)
        self.origin.setEnabled(False)
        # Monitoring: Nav2 only plans and shows paths; no lease is ever granted, the bridge keeps motion locked.
        self.nav = self.add_button(row, "Bật Nav2 (chạy thử, không lái)" if monitor_only else "Bật Nav2",
                                   self.start_nav)
        self.add_button(row, "Dừng Navigation", self.stop_all)
        self.status = QLabel("Chọn bản đồ trong ~/maps")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.addWidget(self.status)
        self.nav_hint = QLabel()
        self.nav_hint.setWordWrap(True)
        self.nav_hint.setStyleSheet("color: #805700; font-weight: bold;")
        box.addWidget(self.nav_hint)
        self.map_saved.connect(self.choose_saved)
        self.reload()

    @staticmethod
    def add_button(layout, label, action):
        button = QPushButton(label)
        button.clicked.connect(action)
        layout.addWidget(button)
        return button

    @staticmethod
    def output(process):
        text = bytes(process.readAllStandardOutput()).decode(errors="replace")
        if text:
            print(text, end="")

    def running(self, name):
        return self.mapper.running(self.processes[name])

    def reload(self):
        selected = self.choice.currentText()
        self.choice.clear()
        self.choice.addItems(self.maps.list())
        if selected:
            self.choice.setCurrentText(selected)

    def open_editor(self):
        self.editor_status.show()
        try:
            if self.server is None:
                self.server = make_server(self.maps, self.assets, self.map_saved.emit)
        except OSError as error:
            message = "Cổng 8765 đang được dùng" if error.errno == errno.EADDRINUSE else str(error)
            self.editor_status.setText(f"Không thể khởi động Map Editor: {message}")
            return

        selected = self.choice.currentText()
        self.editor_url = "http://127.0.0.1:8765/"
        if selected:
            self.editor_url += "?" + urlencode({"map": selected})
        self.copy_editor_button.setEnabled(True)
        if self.open_editor_browser(self.editor_url):
            self.editor_status.setText(f"Map Editor: {self.editor_url}")
        else:
            self.editor_status.setText(
                f"Không mở được trình duyệt tự động. Sao chép và mở: {self.editor_url}"
            )

    @staticmethod
    def open_editor_browser(url):
        if "microsoft" in platform.release().lower():
            explorer = shutil.which("explorer.exe")
            if explorer is None:
                default = Path("/mnt/c/Windows/explorer.exe")
                explorer = str(default) if default.is_file() else None
            if explorer is not None:
                started, _ = QProcess.startDetached(explorer, [url])
                if started:
                    return True
        return QDesktopServices.openUrl(QUrl(url))

    def copy_editor_url(self):
        if self.editor_url:
            QApplication.clipboard().setText(self.editor_url)
            self.editor_status.setText(f"Đã sao chép: {self.editor_url}")

    def choose_saved(self, filename):
        name = str(Path(filename).relative_to(self.maps.root))
        if self.running("AMCL") or self.running("Nav2"):
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Bản đồ mới")
            dialog.setText("Dừng robot và nạp bản đồ mới?")
            dialog.addButton("Chỉ lưu", QMessageBox.ButtonRole.RejectRole)
            switch = dialog.addButton("Dừng và nạp bản đồ mới", QMessageBox.ButtonRole.AcceptRole)
            dialog.exec()
            if dialog.clickedButton() != switch:
                return
            self.pending = name
            self.stop_all(clear_pending=False)
            return
        self.reload()
        self.choice.setCurrentText(name)

    def ready(self):
        return bool(self.running("AMCL") and self.mapper.ready()
                    and time.monotonic() - self.pose_at < 2
                    and self.mapper.tf.can_transform("map", "base_link", Time()))

    def pose_at_origin(self):
        if not self.running("AMCL"):
            return
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = "map"
        msg.pose.pose.orientation.w = 1.0
        # Same spread as RViz "2D Pose Estimate": 0.5 m, ~15 deg.
        msg.pose.covariance[0] = msg.pose.covariance[7] = 0.25
        msg.pose.covariance[35] = 0.0685
        self.initial_pose.publish(msg)
        self.status.setText("Đã đặt xe tại điểm xuất phát SLAM (0, 0, 0°) · "
                            "chỉnh lại bằng 2D Pose Estimate nếu xe không đứng đúng chỗ đó")

    def nav_blocker(self, now, calibrated):
        """Why "Bật Nav2" is greyed out (2026-12-08: it stayed disabled with no message)."""
        if not self.running("AMCL") or self.running("Nav2"):
            return ""
        if not self.mapper.ready():
            return "Bật Nav2 bị khóa: chưa có LiDAR hoặc odometry mới"
        if now - self.pose_at >= 2:
            return ("Bật Nav2 bị khóa: chưa có vị trí AMCL · bấm \"Đặt xe tại điểm xuất phát SLAM\" "
                    "hoặc dùng 2D Pose Estimate trong RViz")
        if not self.mapper.tf.can_transform("map", "base_link", Time()):
            return "Bật Nav2 bị khóa: chưa có TF map → base_link từ AMCL"
        if not calibrated:
            # self.telemetry is the robot panel's navigation_ready(): ESP32 fresh AND ARM ROS.
            return "Bật Nav2 bị khóa: bấm ARM ROS trước (Nav2 chỉ chạy khi xe ở chế độ ARM ROS)"
        if self.robot.get("footprint_m") is None:
            return "Bật Nav2 bị khóa: thiếu footprint_m trong robot.yaml"
        return ""

    def on_pose(self, _pose):
        if self.running("AMCL"):
            self.pose_at = time.monotonic()

    def refresh(self):
        now = time.monotonic()
        if self.pending and not self.running("AMCL") and not self.running("Nav2"):
            name, self.pending = self.pending, None
            self.reload()
            self.choice.setCurrentText(name)
            self.start_amcl()
        calibrated = bool(self.telemetry()) or self.monitor_only
        if (self.running("AMCL") and self.mapper.ready() and now - self.last_nomotion >= .7
                and self.nomotion.service_is_ready()
                and (self.nomotion_request is None or self.nomotion_request.done()
                     or now - self.last_nomotion > 2.)):
            # A request left pending when AMCL was stopped never completes; without the
            # 2 s give-up the next AMCL never got another no-motion update, /amcl_pose went
            # quiet and Nav2 stayed locked on "chưa có vị trí AMCL" (2026-12-08).
            self.nomotion_request = self.nomotion.call_async(Empty.Request())
            self.last_nomotion = now
        allowed = bool(self.ready() and calibrated)
        self.amcl.setEnabled(bool(self.choice.currentText()) and self.mapper.ready()
                             and not self.running("AMCL") and not self.mapper.running(self.mapper.slam))
        self.nav.setEnabled(allowed and not self.running("Nav2") and self.robot.get("footprint_m") is not None)
        self.choice.setEnabled(not self.running("AMCL") and not self.running("Nav2"))
        self.origin.setEnabled(self.running("AMCL"))
        hint = self.nav_blocker(now, calibrated)
        if self.nav_hint.text() != hint:
            self.nav_hint.setText(hint)
        if self.running("AMCL") or self.running("Nav2"):
            self.mapper.start_button.setEnabled(False)
        if self.running("Nav2") and self.stopping_all:
            return
        if self.running("Nav2") and not allowed:
            self.stopping_all = True
            self.stop_nav()
            self.status.setText("Đã dừng Nav2 vì mất dữ liệu định vị hoặc ESP32")
        elif self.running("Nav2") and now >= self.next_heartbeat and not self.monitor_only:
            self.allow.publish(Bool(data=True))
            self.next_heartbeat = now + .1

    def start_amcl(self):
        if (not self.mapper.ready() or self.running("AMCL") or self.running("Nav2")
                or self.mapper.running(self.mapper.slam)):
            return
        self.stop_robot()
        try:
            name = self.choice.currentText()
            _, resolution, _ = self.maps.load(name)
            map_path = self.maps.inside(self.maps.root / name)
            nav_share = Path(get_package_share_directory("nav2_bringup"))
            defaults = yaml.safe_load((nav_share / "params" / "nav2_params.yaml").read_text())
            cooked, _, _ = parameters(defaults, self.robot)
            self.params = Path(self.temp.name) / "nav2.yaml"
            self.params.write_text(yaml.safe_dump(cooked))
        except Exception as error:
            self.status.setText(f"Không thể bật AMCL: {error}")
            return
        self.pose_at = float("-inf")
        self.nomotion_request = None  # a request to the previous AMCL may never complete
        self.stopping_all = False
        self.processes["AMCL"].start("ros2", [
            "launch", "nav2_bringup", "localization_launch.py", f"map:={map_path}",
            f"params_file:={self.params}", "use_sim_time:=false", "use_composition:=False",
        ])
        self.status.setText(f"AMCL · {name} · {resolution:.3f} m/ô · Đặt pose trong RViz")

    def start_nav(self):
        if (not self.ready() or not (self.monitor_only or self.telemetry())
                or self.robot.get("footprint_m") is None):
            return
        self.stop_robot()
        if self.monitor_only:
            self.allow.publish(Bool(data=False))
        self.processes["Nav2"].start("ros2", [
            # Single /cmd_vel publisher: see robot_bringup/launch/single_cmd_vel_navigation_launch.py.
            "launch", "robot_bringup", "single_cmd_vel_navigation_launch.py", f"params_file:={self.params}",
            "use_sim_time:=false", "use_composition:=False",
        ])
        self.status.setText("Nav2 chạy thử · Đặt đích trong RViz để xem đường đi; động cơ bị khóa"
                            if self.monitor_only else "Đang bật Nav2 · Gửi đích từ RViz khi Nav2 active")

    def stop_nav(self):
        self.allow.publish(Bool(data=False))
        self.stop_robot()
        if self.running("Nav2"):
            terminate_tree(self.processes["Nav2"])

    def stop_all(self, clear_pending=True):
        self.stopping_all = True
        if clear_pending:
            self.pending = None
        self.stop_nav()
        if not self.running("Nav2"):
            self.end_localization()

    def end_localization(self):
        for name in ("AMCL",):
            if self.running(name):
                terminate_tree(self.processes[name])

    def finished(self, label, code):
        if label == "Nav2":
            self.allow.publish(Bool(data=False))
            self.stop_robot()
            if self.pending or self.stopping_all:
                self.end_localization()
        if label == "AMCL" and self.running("Nav2"):
            self.stop_nav()
        self.status.setText(f"{label} đã thoát ({code})")

    def close_processes(self):
        self.stop_all()
        for name in ("Nav2", "AMCL"):
            p = self.processes[name]
            if self.running(name):
                stop_tree(p)
        if self.server:
            Thread(target=self.server.shutdown, daemon=True).start()
        self.temp.cleanup()
