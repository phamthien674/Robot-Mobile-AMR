"""Commissioning probe: HELLO/SYNC only, with motor power physically off."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src/robot_bringup/scripts"))
from serial_protocol import LineReader, Session, delta32, parse

ESP32_PORT = Path("/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00")
RATE_WINDOW_S = 10


def exchange(port, seconds, report, clock=time.monotonic, wait=time.sleep,
             *, previous_boot=None, previous_session=None):
    reader, link = LineReader(), Session()
    started = clock()
    connect_deadline = started + 5.
    first_rx = last_rx = None
    first_tick = last_tick = 0
    max_tick_gap = max_rx_gap = 0
    counters = Counter(dict.fromkeys(("total_frames", "samples", "invalid_frames", "oversize_frames",
                                      "duplicate_frames", "out_of_order_frames",
                                      "timestamp_errors", "stale_or_future_frames",
                                      "wrong_session_frames", "session_changes", "boot_changes",
                                      "rejected_replies", "sequence_gaps", "imu_available",
                                      "imu_null"), 0))
    states = Counter()
    windows = Counter()
    last_state = last_fault_code = firmware = None
    outcome = "BLOCKED_OR_FAIL"
    try:
        while clock() < (connect_deadline if first_rx is None else first_rx + seconds):
            now = clock()
            command = link.query(now)
            if command:
                packet = command.encode("ascii")
                if port.write(packet) != len(packet):
                    raise RuntimeError("USB write incomplete")
            parts = port.read(4096).split(b"\n")
            for idx, part in enumerate(parts):
                # Count oversized frames before the shared framer discards them at LF.
                if part:
                    list(reader.feed(part))
                if idx == len(parts) - 1:
                    break
                if first_rx is not None and clock() >= first_rx + seconds:
                    break
                if reader.discard:
                    counters["total_frames"] += 1
                    counters["oversize_frames"] += 1
                    counters["invalid_frames"] += 1
                    report(dict(check="invalid_frame", kind="oversize", host_monotonic_s=clock()))
                for line in reader.feed(b"\n"):
                    counters["total_frames"] += 1
                    data = parse(line)
                    if data is None:
                        counters["invalid_frames"] += 1
                        report(dict(check="invalid_frame", kind="parse", host_monotonic_s=clock(),
                                    rx_bytes=len(line) + 1, raw_hex=line.hex()))
                        continue
                    now = clock()
                    if data["type"] in ("hello", "sync"):
                        sent = link.pending[2] if link.pending else None
                        accepted = link.reply(data, now)
                        if link.incompatible:
                            raise RuntimeError(f"Unexpected firmware: {data.get('fw')}, protocol {data.get('v')}")
                        if not accepted:
                            counters["rejected_replies"] += 1
                            continue
                        firmware = data["fw"]
                        report(dict(data, check="challenge_verified", rtt_ms=round((now - sent) * 1000, 3),
                                    rx_bytes=len(line) + 1))
                        if data["type"] == "hello" and previous_session is not None:
                            boot_changed = previous_boot is not None and previous_boot != data["boot"]
                            changed = previous_session != data["session"]
                            report(dict(check="probe_reconnect_identity", boot_changed=boot_changed,
                                        session_changed=changed))
                            if not changed and not boot_changed:
                                raise RuntimeError("New HELLO did not change the session")
                        continue
                    if link.boot is not None and data["boot"] != link.boot:
                        counters["boot_changes"] += 1
                        raise RuntimeError("Boot changed during capture")
                    if data["session"] != link.id:
                        counters["wrong_session_frames"] += 1
                        if link.id is not None:
                            counters["session_changes"] += 1
                            raise RuntimeError("Session changed during capture")
                        continue
                    seq_gap = 1 if link.sequence is None else delta32(data["seq"], link.sequence)
                    if seq_gap == 0:
                        counters["duplicate_frames"] += 1
                        continue
                    if seq_gap < 0:
                        counters["out_of_order_frames"] += 1
                        continue
                    if link.tick is not None and delta32(data["us"], link.tick) <= 0:
                        counters["timestamp_errors"] += 1
                        continue
                    if not link.accept_sample(data, now):
                        counters["stale_or_future_frames"] += 1
                        continue
                    last_state, last_fault_code = data["state"], data["reason"]
                    states[last_state] += 1
                    counters["samples"] += 1
                    counters["imu_available" if data["imu"] is not None else "imu_null"] += 1
                    counters["sequence_gaps"] += seq_gap - 1
                    report(dict(data, host_monotonic_s=now, check="fresh_sample", rx_bytes=len(line) + 1))
                    if first_rx is None:
                        first_rx = now
                        first_tick = last_tick = data["us"]
                    else:
                        gap = delta32(data["us"], last_tick & 0xffffffff)
                        max_tick_gap = max(max_tick_gap, gap)
                        max_rx_gap = max(max_rx_gap, now - last_rx)
                        last_tick += gap
                    last_rx = now
                    windows[int((now - first_rx) // RATE_WINDOW_S)] += 1
                    if last_state != "DISARMED" or any(data["pwm"]):
                        raise RuntimeError(f"DISARMED/zero PWM not confirmed: {last_state}/{last_fault_code}")
                    if max_rx_gap > .3:
                        raise RuntimeError("Fresh telemetry interrupted for more than 300 ms")
            if last_rx is not None and clock() - last_rx > .3:
                raise RuntimeError("No fresh telemetry for more than 300 ms")
            wait(.005)
        if counters["samples"] < 2 or not link.fresh_tick(link.tick, clock()):
            raise RuntimeError("No continuous fresh v2 telemetry at end of probe")
        outcome = "PASS"
    finally:
        count = counters["samples"]
        receive_span = (last_rx - first_rx) if last_rx is not None else 0.
        tick_span = last_tick - first_tick
        finished = clock()
        duration = min(seconds, finished - first_rx) if first_rx is not None else 0.
        rate_windows = []
        for index in range(max(math.ceil(duration / RATE_WINDOW_S), max(windows, default=-1) + 1)):
            left = index * RATE_WINDOW_S
            right = min(left + RATE_WINDOW_S, duration)
            rate_windows.append(dict(start_s=left, end_s=right, samples=windows[index],
                                     hz=windows[index] / (right - left) if right > left else None))
        report(dict(check="handshake_and_disarmed_telemetry", outcome=outcome, **counters,
                    firmware=firmware, protocol=2 if firmware else None, boot=link.boot, session=link.id,
                    observed_hz=(count - 1) * 1e6 / tick_span if tick_span else None,
                    host_observed_hz=(count - 1) / receive_span if receive_span else None,
                    max_tick_gap_ms=max_tick_gap / 1000 if count > 1 else None,
                    max_host_receive_gap_ms=1000 * max_rx_gap if count > 1 else None,
                    sample_window_s=receive_span, elapsed_s=finished - started,
                    rate_windows=rate_windows,
                    states=dict(states), last_state=last_state, last_fault_code=last_fault_code))
    return counters["samples"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=Path, default=ESP32_PORT)
    parser.add_argument("--motor-power-off", action="store_true")
    parser.add_argument("--seconds", type=float, default=60.)
    parser.add_argument("--previous-boot", type=int)
    parser.add_argument("--previous-session", type=int)
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or not 1 <= args.seconds <= 120:
        parser.error("--seconds must be in [1, 120]")
    if (args.previous_boot is None) != (args.previous_session is None):
        parser.error("Provide both previously logged identity fields for reconnect comparison")
    if any(value is not None and not 0 < value <= 0xffffffff
           for value in (args.previous_boot, args.previous_session)):
        parser.error("Previous boot/session must be nonzero uint32")
    if not args.motor_power_off:
        parser.error("Requires checkpoint approval and physical disconnection of motor power")
    if args.port != ESP32_PORT or not args.port.resolve(strict=False).is_char_device():
        parser.error("Use the confirmed ESP32 USB by-id path; this probe rejects other devices")
    import serial

    def report(message):
        print(json.dumps(message, allow_nan=False), flush=True)

    try:
        with serial.Serial(str(args.port), 115200, timeout=0, write_timeout=.02, exclusive=True) as port:
            port.reset_input_buffer()
            exchange(port, args.seconds, report, previous_boot=args.previous_boot,
                     previous_session=args.previous_session)
    except (OSError, RuntimeError, serial.SerialException) as error:
        parser.exit(1, f"BLOCKED or FAIL: {error}\n")


if __name__ == "__main__":
    main()
