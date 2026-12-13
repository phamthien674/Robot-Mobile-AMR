#!/usr/bin/env python3
"""Hand-turn wheel calibration (Encoder Calibration step). Read-only: subscribes to
/robot/telemetry and /robot/safety_state from a running app.py and never publishes, so it
cannot move the motors. Motor power must be physically off; wheels are turned by hand.

  cpr      Robot lifted, mark on each tire, turn one wheel N full revolutions by hand.
  rollout  Robot on the floor, pushed by hand along a measured straight distance.

Results go to diagnostics/results/wheel_calib.<time>/ with a proposal.yaml that is NOT
applied: official parameters in robot.yaml change only after the data is reviewed.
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
CONFIG = ROOT / "src/robot_bringup/config/robot.yaml"
# 2.0.9 only changed speed/slew/stall limits; encoder counting and telemetry match 2.0.8.
# Listing it here allows hand-turn measurement only, never motion.
APPROVED_FIRMWARE = ("doan-drive-2.0.4", "doan-drive-2.0.5", "doan-drive-2.0.6", "doan-drive-2.0.7", "doan-drive-2.0.8",
                     "doan-drive-2.0.9")
STALE_S = 0.5
MAX_SPREAD = 0.01       # repeat runs and forward/backward must agree within 1 %
MIN_COUNTS_PER_REV = 100
SIDES = ("left", "right")
LABEL = {"left": "TRÁI", "right": "PHẢI"}


def delta32(new, old):
    return ((new - old + (1 << 31)) & 0xFFFFFFFF) - (1 << 31)


class CalibrationError(RuntimeError):
    pass


class Capture:
    """Tracks the latest telemetry sample and checks it stays one continuous, motionless session."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.sample = None
        self.received_at = float("-inf")
        self.firmware = None
        self.violation = None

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
            sample = dict(boot=data["boot"], session=data["session"], seq=data["seq"], us=data["us"],
                          left=int(data["left"]), right=int(data["right"]), state=data.get("state"),
                          pwm=list(data.get("pwm") or (0, 0)))
        except (ValueError, KeyError, TypeError):
            return
        with self.lock:
            if any(sample["pwm"]) or sample["state"] == "RUNNING":
                self.violation = f"động cơ có lệnh (state={sample['state']}, pwm={sample['pwm']})"
            self.sample, self.received_at = sample, self.clock()

    def mark(self):
        with self.lock:
            if self.sample is None or self.clock() - self.received_at > STALE_S:
                raise CalibrationError("không có telemetry mới từ ESP32: kiểm tra app.py đang chạy")
            self.violation = None
            return dict(self.sample)

    def measure(self, start):
        end = self.mark_after()
        if (end["boot"], end["session"]) != (start["boot"], start["session"]):
            raise CalibrationError("ESP32 đổi boot/session trong lượt đo: đo lại lượt này")
        return end, {side: delta32(end[side], start[side]) for side in SIDES}

    def mark_after(self):
        with self.lock:
            violation = self.violation
        if violation:
            raise CalibrationError(f"lượt đo bị hủy: {violation}")
        return self.mark()


def check_firmware(capture, wait_s=3.0, sleep=time.sleep):
    deadline = time.monotonic() + wait_s
    while capture.firmware is None and time.monotonic() < deadline:
        sleep(0.1)
    if capture.firmware not in APPROVED_FIRMWARE:
        raise CalibrationError(f"firmware {capture.firmware!r} không thuộc {' / '.join(APPROVED_FIRMWARE)}")


def load_wheels(path=CONFIG):
    return yaml.safe_load(Path(path).read_text())["wheels"]


def spread(values):
    mean = statistics.fmean(values)
    return (max(values) - min(values)) / mean if mean else math.inf


