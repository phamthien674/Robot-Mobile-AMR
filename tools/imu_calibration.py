#!/usr/bin/env python3
"""Robot MPU (0x69) calibration from a running app.py. Read-only: subscribes to
/robot/telemetry and /robot/safety_state, never publishes, never opens a serial port.

  bias   Robot still on the floor: mean gyro (deg/s, sensor axes) -> gyro_bias,
         noise variance ((rad/s)^2) -> gyro_variance, gravity direction and magnitude.
  tap    Live shake meter: tap one MPU module at a time; the module that makes the bar
         jump is the one at 0x69 (the only MPU the Robot firmware reads).
  axes   Guided tilts (front up, left side up) to check that the sensor axes match
         base_link (x forward, y left, z up), as the URDF imu_link assumes.

Results go to diagnostics/results/imu_calib.<time>/ with proposal.yaml. robot.yaml and
main_imu_verified are NOT changed here.
"""
import argparse
import json
import math
import statistics
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
APPROVED_FIRMWARE = ("doan-drive-2.0.4", "doan-drive-2.0.5", "doan-drive-2.0.6", "doan-drive-2.0.7", "doan-drive-2.0.8")
STALE_S = 0.5
GYRO_STILL_STD = 0.5    # deg/s: more than this means the robot was touched
ACCEL_NORM = (0.95, 1.05)  # g at rest
MIN_TILT_DEG = 8.0
AXES = "xyz"


class ImuError(RuntimeError):
    pass


class Capture:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.samples = []
        self.received_at = float("-inf")
        self.firmware = None
        self.recording = False

    def on_safety(self, text):
        try:
            data = json.loads(text)
        except ValueError:
            return
        if isinstance(data, dict) and data.get("firmware"):
            self.firmware = data["firmware"]

    def on_telemetry(self, text):
        try:
            data = json.loads(text)
            imu = data["imu"]
            sample = dict(boot=data["boot"], session=data["session"], us=data["us"], left=data["left"],
                          right=data["right"], imu=[float(v) for v in imu] if imu else None,
                          pwm=list(data.get("pwm") or (0, 0)))
        except (ValueError, KeyError, TypeError):
            return
        with self.lock:
            self.received_at = self.clock()
            if self.recording:
                self.samples.append(sample)

    def record(self, seconds, sleep=time.sleep):
        with self.lock:
            if self.clock() - self.received_at > STALE_S:
                raise ImuError("không có telemetry mới từ ESP32: kiểm tra app.py đang chạy")
            self.samples, self.recording = [], True
        sleep(seconds)
        with self.lock:
            self.recording = False
            samples = list(self.samples)
        return samples


def check_window(samples, min_count):
    """A usable stationary window: one session, motors off, encoders still, IMU present."""
    if len(samples) < min_count:
        raise ImuError(f"chỉ có {len(samples)} mẫu (cần ≥ {min_count})")
    if len({(s["boot"], s["session"]) for s in samples}) != 1:
        raise ImuError("ESP32 đổi boot/session trong lúc đo")
    if any(any(s["pwm"]) for s in samples):
        raise ImuError("có PWM khác 0: động cơ phải tắt")
    if any(s["imu"] is None for s in samples):
        raise ImuError("thiếu dữ liệu IMU 0x69 trong telemetry")
    if len({(s["left"], s["right"]) for s in samples}) != 1:
        raise ImuError("bánh xe bị xoay trong lúc đo: giữ xe yên")
    return samples


