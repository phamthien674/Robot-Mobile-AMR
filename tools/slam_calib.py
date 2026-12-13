#!/usr/bin/env python3
"""SLAM calibration check (read-only: subscribes, never commands the motors).

record <file> <seconds>  : log /scan, /wheel/odometry, /odometry/filtered while the robot
                           turns in place slowly (and optionally drives straight).
analyze <file>           : for pairs of scans, find the rotation that best aligns them,
                           with the scan as published and mirrored, and compare it with
                           the odometry yaw change. Tells whether the scan is mirrored /
                           rotated the wrong way and whether encoder yaw is scaled wrong.
"""
import json
import math
import sys
import time


def yaw(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def record(path, seconds):
    import rclpy
    from nav_msgs.msg import Odometry
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    rclpy.init()
    node = rclpy.create_node("slam_calib_recorder")
    out = open(path, "w")
    t0 = time.monotonic()

    def scan(m):
        now = node.get_clock().now().nanoseconds * 1e-9
        stamp = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
        out.write(json.dumps({"k": "scan", "t": time.monotonic() - t0, "age": now - stamp,
                              "st": m.scan_time, "a0": m.angle_min,
                              "da": m.angle_increment, "r": [round(x, 3) for x in m.ranges]}) + "\n")

    def odom(kind):
        def cb(m):
            now = node.get_clock().now().nanoseconds * 1e-9
            stamp = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9
            out.write(json.dumps({"k": kind, "t": time.monotonic() - t0, "age": now - stamp,
                                  "x": m.pose.pose.position.x,
                                  "y": m.pose.pose.position.y, "yaw": yaw(m.pose.pose.orientation),
                                  "wz": m.twist.twist.angular.z}) + "\n")
        return cb
    node.create_subscription(LaserScan, "/scan", scan, qos_profile_sensor_data)
    node.create_subscription(Odometry, "/wheel/odometry", odom("wheel"), qos_profile_sensor_data)
    node.create_subscription(Odometry, "/odometry/filtered", odom("ekf"), qos_profile_sensor_data)
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        rclpy.spin_once(node, timeout_sec=.1)
    out.close()


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def points(s, mirror):
    pts = []
    for i, r in enumerate(s["r"]):
        if 0.15 < r < 6.0 and math.isfinite(r):
            a = s["a0"] + i * s["da"]
            if mirror:
                a = -a
            pts.append((a, r))
    return pts


def grid(pts, rot, res=.05):
    return {(round(r * math.cos(a + rot) / res), round(r * math.sin(a + rot) / res)) for a, r in pts}


def best_rotation(s0, s1, mirror):
    g0 = grid(points(s0, mirror), 0.)
    p1 = points(s1, mirror)
    best = (-1, 0.)
    for d in range(-90, 91):
        rot = math.radians(d)
        score = len(grid(p1, rot) & g0)
        best = max(best, (score, rot))
    return math.degrees(best[1]), best[0]


def analyze(path):
    rows = [json.loads(l) for l in open(path)]
    scans = [r for r in rows if r["k"] == "scan"]
    wheel = [r for r in rows if r["k"] == "wheel"]
    ekf = [r for r in rows if r["k"] == "ekf"]

    def at(series, t):
        return min(series, key=lambda r: abs(r["t"] - t)) if series else None
    print(f"{len(scans)} scans, {len(wheel)} wheel, {len(ekf)} ekf")
    res = {False: [], True: []}
    for i in range(0, len(scans) - 3, 2):
        a, b = scans[i], scans[i + 3]
        w0, w1 = at(wheel, a["t"]), at(wheel, b["t"])
        if not w0 or not w1:
            continue
        dodo = math.degrees(wrap(w1["yaw"] - w0["yaw"]))
        if abs(dodo) < 8 or abs(dodo) > 80 or math.hypot(w1["x"] - w0["x"], w1["y"] - w0["y"]) > .05:
            continue  # only clear in-place turns
        for m in (False, True):
            rot, score = best_rotation(a, b, m)  # rotation taking new scan b into old frame a
            res[m].append((dodo, rot, score))
    for m, data in res.items():
        if not data:
            print("Không có đoạn quay tại chỗ đủ rõ (cần quay 8-80 độ giữa các scan).")
            return
        same = sum(1 for d, r, _ in data if r * d > 0)
        ratio = sorted(r / d for d, r, _ in data if r * d > 0) or [float("nan")]
        score = sum(s for *_, s in data) / len(data)
        print(f"{'LẬT GƯƠNG' if m else 'NHƯ HIỆN TẠI'}: {len(data)} cặp, cùng chiều odom {same}/{len(data)}, "
              f"tỉ lệ góc scan/odom trung vị {ratio[len(ratio)//2]:.2f}, điểm khớp TB {score:.0f}")
        for d, r, s in data[:6]:
            print(f"   odom {d:+6.1f} deg   scan {r:+6.1f} deg   khớp {s}")


if __name__ == "__main__":
    if sys.argv[1] == "record":
        record(sys.argv[2], float(sys.argv[3]))
    else:
        analyze(sys.argv[2])
