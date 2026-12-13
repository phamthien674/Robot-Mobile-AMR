"""Stage 02 commissioning capture. Deliberately has no motor command publisher."""
import argparse
import csv
import json
import math
from pathlib import Path
import time

import rclpy
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String

FIELDS = ("boot", "session", "seq", "us", "left_count", "right_count", "state", "reason",
          "target_left_counts_s", "target_right_counts_s", "actual_left_counts_s",
          "actual_right_counts_s", "left_rpm", "right_rpm", "left_pwm", "right_pwm",
          "left_integral", "right_integral", "main_imu_verified", "ax_g", "ay_g", "az_g",
          "gx_deg_s", "gy_deg_s", "gz_deg_s")


def capture_row(data):
    counts = data["wheel_counts"]
    if not all(type(v) in (int, float) and math.isfinite(v) for v in counts) or len(counts) != 2:
        raise ValueError("invalid encoder calibration")
    rpm = [60 * speed / cpr if cpr > 0 else None for speed, cpr in zip(data["actual"], counts)]
    verified = data.get("main_imu_verified") is True
    imu = data["imu"] if verified else None
    return (data["boot"], data["session"], data["seq"], data["us"], data["left"], data["right"],
            data["state"], data["reason"], *data["target"], *data["actual"], *rpm, *data["pwm"],
            *data["integral"], verified, *(imu or [None] * 6))


def main(node_name):
    parser = argparse.ArgumentParser(description="Capture protocol v2 telemetry only. No motor commands.")
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--duration", type=float, default=10.)
    args = parser.parse_args()
    if not math.isfinite(args.duration) or args.duration <= 0:
        parser.error("--duration must be finite and positive")
    rclpy.init()
    node = rclpy.create_node(node_name)
    try:
        with args.csv.open("x", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(FIELDS)

            def collect(msg):
                try:
                    data = json.loads(msg.data)
                    if data.get("v") != 2 or data.get("connected") is not True:
                        return
                    row = capture_row(data)
                except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
                    return
                writer.writerow(row)

            node.create_subscription(String, "/robot/telemetry", collect, qos_profile_sensor_data)
            deadline = time.monotonic() + args.duration
            while rclpy.ok() and time.monotonic() < deadline:
                rclpy.spin_once(node, timeout_sec=.1)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
