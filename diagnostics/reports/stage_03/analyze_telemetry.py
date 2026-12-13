"""Extract UART frame estimates and separate MCU/host interval stats from probe JSONL."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean, median, pstdev, quantiles


def size(row):
    if "rx_bytes" in row:
        return row["rx_bytes"]
    if row["type"] != "sample":
        keys = "type v fw boot session challenge us"
        digits = {}
    else:
        keys = "type v boot session seq us left right imu state reason arm_seq target actual pwm integral"
        if "motor_i2c" in row:
            keys += " motor_ack_pwm motor_i2c"
        digits = {"imu": (4, 4, 4, 3, 3, 3), "target": (3, 3), "actual": (3, 3), "integral": (4, 4)}
    fields = []
    for key in keys.split():
        value = row[key]
        if key in digits and value is not None:
            encoded = "[" + ",".join(f"{v:.{places}f}" for v, places in zip(value, digits[key])) + "]"
        else:
            encoded = json.dumps(value, separators=(",", ":"), ensure_ascii=True)
        fields.append(f'"{key}":{encoded}')
    return len(",".join(fields)) + 3  # braces and LF


def stats(values):
    p = quantiles(values, n=100, method="inclusive") if len(values) > 1 else values * 99
    return dict(min=min(values), mean=mean(values), median=median(values),
                stddev_population=pstdev(values), p95=p[94], p99=p[98], max=max(values))


def analyze(path, output):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    samples = [r for r in rows if r["check"] == "fresh_sample"]
    replies = [r for r in rows if r["check"] == "challenge_verified"]
    summary = rows[-1]
    if len(samples) < 2 or summary["check"] != "handshake_and_disarmed_telemetry":
        raise ValueError("Capture needs at least two accepted samples and a summary")
    window = summary["rate_windows"][-1]["end_s"]
    lengths, mcu, host = [], [], []
    with output.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("boot", "session", "seq", "esp_tick_us", "host_monotonic_s",
                         "frame_bytes_with_lf", "size_basis", "mcu_gap_ms", "host_gap_ms", "missing_seq"))
        last = None
        for r in samples:
            count = size(r)
            basis = "measured" if "rx_bytes" in r else "firmware_format"
            lengths.append(count)
            d_mcu = d_host = missing = ""
            if last:
                d_mcu = ((r["us"] - last["us"]) & 0xffffffff) / 1000
                d_host = (r["host_monotonic_s"] - last["host_monotonic_s"]) * 1000
                missing = ((r["seq"] - last["seq"]) & 0xffffffff) - 1
                mcu.append(d_mcu)
                host.append(d_host)
            writer.writerow((r["boot"], r["session"], r["seq"], r["us"], r["host_monotonic_s"],
                             count, basis, d_mcu, d_host, missing))
            last = r
    raw_invalid = sum(r.get("rx_bytes", 0) for r in rows if r["check"] == "invalid_frame")
    # Each accepted control reply has a leading LF omitted by the line framer.
    accounted = sum(lengths) + sum(size(r) + 1 for r in replies) + raw_invalid
    return dict(summary=summary, sample_frame_bytes=stats(lengths),
                mcu_gap_ms=stats(mcu), host_gap_ms=stats(host),
                host_minus_mcu_gap_ms=stats([h - m for h, m in zip(host, mcu)]),
                sample_bytes_per_s=sum(lengths) / window,
                accounted_bytes_per_s=accounted / window,
                accounted_utilization_pct=accounted / window / 11520 * 100,
                ideal_sample_hz=11520 / mean(lengths),
                bytes_per_s_at_50_hz=50 * mean(lengths))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    cli.add_argument("csv", type=Path)
    args = cli.parse_args()
    print(json.dumps(analyze(args.capture, args.csv), indent=2))