def stationary_stats(samples):
    gyro = [[s["imu"][3 + a] for s in samples] for a in range(3)]
    accel = [[s["imu"][a] for s in samples] for a in range(3)]
    std = [statistics.pstdev(v) for v in gyro]
    if max(std) > GYRO_STILL_STD:
        raise ImuError(f"gyro dao động {max(std):.2f} °/s > {GYRO_STILL_STD}: xe bị chạm hoặc rung")
    mean_a = [statistics.fmean(v) for v in accel]
    norm = math.sqrt(sum(v * v for v in mean_a))
    if not ACCEL_NORM[0] <= norm <= ACCEL_NORM[1]:
        raise ImuError(f"độ lớn gia tốc {norm:.3f} g ngoài {ACCEL_NORM}")
    return dict(gyro_bias_deg_s=[round(statistics.fmean(v), 4) for v in gyro],
                gyro_std_deg_s=[round(v, 4) for v in std],
                gyro_variance_rad2_s2=[float(f"{math.radians(v) ** 2:.3e}") for v in std],
                accel_mean_g=[round(v, 4) for v in mean_a], accel_norm_g=round(norm, 4),
                samples=len(samples))


def tilt_axis(level, tilted):
    """Which sensor axis gained gravity, with sign and tilt angle (deg)."""
    diff = [t - l for l, t in zip(level, tilted)]
    axis = max(range(3), key=lambda a: abs(diff[a]))
    angle = math.degrees(math.asin(max(-1.0, min(1.0, abs(diff[axis])))))
    return dict(axis=AXES[axis], sign=1 if diff[axis] > 0 else -1, angle_deg=round(angle, 1),
                delta_g=[round(v, 4) for v in diff])


def axes_verdict(level, nose_up, left_up):
    """base_link: front up -> +x gains gravity, left side up -> +y, level -> +z reads +1 g."""
    up = max(range(3), key=lambda a: abs(level[a]))
    z = dict(axis=AXES[up], sign=1 if level[up] > 0 else -1)
    x, y = tilt_axis(level, nose_up), tilt_axis(level, left_up)
    problems = []
    for name, got, want in (("x (trước)", x, "x"), ("y (trái)", y, "y"), ("z (lên)", z, "z")):
        if got["axis"] != want or got["sign"] != 1:
            problems.append(f"trục xe {name} ứng với trục cảm biến {'+' if got['sign'] > 0 else '-'}{got['axis']}")
    for name, got in (("nâng đầu xe", x), ("nâng bên trái", y)):
        if got["angle_deg"] < MIN_TILT_DEG:
            problems.append(f"{name} chỉ nghiêng {got['angle_deg']}° < {MIN_TILT_DEG}°: kê cao hơn")
    return dict(base_x=x, base_y=y, base_z=z, matches_urdf=not problems, problems=problems)


def shake_level(samples):
    """Gyro magnitude spread (deg/s) in a short window: ~0.2 at rest, several when tapped."""
    if len(samples) < 3:
        return None
    mags = [math.sqrt(sum(v * v for v in s["imu"][3:])) for s in samples if s["imu"]]
    return statistics.pstdev(mags) if len(mags) >= 3 else None


def run_tap(capture, seconds, window=0.5):
    print("Gõ nhẹ liên tục vào TỪNG module MPU (mỗi module ~5 s, nghỉ 3 s giữa hai module).\n"
          "Module làm thanh nhảy cao là module tại 0x69. Ctrl+C để dừng.", flush=True)
    peaks = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        level = shake_level(capture.record(window))
        if level is None:
            raise ImuError("không có dữ liệu IMU 0x69")
        peaks.append(round(level, 3))
        print(f"{time.strftime('%H:%M:%S')}  {level:6.2f} °/s  {'#' * min(60, int(level * 10))}", flush=True)
    return dict(levels=peaks)


def check_firmware(capture, wait_s=3.0, sleep=time.sleep):
    deadline = time.monotonic() + wait_s
    while capture.firmware is None and time.monotonic() < deadline:
        sleep(0.1)
    if capture.firmware not in APPROVED_FIRMWARE:
        raise ImuError(f"firmware {capture.firmware!r} không thuộc {' / '.join(APPROVED_FIRMWARE)}")


