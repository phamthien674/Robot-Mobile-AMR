"""Normalize one existing Stage 02 capture without accessing the robot."""
import argparse
import csv
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src/robot_bringup/scripts"))
from serial_protocol import REASONS, STATES, delta32, int32, uint32

REQUIRED = {"boot", "session", "seq", "us", "left_count", "right_count", "state",
            "reason", "target_left_counts_s", "target_right_counts_s",
            "actual_left_counts_s", "actual_right_counts_s", "left_pwm", "right_pwm",
            "left_rpm", "right_rpm", "left_integral", "right_integral", "main_imu_verified",
            "ax_g", "ay_g", "az_g", "gx_deg_s", "gy_deg_s", "gz_deg_s"}
FIELDS = ("run_id", "boot_id", "session_id", "firmware_version", "seq", "timestamp_ros_ns",
          "timestamp_monotonic_ns", "esp_tick_us", "sample_dt_s", "missing_frames",
          "left_encoder_count", "right_encoder_count", "left_delta_count", "right_delta_count",
          "target_left_counts_s", "target_right_counts_s", "actual_left_counts_s", "actual_right_counts_s",
          "left_target_rpm", "right_target_rpm", "left_measured_rpm", "right_measured_rpm",
          "left_target_velocity_mps", "right_target_velocity_mps",
          "left_measured_velocity_mps", "right_measured_velocity_mps", "left_pwm", "right_pwm",
          "left_integral", "right_integral", "safety_state", "fault_code", "main_imu_verified",
          "ax_g", "ay_g", "az_g", "gx_deg_s", "gy_deg_s", "gz_deg_s", "supply_v", "supply_a")


def normalize(rows, run_id, firmware, wheels):
    identity = previous = None
    for raw in rows:
        if None in raw or any(raw.get(field) is None for field in REQUIRED):
            raise ValueError("Incomplete row or extra CSV cells")
        keys = ("boot", "session", "seq", "us")
        boot, session, sequence, tick = (int(raw[key]) for key in keys)
        pair = (int(raw["left_count"]), int(raw["right_count"]))
        if not boot or not session or not all(uint32(n) for n in (boot, session, sequence, tick)):
            raise ValueError("Invalid boot, session, seq or tick")
        if not all(int32(n) for n in pair):
            raise ValueError("Counter outside int32")
        if identity is None:
            identity = (boot, session)
        elif identity != (boot, session):
            raise ValueError("A capture must contain exactly one boot/session")
        row = dict(run_id=run_id, boot_id=boot, session_id=session, firmware_version=firmware,
                   seq=sequence, esp_tick_us=tick, left_encoder_count=pair[0],
                   right_encoder_count=pair[1], safety_state=raw["state"], fault_code=raw["reason"])
        if row["safety_state"] not in STATES or row["fault_code"] not in REASONS:
            raise ValueError("Invalid firmware state or reason")
        if previous:
            seq_delta = delta32(sequence, previous[0])
            tick_delta = delta32(tick, previous[1])
            if seq_delta <= 0 or tick_delta <= 0:
                raise ValueError("Duplicate or out-of-order sample")
            row["missing_frames"] = seq_delta - 1
            if seq_delta == 1 and 5000 <= tick_delta <= 250000:
                row.update(sample_dt_s=tick_delta / 1e6, left_delta_count=delta32(pair[0], previous[2]),
                           right_delta_count=delta32(pair[1], previous[3]))
        previous = (sequence, tick, *pair)
        for side in ("left", "right"):
            rpm_factor = 60 / wheels[side + "_counts"]
            speed_factor = math.pi * wheels[side + "_diameter"] / 60
            for kind, source in (("target", "target"), ("measured", "actual")):
                key = f"{source}_{side}_counts_s"
                row[key] = float(Decimal(raw[key]))
                rpm = row[key] * rpm_factor
                if not math.isfinite(rpm):
                    raise ValueError("Non-finite speed")
                row[f"{side}_{kind}_rpm"] = rpm
                row[f"{side}_{kind}_velocity_mps"] = rpm * speed_factor
            pwm = int(raw[side + "_pwm"])
            integral = float(raw[side + "_integral"])
            if abs(pwm) > 100 or not math.isfinite(integral):
                raise ValueError("Invalid PWM or integral")
            row[side + "_pwm"] = pwm
            row[side + "_integral"] = integral
        if raw["main_imu_verified"] not in ("True", "False"):
            raise ValueError("Invalid main IMU verification flag")
        verified = raw["main_imu_verified"] == "True"
        row["main_imu_verified"] = verified
        for name in ("ax_g", "ay_g", "az_g", "gx_deg_s", "gy_deg_s", "gz_deg_s"):
            if verified and raw[name]:
                value = float(raw[name])
                if not math.isfinite(value):
                    raise ValueError("Non-finite IMU data")
                row[name] = value
        yield row
    if previous is None:
        raise ValueError("No samples")


def main():
    import yaml

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--firmware-version", default="", help="Leave blank if not recorded by handshake")
    args = parser.parse_args()
    config = yaml.safe_load((ROOT / "src/robot_bringup/config/robot.yaml").read_text())
    try:
        with args.source.open(newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames) or not REQUIRED.issubset(reader.fieldnames):
                raise ValueError("Input does not contain the Stage 02 capture schema")
            rows = list(normalize(reader, args.run_id, args.firmware_version, config["wheels"]))
        with args.output.open("x", newline="") as stream:
            writer = csv.DictWriter(stream, FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, ValueError, InvalidOperation, OverflowError) as error:
        parser.exit(1, f"CSV rejected: {error}\n")
    print(json.dumps(dict(rows=len(rows), run_id=args.run_id, output=str(args.output))))


if __name__ == "__main__":
    main()