def summarize_cpr(runs, wheels):
    """runs: dicts with wheel, direction (+1 forward / -1 backward), revolutions, delta (raw counts)."""
    result = {}
    for side in SIDES:
        mine = [r for r in runs if r["wheel"] == side]
        if not mine:
            continue
        cpr = [abs(r["delta"]) / r["revolutions"] for r in mine]
        problems = []
        if min(cpr) < MIN_COUNTS_PER_REV:
            problems.append("encoder gần như không đếm (mất nguồn encoder khi ngắt công suất?)")
        observed = {r["direction"] * (1 if r["delta"] > 0 else -1) for r in mine if r["delta"]}
        sign = observed.pop() if len(observed) == 1 else None
        if sign is None:
            problems.append("chiều đếm không nhất quán giữa các lượt")
        elif sign != wheels[f"{side}_sign"]:
            problems.append(f"dấu đo được {sign:+d} khác {side}_sign {wheels[f'{side}_sign']:+d} "
                            "(dấu nằm cả trong firmware: không tự sửa)")
        by_dir = {d: [abs(r["delta"]) / r["revolutions"] for r in mine if r["direction"] == d] for d in (1, -1)}
        if len(cpr) > 1 and spread(cpr) > MAX_SPREAD:
            problems.append(f"các lượt lệch nhau {spread(cpr):.1%} > {MAX_SPREAD:.0%}: đo lại")
        if by_dir[1] and by_dir[-1]:
            gap = spread([statistics.fmean(by_dir[1]), statistics.fmean(by_dir[-1])])
            if gap > MAX_SPREAD:
                problems.append(f"tiến/lùi lệch {gap:.1%}: kiểm tra mất xung hoặc vạch đánh dấu")
        mean = statistics.fmean(cpr)
        current = wheels[f"{side}_counts"]
        result[side] = dict(counts_per_rev=round(mean, 2), runs=[round(v, 2) for v in cpr],
                            spread=round(spread(cpr), 5), sign=sign, current=current,
                            change=round(mean / current - 1, 5) if current else None,
                            crosstalk=[r.get("other_delta", 0) for r in mine], ok=not problems,
                            problems=problems)
    return result


def summarize_rollout(runs, cpr):
    """runs: dicts with distance_m, direction, left, right (raw deltas). cpr: {side: counts/rev}."""
    result = {}
    for side in SIDES:
        diameters = [r["distance_m"] * cpr[side] / (math.pi * abs(r[side])) for r in runs if r[side]]
        problems = [] if diameters else ["encoder không đếm"]
        if len(diameters) > 1 and spread(diameters) > MAX_SPREAD:
            problems.append(f"các lượt lệch nhau {spread(diameters):.1%}: đẩy thẳng hơn hoặc đo lại")
        result[side] = dict(diameter_m=round(statistics.fmean(diameters), 5) if diameters else None,
                            runs=[round(d, 5) for d in diameters], ok=not problems, problems=problems)
    return result


def proposal(wheels, cpr=None, rollout=None):
    new = {}
    for side in SIDES:
        if cpr and cpr.get(side, {}).get("ok"):
            new[f"{side}_counts"] = cpr[side]["counts_per_rev"]
        if rollout and rollout.get(side, {}).get("ok"):
            new[f"{side}_diameter"] = rollout[side]["diameter_m"]
    return {"wheels": {**{k: wheels[k] for k in new}, **new}} if new else {}


def run_cpr(capture, ask, revolutions, repeats, say=print, sides=SIDES):
    runs = []
    for side in sides:
        for direction in (1, -1):
            word = "TIẾN (mặt trên bánh đi về phía trước xe)" if direction > 0 else "LÙI"
            for repeat in range(repeats):
                ask(f"\nBánh {LABEL[side]} · {word} · lượt {repeat + 1}/{repeats}: thẳng vạch với mốc "
                    "rồi nhấn Enter")
                start = capture.mark()
                ask(f"Quay tay bánh {LABEL[side]} đúng {revolutions} vòng {word}, dừng đúng vạch, Enter")
                _, delta = capture.measure(start)
                other = "right" if side == "left" else "left"
                runs.append(dict(wheel=side, direction=direction, revolutions=revolutions,
                                 delta=delta[side], other_delta=delta[other], at=time.time()))
                say(f"  → {abs(delta[side]) / revolutions:.1f} đếm/vòng (bánh kia {delta[other]:+d})")
    return runs


def run_rollout(capture, ask, distance, repeats, say=print):
    runs = []
    for direction in (1, -1):
        for repeat in range(repeats):
            word = "TIẾN" if direction > 0 else "LÙI"
            ask(f"\nĐẩy {word} {distance:.3f} m · lượt {repeat + 1}/{repeats}: đặt mốc trục bánh ở vạch "
                "đầu rồi nhấn Enter")
            start = capture.mark()
            ask(f"Đẩy xe thẳng {word} theo thước dẫn đến vạch cuối, Enter")
            _, delta = capture.measure(start)
            runs.append(dict(distance_m=distance, direction=direction, at=time.time(), **delta))
            say(f"  → trái {delta['left']:+d}, phải {delta['right']:+d} đếm")
    return runs


def output_dir(base=ROOT / "diagnostics/results"):
    path = base / f"wheel_calib.{datetime.now():%Y%m%d_%H%M%S}"
    path.mkdir(parents=True)
    return path