def start_ros(capture):
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from std_msgs.msg import String
    rclpy.init()
    node = rclpy.create_node("imu_calibration_readonly")
    node.create_subscription(String, "/robot/telemetry", lambda m: capture.on_telemetry(m.data),
                             qos_profile_sensor_data)
    node.create_subscription(String, "/robot/safety_state", lambda m: capture.on_safety(m.data),
                             qos_profile_sensor_data)
    thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    thread.start()

    def stop():
        if rclpy.ok():
            rclpy.shutdown()
        thread.join(timeout=2)
        node.destroy_node()
    return stop


def run_bias(capture, ask, seconds):
    ask(f"\nĐặt xe trên sàn phẳng, KHÔNG chạm vào xe và bàn/sàn trong {seconds:.0f} s. Enter để bắt đầu")
    print(f"Đang đo {seconds:.0f} s…", flush=True)
    samples = check_window(capture.record(seconds), min_count=int(seconds * 15))
    return stationary_stats(samples)


def run_axes(capture, ask, seconds=3.0):
    steps = {}
    for key, prompt in (
            ("level", "Xe nằm phẳng trên sàn, đứng yên"),
            ("nose_up", "Kê ĐẦU XE (phía bánh tự lựa) cao lên ~3–5 cm (sách/hộp), giữ yên, KHÔNG xoay bánh"),
            ("left_up", "Bỏ kê đầu xe. Kê BÊN TRÁI xe (nhìn từ sau ra trước) cao lên ~3–5 cm, giữ yên")):
        ask(f"\n{prompt}. Enter khi xe đã yên")
        samples = check_window(capture.record(seconds), min_count=int(seconds * 15))
        steps[key] = [round(statistics.fmean(s["imu"][a] for s in samples), 4) for a in range(3)]
        print(f"  gia tốc trung bình (g): {steps[key]}")
    return steps, axes_verdict(steps["level"], steps["nose_up"], steps["left_up"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="kind", required=True)
    bias = sub.add_parser("bias")
    bias.add_argument("--seconds", type=float, default=60.0)
    sub.add_parser("axes")
    tap = sub.add_parser("tap")
    tap.add_argument("--seconds", type=float, default=40.0)
    for p in sub.choices.values():
        p.add_argument("--motor-power-off", action="store_true", required=True,
                       help="xác nhận nguồn công suất động cơ đã ngắt bằng tay")
    args = parser.parse_args(argv)
    if args.kind == "bias" and not 10 <= args.seconds <= 600:
        parser.error("--seconds 10..600")

    capture = Capture()
    stop_ros = start_ros(capture)
    try:
        check_firmware(capture)
        path = ROOT / "diagnostics/results" / f"imu_calib.{datetime.now():%Y%m%d_%H%M%S}"
        if args.kind == "tap":
            result, proposal, ok = run_tap(capture, args.seconds), {}, True
        elif args.kind == "bias":
            result = run_bias(capture, input, args.seconds)
            proposal = dict(gyro_bias=result["gyro_bias_deg_s"], gyro_variance=result["gyro_variance_rad2_s2"])
            ok = True
        else:
            steps, result = run_axes(capture, input)
            result["steps_g"] = steps
            proposal = {}
            ok = result["matches_urdf"]
        path.mkdir(parents=True)
        (path / f"{args.kind}.json").write_text(json.dumps(
            dict(kind=args.kind, firmware=capture.firmware, result=result), indent=2, ensure_ascii=False))
        (path / "proposal.yaml").write_text(
            "# ĐỀ XUẤT, CHƯA ÁP DỤNG. Chỉ sửa robot.yaml sau khi xem dữ liệu và phê duyệt.\n"
            + yaml.safe_dump(proposal, allow_unicode=True, sort_keys=False))
    except (ImuError, KeyboardInterrupt, EOFError) as error:
        print(f"\nDỪNG: {error or 'người dùng hủy'}", file=sys.stderr)
        return 2
    finally:
        stop_ros()
    print(f"\nKết quả: {path}")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    print("robot.yaml và main_imu_verified KHÔNG bị sửa.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
