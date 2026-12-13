import math
import time
import tkinter as tk
from tkinter import ttk

import rclpy
from nav_msgs.msg import Odometry
from rclpy.qos import QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import Imu
from std_msgs.msg import String

from robot_control import RobotControl


class RosTransport:
    def __init__(self, publisher):
        self.publisher = publisher
        self.latest = b""

    def write(self, data):
        self.publisher.publish(String(data=data.decode("ascii")))
        return len(data)

    def read(self, _size):
        data, self.latest = self.latest, b""
        return data

    def close(self):
        self.latest = b""


class RosPanel(RobotControl):
    def __init__(self, root, node):
        self.node = node
        self.track = None
        self.last_imu = self.last_odom = float("-inf")
        self.transport = RosTransport(node.create_publisher(String, "/robot/command", QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)))
        super().__init__(root)
        self.port = self.transport
        self.connect_button.configure(text="Ngắt kết nối")
        self.status.set("Đang chờ dữ liệu ESP32")
        self.filtered = tk.StringVar(value="Chưa hiệu chuẩn odometry")
        self.attitude = tk.StringVar(value="Madgwick · Đang chờ IMU")
        ttk.Label(root, textvariable=self.filtered, padding=(20, 0, 20, 8)).pack(anchor="w")
        ttk.Label(root, textvariable=self.attitude, padding=(20, 0, 20, 12)).pack(anchor="w")
        node.create_subscription(String, "/robot/telemetry", self.sample, qos_profile_sensor_data)
        node.create_subscription(Imu, "/imu/data", self.imu, qos_profile_sensor_data)
        node.create_subscription(Odometry, "/odometry/filtered", self.odom, qos_profile_sensor_data)
        root.after(20, self.receive)

    def refresh(self):
        self.devices.set("Cổng ESP32 do ROS 2 quản lý")

    def toggle(self):
        if self.port:
            self.disconnect("Đã ngắt kết nối GUI")
        else:
            self.last_sample = float("-inf")
            self.port = self.transport
            self.connect_button.configure(text="Ngắt kết nối")
            self.status.set("Đang chờ dữ liệu ESP32")

    def sample(self, msg):
        import json
        if self.port:
            self.transport.latest = msg.data.encode() + b"\n"
            self.track = json.loads(msg.data).get("track")

    def receive(self):
        for _ in range(8):
            rclpy.spin_once(self.node, timeout_sec=0)
        now = time.monotonic()
        if not self.fresh() or now - self.last_imu > 1:
            self.attitude.set("Madgwick · Không có dữ liệu mới")
        if not self.fresh() or self.track is None or now - self.last_odom > 1:
            self.filtered.set("Chưa hiệu chuẩn odometry" if self.track is None else "EKF · Không có dữ liệu mới")
        self.root.after(50, self.receive)

    def imu(self, msg):
        if not self.port:
            return
        q = msg.orientation
        roll = math.atan2(2 * (q.w*q.x + q.y*q.z), 1 - 2 * (q.x*q.x + q.y*q.y))
        pitch = math.asin(max(-1., min(1., 2 * (q.w*q.y - q.z*q.x))))
        yaw = math.atan2(2 * (q.w*q.z + q.x*q.y), 1 - 2 * (q.y*q.y + q.z*q.z))
        self.last_imu = time.monotonic()
        self.attitude.set("Madgwick · Roll / Pitch / Yaw tương đối (°): "
                          + " / ".join(f"{math.degrees(v):.1f}" for v in (roll, pitch, yaw)))

    def odom(self, msg):
        if not self.port or self.track is None:
            return
        p = msg.pose.pose.position
        t = msg.twist.twist
        delta = t.angular.z * self.track / 2
        self.last_odom = time.monotonic()
        self.filtered.set(f"EKF · X/Y: {p.x:.2f} / {p.y:.2f} m\n"
                          f"Vận tốc bánh suy ra: {t.linear.x-delta:.2f} / {t.linear.x+delta:.2f} m/s")


def launch_panel():
    rclpy.init()
    node = rclpy.create_node("robot_panel")
    try:
        root = tk.Tk()
        RosPanel(root, node)
        root.mainloop()
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