def write_results(path, kind, runs, summary, capture, wheels, extra=None):
    (path / f"{kind}_runs.json").write_text(json.dumps(runs, indent=2, ensure_ascii=False))
    record = dict(kind=kind, firmware=capture.firmware, config=str(CONFIG), wheels_before=wheels,
                  summary=summary, **(extra or {}))
    (path / f"{kind}_summary.json").write_text(json.dumps(record, indent=2, ensure_ascii=False))
    return record


def start_ros(capture):
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from std_msgs.msg import String
    rclpy.init()
    node = rclpy.create_node("wheel_calibration_readonly")
    node.create_subscription(String, "/robot/telemetry", lambda m: capture.on_telemetry(m.data),
                             qos_profile_sensor_data)
    node.create_subscription(String, "/robot/safety_state", lambda m: capture.on_safety(m.data),
                             qos_profile_sensor_data)
    thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    thread.start()

    def stop():
        # Stop the spin thread before exit; a daemon thread still inside rclpy aborts the process.
        if rclpy.ok():
            rclpy.shutdown()
        thread.join(timeout=2)
        node.destroy_node()
    return stop


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="kind", required=True)
    cpr = sub.add_parser("cpr", help="đếm/vòng từng bánh, xe kê cao")
    cpr.add_argument("--revs", type=int, default=10)
    cpr.add_argument("--repeats", type=int, default=2)
    cpr.add_argument("--wheel", choices=("both", "left", "right"), default="both",
                     help="chỉ đo lại một bánh")
    roll = sub.add_parser("rollout", help="đường kính hiệu dụng, đẩy xe trên sàn")
    roll.add_argument("--distance", type=float, required=True, help="quãng đường đo bằng thước (m)")
    roll.add_argument("--repeats", type=int, default=2)
    roll.add_argument("--cpr-from", type=Path, help="cpr_summary.json để dùng CPR vừa đo")
    for p in (cpr, roll):
        p.add_argument("--motor-power-off", action="store_true", required=True,
                       help="xác nhận nguồn công suất động cơ đã ngắt bằng tay")
    args = parser.parse_args(argv)
    if args.kind == "cpr" and not (1 <= args.revs <= 50 and 1 <= args.repeats <= 5):
        parser.error("--revs 1..50, --repeats 1..5")
    if args.kind == "rollout" and not (0.5 <= args.distance <= 10 and 1 <= args.repeats <= 5):
        parser.error("--distance 0.5..10 m, --repeats 1..5")

    wheels = load_wheels()
    capture = Capture()
    stop_ros = start_ros(capture)
    try:
        check_firmware(capture)
        capture.mark()
        path = output_dir()
        if args.kind == "cpr":
            sides = SIDES if args.wheel == "both" else (args.wheel,)
            runs = run_cpr(capture, input, args.revs, args.repeats, sides=sides)
            summary = summarize_cpr(runs, wheels)
            prop = proposal(wheels, cpr=summary)
        else:
            counts = {s: wheels[f"{s}_counts"] for s in SIDES}
            if args.cpr_from:
                measured = json.loads(args.cpr_from.read_text())["summary"]
                if not all(measured.get(s, {}).get("ok") for s in SIDES):
                    raise CalibrationError("cpr_summary chưa đạt cho cả hai bánh")
                counts = {s: measured[s]["counts_per_rev"] for s in SIDES}
            runs = run_rollout(capture, input, args.distance, args.repeats)
            summary = summarize_rollout(runs, counts)
            prop = proposal(wheels, rollout=summary)
        write_results(path, args.kind, runs, summary, capture, wheels)
        (path / "proposal.yaml").write_text(
            "# ĐỀ XUẤT, CHƯA ÁP DỤNG. Chỉ sửa robot.yaml sau khi xem dữ liệu và phê duyệt.\n"
            + yaml.safe_dump(prop, allow_unicode=True, sort_keys=False))
    except (CalibrationError, KeyboardInterrupt, EOFError) as error:
        print(f"\nDỪNG: {error or 'người dùng hủy'}", file=sys.stderr)
        return 2
    finally:
        stop_ros()
    print(f"\nKết quả: {path}")
    for side, item in summary.items():
        print(f"  {LABEL[side]}: {json.dumps(item, ensure_ascii=False)}")
    print("robot.yaml KHÔNG bị sửa. Xem proposal.yaml rồi phê duyệt trước khi áp dụng.")
    return 0 if all(item["ok"] for item in summary.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
