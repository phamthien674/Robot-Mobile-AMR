#!/usr/bin/env python3
import json
import math
import threading
import time
from collections import deque

import rclpy
from nav_msgs.msg import Odometry
from PyQt6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QApplication, QGroupBox, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QPushButton, QVBoxLayout, QWidget, QTabWidget, QScrollArea,
    QAbstractSpinBox, QComboBox, QLineEdit, QTextEdit, QPlainTextEdit,
)
from rclpy.time import Time
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from std_msgs.msg import Bool, String
from sensor_msgs.msg import Imu

from wheel_speed import WheelSpeed
from trip_distance import TripDistance
from map_panel import MapPanel
from navigation_panel import NavigationPanel
from rviz_window import RvizWindow
from dashboard_widgets import CalibrationForm, MapOverview
from tf2_ros import TransformException


class History(QWidget):
    colors = ("#15847d", "#365fc7", "#b45309")

    def __init__(self, title, names, *, center_zero=True):
        super().__init__()
        self.title = title
        self.names = names
        self.center_zero = center_zero
        self.samples = deque(maxlen=301)
        self.setMinimumHeight(135)

    def add(self, now, values):
        self.samples.append((now, values))
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#ffffff"))
        painter.setPen(QColor("#142333"))
        painter.drawText(10, 19, self.title)
        for index, name in enumerate(self.names):
            painter.setPen(QColor(self.colors[index]))
            painter.drawText(10 + index * 78, 37, name)
        area = QRectF(10, 43, self.width() - 20, self.height() - 62)
        painter.setPen(QColor("#d5e0e9"))
        painter.drawRect(area)
        painter.drawText(10, self.height() - 4, "−15 s")
        painter.drawText(self.width() - 28, self.height() - 4, "0 s")
        now = self.samples[-1][0] if self.samples else 0
        visible = [(t, values) for t, values in self.samples if now - t <= 15]
        numbers = [v for _, values in visible for v in values if v is not None]
        if self.center_zero:
            high = max(1, max(map(abs, numbers), default=0))
            low = -high
            scale_text = f"±{high:.1f}"
        else:
            low, high = min(numbers, default=0), max(numbers, default=0)
            padding = max(1, math.ceil((high - low) * 0.05))
            low, high = low - padding, high + padding
            scale_text = f"{low} … {high}"
        painter.drawText(QRectF(10, 4, self.width() - 20, 20),
                         Qt.AlignmentFlag.AlignRight, scale_text)
        for index in range(len(self.names)):
            path = QPainterPath()
            started = False
            for t, values in visible:
                value = values[index]
                if value is None:
                    started = False
                    continue
                point = QPointF(area.right() - (now - t) * area.width() / 15,
                                area.bottom() - (value - low) * area.height() / (high - low))
                if started:
                    path.lineTo(point)
                else:
                    path.moveTo(point)
                started = True
            painter.setPen(QPen(QColor(self.colors[index]), 2))
            painter.drawPath(path)


