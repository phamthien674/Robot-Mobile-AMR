#!/usr/bin/env python3
"""Read-only: compare encoder yaw with integrated gyro (Robot MPU 0x69) for hand rotations.

Subscribes to /robot/telemetry only (no publisher, no serial). Each motion segment (encoder
counts changing) is preceded by a stationary window used as gyro bias. Telemetry imu is
[ax, ay, az] in g and [gx, gy, gz] in deg/s, sensor axes (orientation not yet verified).
"""
import json
import math
import sys
import time

import rclpy
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String

CPR = (451.75, 450.95)
DIA, TRACK = 0.065, 0.208
STILL_S = 1.5  # no encoder change for this long ends a segment


def delta(a, b):
    return ((b - a + 2**31) % 2**32) - 2**31


def main(out_path, duration):
    out = open(out_path, "w", buffering=1)
    rclpy.init()
    node = rclpy.create_node("rotation_recorder_readonly")
    samples = []
    node.create_subscription(String, "/robot/telemetry", lambda m: samples.append(json.loads(m.data)),
                             qos_profile_sensor_data)
    end = time.monotonic() + duration
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=0.05)
    node.destroy_node()
    rclpy.shutdown()

    rows = [s for s in samples if s.get("imu")]
    t = [s["us"] / 1e6 for s in rows]
    # unwrap tick
    for i in range(1, len(t)):
        while t[i] < t[i - 1] - 1000:
            t[i] += 2**32 / 1e6
    moving = [False] + [delta(a["left"], b["left"]) != 0 or delta(a["right"], b["right"]) != 0
                        for a, b in zip(rows, rows[1:])]
    last_move = -1e9
    active = [False] * len(rows)
    for i in range(len(rows)):
        if moving[i]:
            last_move = t[i]
        active[i] = t[i] - last_move < STILL_S
    segments, i = [], 0
    while i < len(rows):
        if active[i]:
            j = i
            while j + 1 < len(rows) and active[j + 1]:
                j += 1
            segments.append((i, j))
            i = j + 1
        else:
            i += 1
    out.write(json.dumps(dict(samples=len(rows), segments=len(segments), track=TRACK, cpr=CPR)) + "\n")
    prev_end = 0
    for a, b in segments:
        still = [k for k in range(prev_end, a) if not active[k] and t[a] - t[k] < 10]
        prev_end = b + 1
        if len(still) < 20:
            out.write(json.dumps(dict(segment=[round(t[a] - t[0], 2), round(t[b] - t[0], 2)],
                                      skipped="stationary window before turn < ~1 s")) + "\n")
            continue
        bias = [sum(rows[k]["imu"][3 + ax] for k in still) / len(still) for ax in range(3)]
        gyro = [0.0, 0.0, 0.0]
        for k in range(a, b + 1):
            dt = t[k] - t[k - 1]
            if 0 < dt < 0.25:
                for ax in range(3):
                    gyro[ax] += (rows[k]["imu"][3 + ax] - bias[ax]) * dt
        dl = -delta(rows[a - 1]["left"], rows[b]["left"]) * math.pi * DIA / CPR[0]
        dr = delta(rows[a - 1]["right"], rows[b]["right"]) * math.pi * DIA / CPR[1]
        enc_yaw = math.degrees((dr - dl) / TRACK)
        main_axis = max(range(3), key=lambda ax: abs(gyro[ax]))
        g = gyro[main_axis]
        out.write(json.dumps(dict(
            segment_s=[round(t[a] - t[0], 2), round(t[b] - t[0], 2)],
            encoder_yaw_deg=round(enc_yaw, 1), gyro_integrated_deg=[round(v, 1) for v in gyro],
            gyro_axis="xyz"[main_axis], gyro_bias_deg_s=[round(v, 3) for v in bias], still_samples=len(still),
            dL_m=round(dl, 4), dR_m=round(dr, 4),
            encoder_over_gyro=round(abs(enc_yaw / g), 4) if g else None,
            track_if_gyro_true_m=round(TRACK * abs(enc_yaw / g), 4) if g else None,
            sign_matches_base_link=(enc_yaw * g > 0) if g else None)) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 300)
