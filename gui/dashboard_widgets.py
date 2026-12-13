import copy
import math
import os
import tempfile
import time
from pathlib import Path

import yaml
from nav_msgs.msg import OccupancyGrid, Path as NavPath
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QFileDialog, QFormLayout, QLabel, QLineEdit, QPushButton, QWidget
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time


class MapOverview(QWidget):
    def __init__(self, node, mapper):
        super().__init__()
        self.setMinimumHeight(360)
        self.mapper = mapper
        self.grid = self.image = self.path = None
        self.updated = self.path_at = float("-inf")
        node.create_subscription(OccupancyGrid, "/map", self.map_received,
                                 QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        node.create_subscription(NavPath, "/plan", self.path_received, 5)

    def map_received(self, msg):
        width, height = msg.info.width, msg.info.height
        if not width or not height or len(msg.data) != width * height:
            return
        pixels = bytes(170 if value < 0 else 250 - round(min(value, 100) * 2.2)
                       for value in msg.data)
        self.image = QImage(pixels, width, height, width, QImage.Format.Format_Grayscale8).mirrored(False, True)
        self.grid = msg
        self.updated = time.monotonic()
        self.update()

    def path_received(self, msg):
        self.path = msg
        self.path_at = time.monotonic()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#fff"))
        painter.setPen(QColor("#546273"))
        if not self.grid or not self.mapper.map_visible():
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Đang chờ bản đồ từ SLAM hoặc AMCL")
            return
        grid = self.grid
        meta = grid.info
        bounds = self.rect().adjusted(10, 26, -10, -10)
        factor = min(bounds.width() / meta.width, bounds.height() / meta.height)
        area = QRectF(10, 26, meta.width * factor, meta.height * factor)
        painter.drawImage(area, self.image)
        origin = meta.origin.position
        q = meta.origin.orientation
        angle = math.atan2(2 * (q.w*q.z + q.x*q.y), 1 - 2 * (q.y*q.y + q.z*q.z))
        c, s = math.cos(angle), math.sin(angle)

        def point(x, y):
            x, y = x - origin.x, y - origin.y
            return QPointF(area.left() + (c*x + s*y) * factor / meta.resolution,
                           area.bottom() - (-s*x + c*y) * factor / meta.resolution)

        painter.save()
        painter.setClipRect(area)
        if (self.path and self.path.header.frame_id == grid.header.frame_id
                and time.monotonic() - self.path_at < 3):
            line = QPainterPath()
            for index, pose in enumerate(self.path.poses):
                position = pose.pose.position
                (line.lineTo if index else line.moveTo)(point(position.x, position.y))
            painter.setPen(QPen(QColor("#1f4e79"), 2))
            painter.drawPath(line)
        marker = False
        try:
            transform = self.mapper.tf.lookup_transform(grid.header.frame_id, "base_link", Time())
            stamp = transform.header.stamp
            age = (self.mapper.node.get_clock().now().nanoseconds -
                   (stamp.sec * 10**9 + stamp.nanosec)) / 1e9
            if abs(age) <= 1:
                p = transform.transform.translation
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#b42318"))
                painter.drawEllipse(point(p.x, p.y), 5, 5)
                marker = True
        except self.mapper.transform_error:
            pass
        painter.restore()
        painter.setPen(QColor("#546273"))
        painter.drawText(10, 18, f"{meta.resolution:.3f} m/ô · " +
                         ("Vị trí robot đang cập nhật" if marker else "Chưa có vị trí robot mới"))


class CalibrationForm(QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        layout = QFormLayout(self)
        self.fields = {}
        fields = (
            ("wheels.left_diameter", "Đường kính bánh trái (m)"),
            ("wheels.right_diameter", "Đường kính bánh phải (m)"),
            ("wheels.track", "Khoảng cách tâm bánh (m)"),
            ("wheels.left_counts", "Encoder trái (đếm/vòng)"),
            ("wheels.right_counts", "Encoder phải (đếm/vòng)"),
            ("wheels.left_sign", "Dấu encoder trái (±1)"),
            ("wheels.right_sign", "Dấu encoder phải (±1)"),
            ("footprint_m", "Footprint [trước, sau, trái, phải] (m)"),
            ("lidar_pose", "LiDAR [x, y, z, roll, pitch, yaw] (m, rad)"),
            ("imu_pose", "IMU [x, y, z, roll, pitch, yaw] (m, rad)"),
        )
        for key, label in fields:
            value = config["wheels"].get(key.split(".")[1]) if "." in key else config.get(key)
            field = QLineEdit(yaml.safe_dump(value, default_flow_style=True).splitlines()[0])
            layout.addRow(label, field)
            self.fields[key] = field
        save = QPushButton("Lưu cấu hình riêng")
        save.clicked.connect(self.save)
        layout.addRow(save)
        self.status = QLabel("Chạy lại launch với calibration:=đường_dẫn để áp dụng.")
        self.status.setWordWrap(True)
        layout.addRow(self.status)

    def values(self):
        config = copy.deepcopy(self.config)
        for key, field in self.fields.items():
            value = yaml.safe_load(field.text())
            if key.endswith("_sign"):
                if type(value) is not int or value not in (-1, 1):
                    raise ValueError(f"{key} phải là 1 hoặc -1")
            elif "." in key:
                if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                    raise ValueError(f"{key} phải là số không âm")
                if key.endswith("_diameter") and value == 0:
                    raise ValueError(f"{key} phải lớn hơn 0")
            elif value is not None:
                length = 4 if key == "footprint_m" else 6
                if not isinstance(value, list) or len(value) != length or not all(
                    type(v) in (int, float) and math.isfinite(v) and (key != "footprint_m" or v > 0)
                    for v in value
                ):
                    raise ValueError(f"{key} cần {length} giá trị hợp lệ hoặc null")
            if "." in key:
                config["wheels"][key.split(".")[1]] = value
            else:
                config[key] = value
        return config

    def save(self):
        try:
            config = self.values()
            filename, _ = QFileDialog.getSaveFileName(
                self, "Lưu cấu hình riêng", str(Path.home() / "robot_calibration.yaml"), "YAML (*.yaml)")
            if not filename:
                return
            path = Path(filename)
            if not path.suffix:
                path = path.with_suffix(".yaml")
            if path.exists():
                raise ValueError("Hãy chọn tên mới để giữ cấu hình cũ")
            with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
                temporary = Path(file.name)
                try:
                    yaml.safe_dump(config, file, sort_keys=False)
                    file.flush()
                    os.link(temporary, path)
                finally:
                    temporary.unlink()
            self.status.setText(f"Đã lưu · calibration:={path}")
        except (OSError, ValueError, yaml.YAMLError) as error:
            self.status.setText(str(error))