class Panel(QMainWindow):
    arrow_commands = {
        Qt.Key.Key_Up: "f",
        Qt.Key.Key_Down: "b",
        Qt.Key.Key_Left: "l",
        Qt.Key.Key_Right: "r",
    }

    def __init__(self, app, node, *, monitor_only=False):
        super().__init__()
        self.node = node
        self.monitor_only = monitor_only
        self.command = node.create_publisher(
            String, "/robot/command", QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        )
        self.emergency = node.create_publisher(Bool, "/robot/emergency_stop", 1)
        self.safety = {}
        self.safety_at = float("-inf")
        state_qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        node.create_subscription(String, "/robot/safety_state", self.safety_update, state_qos)
        node.create_subscription(String, "/robot/telemetry", self.telemetry, qos_profile_sensor_data)
        node.create_subscription(Imu, "/imu/data", self.imu, qos_profile_sensor_data)
        node.create_subscription(Odometry, "/odometry/filtered", self.odom, qos_profile_sensor_data)
        self.speed = WheelSpeed()
        self.trip = TripDistance()
        self.trip_ready = False
        self.sample = None
        self.sample_identity = None
        self.angles = None
        self.pose = None
        self.rpm = (None, None)
        self.motion = None
        self.held_arrows = set()
        self.encoder_origin = None
        self.app = app
        self.last_command = 0.0
        self.last_sample = self.last_imu = self.last_odom = float("-inf")
        self.imu_valid_after = float("-inf")
        self.setWindowTitle("DoAn Robot · Điều khiển và cảm biến")
        self.resize(1040, 735)

        root = QWidget()
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        header = QHBoxLayout()
        page.addLayout(header)
        title = QLabel("DIFFERENTIAL AMR")
        title.setObjectName("title")
        header.addWidget(title, 1)
        self.header_trip = QLabel("Quãng đường: —")
        self.header_trip.setStyleSheet("font-size: 16px; font-weight: bold; color: #15847d;")
        header.addWidget(self.header_trip)
        emergency = QPushButton("DỪNG KHẨN")
        emergency.setObjectName("stop")
        emergency.clicked.connect(self.emergency_stop)
        header.addWidget(emergency)
        self.arm_manual = QPushButton("ARM tay")
        self.arm_ros = QPushButton("ARM ROS")
        self.disarm = QPushButton("DISARM")
        self.clear_fault = QPushButton("Xác nhận xóa lỗi")
        self.arm_manual.clicked.connect(lambda: self.send("arm_manual"))
        self.arm_ros.clicked.connect(lambda: self.send("arm_ros"))
        self.disarm.clicked.connect(lambda: self.send("disarm"))
        self.clear_fault.clicked.connect(self.confirm_clear_fault)
        for button in (self.arm_manual, self.arm_ros, self.disarm, self.clear_fault):
            button.setEnabled(False)
            header.addWidget(button)
        self.safety_label = QLabel("ESP32 chưa có phiên điều khiển")
        page.addWidget(self.safety_label)
        devices = QHBoxLayout()
        page.addLayout(devices)
        self.device_labels = {
            name: self.card(devices, name) for name in ("ESP32", "LiDAR", "IMU")
        }
        self.connection = QLabel("SLAM, AMCL và Nav2 đang tắt")
        self.connection.setWordWrap(True)
        page.addWidget(self.connection)

        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        page.addWidget(self.tabs, 1)
        controls_page = self.tab("Điều khiển")
        maps_page = self.tab("Bản đồ & Điều hướng")
        encoder_page = self.tab("Encoder & Động cơ")
        settings_page = self.tab("Thông số xe")
        self.tabs.currentChanged.connect(lambda _index: self.stop() if self.motion else None)
        columns = QHBoxLayout()
        controls_page.addLayout(columns)
        left = QVBoxLayout()
        right = QVBoxLayout()
        columns.addLayout(left, 2)
        columns.addLayout(right, 3)
        box = QGroupBox("Di chuyển")
        controls = QVBoxLayout(box)
        keyboard_hint = QLabel(
            "Chế độ giám sát · điều khiển chuyển động đã khóa" if monitor_only else
            "↑ Tiến    ↓ Lùi    ← Quay trái    → Quay phải\nGiữ phím để chạy, nhả phím để dừng.")
        keyboard_hint.setWordWrap(True)
        controls.addWidget(keyboard_hint)
        stop = QPushButton("Dừng")
        stop.setObjectName("stop")
        stop.clicked.connect(self.stop)
        controls.addWidget(stop, alignment=Qt.AlignmentFlag.AlignLeft)
        left.addWidget(box)
        wheels = QHBoxLayout()
        encoder_page.addLayout(wheels)
        self.encoder = [self.card(wheels, label) for label in ("Bánh trái · JGA25-370", "Bánh phải · JGA25-370")]
        self.encoder_summary = self.card(left, "Encoder hai bánh")
        self.reset_encoder = QPushButton("Reset encoder về 0")
        self.reset_encoder.setEnabled(False)
        self.reset_encoder.clicked.connect(self.reset_encoder_display)
        encoder_page.addWidget(self.reset_encoder)
        self.raw_imu = self.card(left, "MPU6050")
        self.orientation = self.card(left, "Madgwick")
        self.odometry = self.card(left, "Odometry EKF")
        self.trip_label = self.card(left, "Quãng đường lượt chạy · từ encoder")
        trip_reset = QPushButton("Đặt lại quãng đường")
        trip_reset.clicked.connect(self.trip.reset)
        left.addWidget(trip_reset)
        help_button = QPushButton("Hiệu chuẩn encoder")
        help_button.clicked.connect(self.calibration)
        encoder_page.addWidget(help_button)
        self.map_panel = MapPanel(node, self.stop, monitor_only=monitor_only)
        maps_page.addWidget(self.map_panel)
        self.navigation = NavigationPanel(
            node, self.map_panel, self.stop, self.navigation_ready, monitor_only=monitor_only)
        maps_page.addWidget(self.navigation)
        self.map_panel.node = node
        self.map_panel.transform_error = TransformException
        self.map_panel.map_visible = lambda: (
            self.map_panel.has_map or self.navigation.running("AMCL")
        )
        # One 2D RViz for monitoring, SLAM and Nav when the launch file shows no viewer.
        self.manage_rviz = bool(node.declare_parameter("manage_rviz", False).value)
        self.rviz = RvizWindow(self)
        rviz_button = QPushButton("Mở lại RViz 2D")
        rviz_button.clicked.connect(self.rviz.reopen)
        maps_page.addWidget(rviz_button)
        self.map_overview = MapOverview(node, self.map_panel)
        maps_page.addWidget(self.map_overview, 1)
        settings_page.addWidget(CalibrationForm(self.navigation.robot))
        settings_page.addStretch()
        left.addStretch()

        self.history = [
            History("Tốc độ bánh (RPM)", ("Trái", "Phải")),
            History("Gia tốc (g)", ("X", "Y", "Z")),
            History("Vận tốc góc (°/s)", ("X", "Y", "Z")),
        ]
        self.encoder_charts = [
            History("Số đếm encoder", ("Bánh trái", "Bánh phải"), center_zero=False)
            for _ in range(2)
        ]
        right.addWidget(self.encoder_charts[0], 1)
        encoder_page.addWidget(self.encoder_charts[1], 1)
        encoder_page.addWidget(self.history[0], 1)
        for chart in self.history[1:]:
            right.addWidget(chart, 1)
        app.applicationStateChanged.connect(self.application_state)
        app.installEventFilter(self)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.update_device_states(time.monotonic(), False)
        self.timer.start(50)
        # A held direction is re-sent every 20 ms from a worker thread, so Qt redraws
        # cannot stretch the gap. Each command carries a reference that the bridge
        # only accepts while its worst-case age (ESP32 tick lag up to 40 ms + USB
        # sync RTT ~20-30 ms + GUI gap) stays under 120 ms; a 40-70 ms GUI gap was
        # too slow and the ESP32 tripped WATCHDOG. The GUI thread still owns every
        # stop decision and refreshes gui_alive; the worker stops sending if the GUI
        # thread stalls for 100 ms, so a frozen window still lets the robot stop.
        self.gui_alive = time.monotonic()
        self.motion_lock = threading.RLock()
        self.motion_timer = QTimer(self)
        self.motion_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.motion_timer.timeout.connect(self.repeat_motion)
        self.motion_timer.start(20)
        self.motion_running = True
        self.motion_worker = threading.Thread(target=self.motion_loop, daemon=True)
        self.motion_worker.start()

    def tab(self, title):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        widget = QWidget()
        layout = QVBoxLayout(widget)
        scroll.setWidget(widget)
        self.tabs.addTab(scroll, title)
        return layout

    @staticmethod
    def card(layout, title):
        group = QGroupBox(title)
        content = QVBoxLayout(group)
        label = QLabel("—")
        label.setWordWrap(True)
        content.addWidget(label)
        layout.addWidget(group)
        return label

    def calibration(self):
        self.stop()
        QMessageBox.information(
            self, "Hiệu chuẩn encoder",
            "Ngắt nguồn động lực, giữ ESP32 hoạt động và kê bánh lên. "
            "Ghi số đếm lúc đầu, quay tay đúng 3 vòng theo chiều tiến, rồi ghi số đếm cuối. "
            "Chia trị tuyệt đối của chênh lệch cho 3 và nhập vào left_counts/right_counts. "
            "Đặt left_sign/right_sign theo dấu chênh lệch. "
            "Dùng tệp cấu hình của launch và khởi động lại sau khi lưu.",
        )

    def telemetry(self, msg):
        try:
            data = json.loads(msg.data)
            raw = data["imu"]
            if raw is not None and (not isinstance(raw, list) or len(raw) != 6):
                return
            identity = (data["boot"], data["session"])
            if identity != self.sample_identity:
                self.sample_identity = identity
                self.speed.clear()
                self.trip.interrupt()
                self.encoder_origin = None
                self.held_arrows.clear()
                self.motion = None
            self.rpm = self.speed.update(
                data["us"], data["left"], data["right"],
                data.get("wheel_counts", (0, 0)), data.get("wheel_signs", (1, 1)),
            )
        except (ValueError, KeyError, TypeError):
            return
        now = time.monotonic()
        if raw is None or not self.fresh(now):
            self.imu_valid_after = now
        if not self.fresh(now):
            self.trip.interrupt()
            self.encoder_origin = None
            if self.motion:
                self.stop()
        self.trip_ready = self.trip.update(data)
        self.sample = data
        self.last_sample = now

    def reset_encoder_display(self):
        now = time.monotonic()
        if not self.fresh(now):
            return
        self.encoder_origin = (self.sample["left"], self.sample["right"])
        for chart in self.encoder_charts:
            chart.samples.clear()
        self.display_encoders(now, True)

    def display_encoders(self, now, fresh):
        self.reset_encoder.setEnabled(fresh)
        counts = (self.sample["left"], self.sample["right"]) if fresh else (None, None)
        if fresh and self.encoder_origin is not None:
            counts = tuple((value - zero + 2**31) % 2**32 - 2**31
                           for value, zero in zip(counts, self.encoder_origin))
        self.encoder_summary.setText(
            f"Trái: {counts[0]} đếm   |   Phải: {counts[1]} đếm"
            if fresh else "Trái: —   |   Phải: — · Đang chờ ESP32"
        )
        for chart in self.encoder_charts:
            chart.add(now, counts)
        for index, label in enumerate(self.encoder):
            if not fresh:
                label.setText("Encoder: —\nRPM: —")
                continue
            calibrated = self.sample.get("wheel_counts", (0, 0))[index] > 0
            speed = self.numbers((self.rpm[index],)) if calibrated else "Chưa hiệu chuẩn"
            label.setText(f"Encoder: {counts[index]} đếm\nRPM: {speed}")

    def imu(self, msg):
        q = msg.orientation
        self.angles = (
            math.atan2(2 * (q.w*q.x + q.y*q.z), 1 - 2 * (q.x*q.x + q.y*q.y)),
            math.asin(max(-1., min(1., 2 * (q.w*q.y - q.z*q.x)))),
            math.atan2(2 * (q.w*q.z + q.x*q.y), 1 - 2 * (q.y*q.y + q.z*q.z)),
        )
        self.last_imu = time.monotonic()

    def odom(self, msg):
        self.pose = msg
        self.last_odom = time.monotonic()

    def fresh(self, now):
        return self.sample is not None and now - self.last_sample < 0.3

    def start(self, direction):
        if (self.motion is None and self.isActiveWindow() and
                self.drive_tab() and self.manual_ready(time.monotonic())):
            self.motion = direction
            self.send(direction)

    def eventFilter(self, target, event):
        if self.monitor_only:
            return super().eventFilter(target, event)
        kind = event.type()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            return super().eventFilter(target, event)
        direction = self.arrow_commands.get(event.key())
        if direction is None:
            return super().eventFilter(target, event)
        held = direction in self.held_arrows
        if kind == QEvent.Type.KeyRelease and held:
            if not event.isAutoRepeat():
                self.held_arrows.discard(direction)
                if self.motion == direction:
                    self.stop()
            return True
        if not self.isActiveWindow() or not self.drive_tab():
            return super().eventFilter(target, event)
        focus = self.app.focusWidget()
        if isinstance(focus, (QLineEdit, QComboBox, QAbstractSpinBox, QTextEdit, QPlainTextEdit)):
            return super().eventFilter(target, event)
        if self.app.activeModalWidget() is not None or event.modifiers() != Qt.KeyboardModifier.NoModifier:
            return super().eventFilter(target, event)
        if kind == QEvent.Type.KeyPress and not event.isAutoRepeat() and not held:
            self.held_arrows.add(direction)
            self.start(direction)
        return True

    def drive_tab(self):
        # Arrow keys drive from "Điều khiển" and from "Bản đồ & Điều hướng": SLAM is
        # started on the map tab, and the user maps from there (2026-12-08: arrows were
        # ignored after "Bắt đầu SLAM" because only tab 0 accepted them).
        return self.tabs.currentIndex() in (0, 1)

    def safety_update(self, msg):
        try:
            data = json.loads(msg.data)
            if not isinstance(data, dict):
                return
        except ValueError:
            return
        self.safety = data
        self.safety_at = time.monotonic()
        if not data.get("connected") or data.get("state") not in ("ARMED", "RUNNING"):
            self.motion = None

    def safety_connected(self, now):
        return self.safety.get("connected") and now - self.safety_at < .3 and self.fresh(now)

    def manual_ready(self, now):
        return (not self.monitor_only and self.safety_connected(now) and self.safety.get("mode") == "manual" and
                self.safety.get("state") in ("ARMED", "RUNNING"))

    def navigation_ready(self):
        return (not self.monitor_only and self.safety_connected(time.monotonic()) and
                self.sample.get("speed_mode", False) and
                self.safety.get("mode") == "ros" and self.safety.get("state") in ("ARMED", "RUNNING"))

    def emergency_stop(self):
        self.emergency.publish(Bool(data=True))
        self.navigation.stop_all()

    def confirm_clear_fault(self):
        if QMessageBox.question(self, "Xóa lỗi", "Xóa trạng thái lỗi và trở về DISARMED?") == QMessageBox.StandardButton.Yes:
            self.send("clear")

    def send(self, direction):
        with self.motion_lock:
            self._send(direction)

    def _send(self, direction):
        if self.monitor_only and direction not in ("s", "disarm"):
            return
        if direction in ("s", "disarm"):
            self.motion = None
            wire = direction
        else:
            session = self.safety.get("session")
            if session is None:
                return
            if direction in ("f", "b", "l", "r") and self.slam_slow():
                direction = direction.upper()  # bridge maps F/B/L/R to the slow mapping speeds
            wire = f"{direction}:{session}:{time.monotonic_ns()}"
        self.command.publish(String(data=wire))
        self.last_command = time.monotonic()

    def slam_slow(self):
        map_panel = getattr(self, "map_panel", None)
        return map_panel is not None and map_panel.running(map_panel.slam)

    def stop(self):
        with self.motion_lock:
            self.motion = None
            self.send("s")

    def application_state(self, state):
        if state != Qt.ApplicationState.ApplicationActive:
            self.held_arrows.clear()
            if self.motion:
                self.stop()

    def focusOutEvent(self, event):
        if self.motion and not self.isActiveWindow():
            self.stop()
        super().focusOutEvent(event)

    @staticmethod
    def numbers(values):
        return " / ".join("—" if value is None else f"{value:.2f}" for value in values)

    def update_device_states(self, now, fresh):
        scan_time = self.map_panel.scan_at
        iot = (self.safety.get("reason") == "IOT_FIRMWARE_DETECTED"
               and now - self.safety_at < .3)
        if fresh:
            esp = ("Đang nhận telemetry", "ok")
        elif iot:
            esp = ("ESP32 đang chạy firmware IoT", "lost")
        elif self.sample is None:
            esp = ("Đang chờ ESP32", "wait")
        else:
            esp = ("Mất dữ liệu ESP32", "lost")

        if now - scan_time < 1:
            lidar = ("Đang nhận scan", "ok")
        elif not math.isfinite(scan_time):
            lidar = ("Đang chờ scan", "wait")
        else:
            lidar = ("Mất scan", "lost")

        if iot and not fresh:
            imu = ("Nạp Robot 2.0.4: tools/switch_firmware.py robot", "lost")
        elif self.sample is None:
            imu = ("Đang chờ ESP32", "wait")
        elif not fresh:
            imu = ("Mất dữ liệu từ ESP32", "lost")
        elif self.sample["imu"] is None:
            imu = ("ESP32 chưa gửi mẫu IMU hợp lệ", "lost")
        elif self.filtered_imu_fresh(now):
            imu = ("Đang nhận · Madgwick OK", "ok")
        elif self.last_imu < self.imu_valid_after:
            imu = ("Đang chờ Madgwick", "wait")
        else:
            imu = ("Mất dữ liệu Madgwick", "wait")

        colors = {"ok": "#17653b", "wait": "#805700", "lost": "#a52132"}
        for label, (message, state) in zip(self.device_labels.values(), (esp, lidar, imu)):
            if label.text() != message:
                label.setText(message)
                label.setStyleSheet(f"color: {colors[state]}; font-weight: bold;")

    def filtered_imu_fresh(self, now):
        return self.last_imu >= self.imu_valid_after and now - self.last_imu < 1

    def repeat_motion(self):
        now = time.monotonic()
        self.gui_alive = now
        if self.motion and (not self.isActiveWindow() or not self.manual_ready(now)):
            self.stop()

    def motion_loop(self):
        while self.motion_running:
            time.sleep(0.02)
            direction = self.motion
            now = time.monotonic()
            if (direction and now - self.gui_alive < 0.1 and self.manual_ready(now)
                    and now - self.last_command >= 0.015):
                with self.motion_lock:
                    # A stop taken meanwhile must not be followed by a late direction.
                    if self.motion == direction:
                        self.send(direction)

    def refresh(self):
        self.map_panel.refresh()
        self.navigation.refresh()
        self.update_rviz()
        for _ in range(12):
            rclpy.spin_once(self.node, timeout_sec=0)
        now = time.monotonic()
        fresh = self.fresh(now)
        self.repeat_motion()
        self.update_device_states(now, fresh)
        connected = self.safety_connected(now)
        state = self.safety.get("state") if connected else "CHƯA KẾT NỐI"
        reason = self.safety.get("reason") or "—"
        mode = self.safety.get("mode") or "—"
        self.safety_label.setText(f"ESP32 · {state} · {reason} · {mode}")
        self.arm_manual.setEnabled(bool(not self.monitor_only and connected and state == "DISARMED"
                                        and not self.safety.get("estop_requested")
                                        and self.sample.get("speed_mode")))
        self.arm_ros.setEnabled(self.arm_manual.isEnabled())
        self.disarm.setEnabled(bool(connected))
        self.clear_fault.setEnabled(bool(not self.monitor_only and connected and state in ("ESTOP", "FAULT")))
        states = []
        if self.map_panel.running(self.map_panel.slam):
            states.append("SLAM: Đang lập bản đồ · lái chậm 0,15 m/s, quay 0,6 rad/s")
        if self.navigation.running("AMCL"):
            states.append("AMCL: " + ("Đã định vị" if self.navigation.ready() else "Đang chờ pose"))
        if self.navigation.running("Nav2"):
            states.append("Nav2: Đang chạy")
        self.connection.setText("Giám sát · SLAM/AMCL bật được · Nav2 chỉ chạy thử, động cơ khóa" if self.monitor_only
                                else "    |    ".join(states) or "SLAM, AMCL và Nav2 đang tắt")
        if self.map_overview.isVisible():
            self.map_overview.update()
        raw = self.sample["imu"] if fresh else None
        rpm = self.rpm if fresh else (None, None)
        if not fresh:
            self.encoder_origin = None
            self.speed.clear()
        self.display_encoders(now, fresh)
        if not fresh:
            self.trip.interrupt()
        if self.trip_ready:
            center, left, right = self.trip.total
            self.header_trip.setText(f"Quãng đường: {center:.3f} m")
            self.header_trip.setToolTip(f"Trái {left:.3f} m · Phải {right:.3f} m")
            gap = ("\nCó đoạn mất dữ liệu encoder: quãng đường có thể thiếu" if self.trip.lost
                   else "\nCó lúc trễ dữ liệu (đã bù từ bộ đếm encoder)" if self.trip.interrupted else "")
            self.trip_label.setText(f"Thân xe: {center:.3f} m\nTrái: {left:.3f} m  |  Phải: {right:.3f} m{gap}")
        else:
            self.header_trip.setText("Quãng đường: —")
            self.header_trip.setToolTip("")
            self.trip_label.setText("Chưa có dữ liệu encoder đã hiệu chuẩn")
        self.raw_imu.setText("Không có dữ liệu" if raw is None else
                             f"Gia tốc: {self.numbers(raw[:3])} g\nVận tốc góc: {self.numbers(raw[3:])} °/s")
        self.orientation.setText(
            "Roll / pitch / yaw tương đối: " + self.numbers(map(math.degrees, self.angles)) + "°"
            if raw is not None and self.filtered_imu_fresh(now) else "Không có dữ liệu mới"
        )
        track = self.sample.get("track") if fresh else None
        if track and now - self.last_odom < 1:
            position = self.pose.pose.pose.position
            twist = self.pose.twist.twist
            half = twist.angular.z * track / 2
            wheels = (twist.linear.x - half, twist.linear.x + half)
            self.odometry.setText(f"X / Y: {position.x:.2f} / {position.y:.2f} m\n"
                                  f"Vận tốc bánh suy ra: {self.numbers(wheels)} m/s")
        else:
            self.odometry.setText("Chưa hiệu chuẩn" if fresh and not track else "Không có dữ liệu mới")
        imu = raw if raw is not None else (None,) * 6
        for chart, values in zip(self.history, (rpm, imu[:3], imu[3:])):
            chart.add(now, values)

    def rviz_map_frame(self):
        # Switch RViz to the map frame only once the map frame exists. With AMCL that is
        # after an initial pose: an RViz that got the latched /map earlier logged a transform
        # error and never drew it (2026-12-08: costmaps showed, "Bản đồ SLAM" stayed empty
        # until its checkbox was toggled). Restarting into `map` now delivers /map afresh.
        if self.map_panel.has_map:
            return True
        if not self.navigation.running("AMCL"):
            return False
        try:
            return self.map_panel.tf.can_transform("map", "odom", Time())
        except Exception:
            return False

    def update_rviz(self):
        if self.rviz_map_frame():
            self.rviz.show("map")
        elif self.manage_rviz:
            self.rviz.show("odom")
        else:
            self.rviz.hide()

    def closeEvent(self, event):
        self.motion_running = False
        self.motion = None
        self.timer.stop()
        self.motion_timer.stop()
        self.app.removeEventFilter(self)
        self.send("disarm")
        self.navigation.close_processes()
        self.map_panel.close_processes()
        self.rviz.close()
        super().closeEvent(event)


