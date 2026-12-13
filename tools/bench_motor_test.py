#!/usr/bin/env python3
"""Checkpoint B bench test: wheels lifted, motor battery plug as the manual power cut.

Runs ONLY firmware doan-drive-2.0.7 at a fixed low wheel speed (0.08 m/s, both wheels
forward) and measures, from ESP32 telemetry timestamps:
  direction  both wheels turn forward (encoder 'actual' > 0) and the user confirms by eye
  watchdog   commands stop: firmware must disarm (WATCHDOG) and the wheels must stop
  stop/disarm/estop  host bytes '^' '~' '!': state change, PWM 0, driver ACK 0, wheel still
  estop lock ESTOP ignores ARM/V; after 'C' the robot is DISARMED and V does not move it
For every stop event it keeps four times apart: requested PWM 0, driver ACK 0, firmware
state change and the moment the encoder stops counting.

This tool talks to the ESP32 directly (app.py must be closed). It never changes robot.yaml,
the bridge or MOTION_APPROVED_FIRMWARE: a PASS here is evidence for Checkpoint B, not an
approval to drive. Results: diagnostics/results/bench_motor.<time>/.
"""
import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/robot_bringup/scripts"))
from serial_protocol import LineReader, Session, delta32, parse  # noqa: E402

ESP32_PORT = Path("/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00")
# 2.0.5 sent percent PWM unscaled to the 0..255 driver field: wheels could not turn (14:44 run).
# 2.0.6 faulted CONTROL_TIMING (ct=3) on normal line-rate command arrival (15:01 run).
BENCH_FIRMWARE = "doan-drive-2.0.8"
TIMING_CAUSES = {1: "ghi I2C động cơ > 20 ms", 2: "đọc IMU > 20 ms", 3: "lệnh USB dồn > 96 byte",
                 4: "chu kỳ điều khiển > 80 ms"}
COUNTS_PER_REV = (451.75, 450.95)
CIRCUMFERENCE = math.pi * 0.065
SPEED_MPS, MAX_SPEED_MPS = 0.08, 0.12
REFRESH_S = 0.05          # V command period while driving (watchdog 200 ms, age 150 ms)
MAX_SEND_GAP_S = 0.12     # host could not send a fresh V for this long: abort
MIN_LINE_GAP_S = 0.015    # spacing between command lines (firmware loop handles one per pass)
TELEMETRY_TIMEOUT_S = 0.3
SETTLE_S = 1.0            # telemetry kept after each stop trigger
STILL_SAMPLES = 3         # encoder unchanged for this many samples = wheel stopped
# Provisional pass limits (ms). Watchdog times are from the last command's reference tick.
WATCHDOG_STATE_MS = 240   # 200 ms authority + one telemetry period
WATCHDOG_STILL_MS = 400
WATCHDOG_MIN_MS = 100     # earlier than this = commands were lost, not a watchdog test
BYTE_STATE_MS = 80        # from the estimated arrival of the stop byte
BYTE_STILL_MS = 300
EXPECT = {"^": ("ARMED", "MANUAL"), "~": ("DISARMED", "MANUAL"), "!": ("ESTOP", "ESTOP")}
NAMES = {"^": "stop", "~": "disarm", "!": "estop"}


class BenchError(RuntimeError):
    pass


class BenchSession(Session):
    @property
    def motion_supported(self):
        # Bench only: the bridge keeps MOTION_APPROVED_FIRMWARE empty.
        return self.firmware == BENCH_FIRMWARE


class Link:
    def __init__(self, port, clock=time.monotonic, sleep=time.sleep):
        self.port, self.clock, self.sleep = port, clock, sleep
        self.reader, self.session = LineReader(), BenchSession()
        self.samples, self.last_rx = [], None
        self.log = []  # every host write and HELLO/SYNC reply, for timing analysis
        self.sync = True
        self.last_line = float("-inf")

    def write(self, data):
        """Command lines are spaced MIN_LINE_GAP_S apart: the firmware holds one pending line
        and drops a second that completes before the first is handled. Stop bytes are not."""
        if data.endswith(b"\n"):
            while self.clock() - self.last_line < MIN_LINE_GAP_S:
                self.sleep(0.002)
            self.last_line = self.clock()
        self.log.append(dict(host=self.clock(), tx=data.decode("ascii", "replace")))
        if self.port.write(data) != len(data):
            raise BenchError("ghi USB không đủ byte")

    def pump(self):
        # The firmware keeps one pending command line: a SYNC sent next to a V can drop it.
        # While the wheels turn, syncing is paused (the anchor is refreshed between runs).
        quiet = self.clock() - self.last_line >= MIN_LINE_GAP_S
        query = self.session.query(self.clock()) if self.sync and quiet else None
        if query:
            self.write(query.encode("ascii"))
        new = []
        for line in self.reader.feed(self.port.read(4096)):
            data, now = parse(line), self.clock()
            if data is None:
                continue
            if data["type"] in ("hello", "sync"):
                accepted = self.session.reply(data, now)
                self.log.append(dict(host=now, rx=data["type"], accepted=accepted, us=data["us"]))
                if self.session.incompatible:
                    raise BenchError(f"firmware lạ: {data.get('fw')}")
                continue
            if self.session.accept_sample(data, now):
                data["host"] = now
                self.samples.append(data)
                new.append(data)
                self.last_rx = now
        if self.last_rx is not None and self.clock() - self.last_rx > TELEMETRY_TIMEOUT_S:
            raise BenchError("mất telemetry > 300 ms")
        return new

    def run(self, seconds, check=None):
        """Pump for `seconds`; check(sample) may raise. Returns the new samples."""
        end, got = self.clock() + seconds, []
        while self.clock() < end:
            for sample in self.pump():
                got.append(sample)
                if check:
                    check(sample)
            self.sleep(0.005)
        return got

    def until(self, predicate, timeout, message):
        end = self.clock() + timeout
        while self.clock() < end:
            for sample in self.pump():
                if predicate(sample):
                    return sample
            self.sleep(0.005)
        raise BenchError(message)

    def connect(self, timeout=8.0):
        end = self.clock() + timeout
        while self.clock() < end and not self.samples:
            self.pump()
            self.sleep(0.005)
        if not self.samples:
            raise BenchError("không nhận được telemetry v2 từ ESP32")
        if self.session.firmware != BENCH_FIRMWARE:
            raise BenchError(f"firmware {self.session.firmware!r}, công cụ chỉ chạy với {BENCH_FIRMWARE}")

    def resume(self, timeout=2.0):
        """After a blocking prompt: forget the old receive time and wait for a fresh sample
        (re-syncing the session if needed). Old buffered samples are rejected as stale."""
        self.last_rx = None
        end = self.clock() + timeout
        while self.clock() < end:
            if self.pump():
                return self.last
            self.sleep(0.005)
        raise BenchError("không nhận lại được telemetry sau khi chờ người dùng")

    def clear_latched(self):
        """ESTOP/FAULT left by an earlier aborted run: clear to DISARMED (motor power is off)."""
        if self.last["state"] in ("ESTOP", "FAULT"):
            self.command("C")
            self.until(lambda s: s["state"] == "DISARMED", 0.6, "không xóa được ESTOP/FAULT cũ")
            self.until(lambda s: True, 0.2, "không có mẫu mới sau C")

    def ready(self, max_age=3.0, timeout=2.5):
        """Before a motion run: a recent SYNC anchor and no SYNC in flight, so none is needed
        (or can collide with a V) while driving. MAX_SYNC_AGE is 6 s; a run lasts < 1.5 s."""
        end = self.clock() + timeout
        while self.clock() < end:
            anchor, pending = self.session.anchor, self.session.pending
            if anchor and not pending and self.clock() - anchor[2] < max_age:
                return
            self.pump()
            self.sleep(0.005)
        raise BenchError("không đồng bộ được với ESP32 trước khi chạy")

    def try_command(self, op, pair=None):
        line = self.session.command(op, self.clock(), pair)
        if line is None:
            return None
        self.write(line.encode("ascii"))
        return self.session.tick

    def command(self, op, pair=None):
        reference = self.try_command(op, pair)
        if reference is None:
            raise BenchError(f"không gửi được lệnh {op}: telemetry cũ hoặc firmware không hợp lệ")
        return reference

    def esp_time(self, host_time):
        """ESP32 micros() estimate for a host time, from the latest sample (USB latency adds)."""
        last = self.samples[-1]
        return (last["us"] + int((host_time - last["host"]) * 1e6)) & 0xffffffff

    @property
    def last(self):
        return self.samples[-1]


def wheel_speed(speed_mps):
    return tuple(round(speed_mps * cpr / CIRCUMFERENCE, 1) for cpr in COUNTS_PER_REV)


def stop_metrics(samples, t0):
    """Latencies (ms after t0, ESP32 clock) of state change, PWM 0, driver ACK 0, wheel still."""
    def first(predicate):
        for s in samples:
            if delta32(s["us"], t0) >= 0 and predicate(s):
                return round(delta32(s["us"], t0) / 1000, 1)
        return None

    still = None
    counts = [(s["left"], s["right"]) for s in samples]
    for i, s in enumerate(samples):
        rest = counts[i:]
        if len(rest) > STILL_SAMPLES and len(set(rest)) == 1:
            still = round(delta32(s["us"], t0) / 1000, 1)
            break
    return dict(state_ms=first(lambda s: s["state"] != "RUNNING"),
                pwm0_ms=first(lambda s: s["pwm"] == [0, 0]),
                ack0_ms=first(lambda s: s.get("motor_ack_pwm") in ([0, 0], None)),
                still_ms=still if still is None else max(still, 0.0),
                last_state=samples[-1]["state"] if samples else None,
                last_reason=samples[-1]["reason"] if samples else None)


def judge(kind, metrics, expected=None):
    state_limit, still_limit = ((WATCHDOG_STATE_MS, WATCHDOG_STILL_MS) if kind == "watchdog"
                                else (BYTE_STATE_MS, BYTE_STILL_MS))
    problems = []
    for key, limit in (("state_ms", state_limit), ("pwm0_ms", state_limit),
                       ("ack0_ms", state_limit), ("still_ms", still_limit)):
        value = metrics[key]
        if value is None or value > limit:
            problems.append(f"{key}={value} > {limit} ms")
    if expected and (metrics["last_state"], metrics["last_reason"]) != expected:
        problems.append(f"trạng thái {metrics['last_state']}/{metrics['last_reason']}, cần {expected[0]}/{expected[1]}")
    return problems


class Bench:
    def __init__(self, link, ask=input, say=print, speed=SPEED_MPS):
        self.link, self.ask, self.say = link, ask, say
        self.target = wheel_speed(speed)
        self.events, self.active = [], False

    def guard(self, sample):
        if sample["state"] in ("FAULT", "ESTOP"):
            cause = TIMING_CAUSES.get(sample.get("ct"), "")
            raise BenchError(f"firmware báo {sample['state']}/{sample['reason']}" + (f" ({cause})" if cause else ""))
        if sample["reason"] == "CONTROL_TIMING":
            raise BenchError("firmware báo CONTROL_TIMING")

    def idle_check(self, seconds=1.0):
        samples = self.link.run(seconds)
        if not samples or any(s["pwm"] != [0, 0] for s in samples):
            raise BenchError("có PWM khác 0 khi chưa ra lệnh")
        if len({(s["left"], s["right"]) for s in samples}) != 1:
            raise BenchError("bánh xe tự quay khi chưa ra lệnh")
        if samples[-1]["state"] not in ("DISARMED", "ARMED"):
            raise BenchError(f"trạng thái {samples[-1]['state']} trước khi thử")

    def drive(self, seconds):
        """ARM if needed, refresh V for `seconds`. Returns (last reference tick, samples)."""
        link = self.link
        link.ready()
        if link.last["state"] == "DISARMED":
            link.command("A")
            link.until(lambda s: s["state"] == "ARMED", 0.6, "không ARM được")
        elif link.last["state"] != "ARMED":
            raise BenchError(f"không thể chạy từ trạng thái {link.last['state']}")
        link.until(lambda s: True, 0.2, "không có mẫu mới sau ARM")  # newer than the arm fence
        self.active = True
        link.sync = False
        try:
            end, sent, reference, got, ran = link.clock() + seconds, link.clock(), None, [], False
            first = True
            while link.clock() < end:
                if first or link.clock() - sent >= REFRESH_S:
                    ref = link.try_command("V", self.target)
                    if ref is not None:
                        reference, sent, first = ref, link.clock(), False
                    elif link.clock() - sent > MAX_SEND_GAP_S:
                        raise BenchError("telemetry cũ: không gửi được lệnh V quá 120 ms")
                for sample in link.pump():
                    self.guard(sample)
                    got.append(sample)
                    ran = ran or sample["state"] == "RUNNING"
                    if ran and sample["state"] != "RUNNING":
                        raise BenchError(f"firmware tự dừng khi vẫn đang nhận lệnh V: "
                                         f"{sample['state']}/{sample['reason']}")
                link.sleep(0.005)
        finally:
            link.sync = True
        running = [s for s in got if s["state"] == "RUNNING"]
        if not running:
            raise BenchError("firmware không vào RUNNING")
        if len({(s["left"], s["right"]) for s in running}) == 1:
            raise BenchError("bánh không quay: kiểm tra giắc pin động cơ đã cắm")
        return reference, got

    def settle(self):
        samples = self.link.run(SETTLE_S)
        self.active = samples[-1]["state"] == "RUNNING" if samples else self.active
        return samples

    def direction(self):
        _, got = self.drive(0.8)
        self.link.write(b"^")
        self.settle()
        tail = [s for s in got if s["state"] == "RUNNING"][-8:]
        actual = [sum(s["actual"][w] for s in tail) / len(tail) for w in (0, 1)]
        ok = all(a > 0.3 * t for a, t in zip(actual, self.target))
        seen = self.ask("Hai bánh vừa quay về PHÍA TRƯỚC xe? (c/k): ").strip().lower() == "c"
        self.link.resume()
        event = dict(kind="direction", actual_counts_s=[round(a, 1) for a in actual],
                     target_counts_s=list(self.target), encoder_forward=ok, user_forward=seen,
                     problems=[] if ok and seen else ["chiều quay hoặc encoder không khớp"])
        self.events.append(event)
        if event["problems"]:
            raise BenchError("chiều quay sai: dừng thử, không chạy tiếp")
        return event

    def watchdog(self):
        reference, _ = self.drive(1.2)
        samples = self.settle()   # stop sending V; keep reading
        metrics = stop_metrics(samples, reference)
        problems = judge("watchdog", metrics, ("DISARMED", "WATCHDOG"))
        if metrics["state_ms"] is not None and metrics["state_ms"] < WATCHDOG_MIN_MS:
            problems.append(f"watchdog sớm {metrics['state_ms']} ms < {WATCHDOG_MIN_MS} ms sau lệnh cuối")
        event = dict(kind="watchdog", **metrics, problems=problems)
        self.events.append(event)
        return event

    def byte_stop(self, byte):
        self.drive(1.2)
        if self.link.last["state"] != "RUNNING":
            raise BenchError(f"xe không còn RUNNING trước khi gửi {NAMES[byte]}")
        t0 = self.link.esp_time(self.link.clock())
        self.link.write(byte.encode())
        samples = self.settle()
        metrics = stop_metrics(samples, t0)
        event = dict(kind=NAMES[byte], **metrics, problems=judge("byte", metrics, EXPECT[byte]))
        self.events.append(event)
        return event

    def estop_lock(self):
        """In ESTOP: ARM and V are ignored. After C: DISARMED, and V alone does not move."""
        link, problems = self.link, []
        self.events.append(dict(kind="estop_lock", problems=problems))  # kept even if C fails below
        start = (link.last["left"], link.last["right"])
        link.command("A")
        got = link.run(0.15)
        for _ in range(6):
            link.command("V", self.target)
            got += link.run(REFRESH_S)
        if any(s["state"] != "ESTOP" or s["pwm"] != [0, 0] for s in got):
            problems.append("ESTOP không khóa ARM/V")
        link.command("C")
        try:
            link.until(lambda s: s["state"] == "DISARMED" and s["reason"] == "CLEARED", 0.6, "C không xóa ESTOP")
        except BenchError as error:
            problems.append(str(error))
            raise
        link.until(lambda s: True, 0.2, "không có mẫu mới sau C")
        got = []
        for _ in range(6):
            link.command("V", self.target)
            got += link.run(REFRESH_S)
        got += link.run(0.3)
        if any(s["state"] != "DISARMED" or s["pwm"] != [0, 0] for s in got):
            problems.append("sau C xe tự ARM hoặc chạy khi chưa có A")
        if {(s["left"], s["right"]) for s in got} - {start}:
            problems.append("bánh quay khi đang khóa")
        return self.events[-1]

    def sequence(self, repeats=3):
        self.idle_check()
        self.say("1/5 Chiều quay (0,8 s)…")
        self.direction()
        self.say(f"2/5 Watchdog ×{repeats}…")
        for _ in range(repeats):
            self.watchdog()
        for step, byte in ((3, "^"), (4, "~")):
            self.say(f"{step}/5 {NAMES[byte].upper()} ×{repeats}…")
            for _ in range(repeats):
                self.byte_stop(byte)
        self.say(f"5/5 ESTOP ×{repeats} + khóa ESTOP…")
        for index in range(repeats):
            self.byte_stop("!")
            if index == 0:
                self.estop_lock()
            else:
                self.link.command("C")
                self.link.until(lambda s: s["state"] == "DISARMED", 0.6, "C không xóa ESTOP")
        self.active = False
        return self.verdict()

    def verdict(self):
        i2c_errors = sum(1 for s in self.link.samples if any(s.get("motor_i2c") or (0, 0)))
        problems = [f"{e['kind']}: {p}" for e in self.events for p in e["problems"]]
        if i2c_errors:
            problems.append(f"{i2c_errors} mẫu có lỗi I2C động cơ")
        maxima = {k: max((s.get(k) or 0 for s in self.link.samples), default=0) for k in ("i2c_max_us", "imu_max_us")}
        drops = [s["drop"] for s in self.link.samples if "drop" in s]
        maxima["dropped_lines"] = drops[-1] - drops[0] if drops else None
        if drops and drops[-1] != drops[0]:
            problems.append(f"firmware bỏ {drops[-1] - drops[0]} dòng lệnh (hàng đợi đầy)")
        maxima["bus_recovery"] = next((s["bus"] for s in reversed(self.link.samples) if "bus" in s), None)
        return dict(firmware=self.link.session.firmware, target_counts_s=list(self.target), **maxima,
                    peak_pwm=max((max(map(abs, s["pwm"])) for s in self.link.samples), default=0),
                    events=self.events, motor_i2c_error_samples=i2c_errors,
                    control_timing_faults=sum(1 for s in self.link.samples if s["reason"] == "CONTROL_TIMING"),
                    ok=not problems, problems=problems)


def finish(link, aborted):
    """Leave the ESP32 safe. Abort: ESTOP, then (wheels still) clear to DISARMED so app.py can
    take over; DISARMED never moves without a new ARM. Normal end: DISARM."""
    try:
        link.write(b"!!!" if aborted else b"~")
        link.resume()
        samples = link.run(0.5)
        if aborted and samples and samples[-1]["state"] == "ESTOP" and len(
                {(s["left"], s["right"]) for s in samples[-STILL_SAMPLES:]}) == 1:
            link.command("C")
            link.run(0.2)
    except (BenchError, OSError):
        pass


def summary_lines(result):
    lines = []
    for e in result["events"]:
        if "still_ms" in e:
            lines.append(f"  {e['kind']:9} state {e['state_ms']} · PWM0 {e['pwm0_ms']} · ACK0 {e['ack0_ms']} · "
                         f"bánh dừng {e['still_ms']} ms  {'OK' if not e['problems'] else 'FAIL ' + '; '.join(e['problems'])}")
        else:
            lines.append(f"  {e['kind']:9} {'OK' if not e['problems'] else 'FAIL ' + '; '.join(e['problems'])}")
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--wheels-lifted", action="store_true", required=True,
                        help="xác nhận xe đã kê, hai bánh không chạm gì")
    parser.add_argument("--plug-cutoff", action="store_true", required=True,
                        help="xác nhận tay luôn sẵn ở giắc pin động cơ để rút khi cần")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--speed", type=float, default=SPEED_MPS)
    args = parser.parse_args(argv)
    if not 1 <= args.repeats <= 5:
        parser.error("--repeats 1..5")
    if not 0.03 <= args.speed <= MAX_SPEED_MPS:
        parser.error(f"--speed 0.03..{MAX_SPEED_MPS} m/s")
    if not ESP32_PORT.resolve(strict=False).is_char_device():
        parser.error(f"không thấy ESP32 tại {ESP32_PORT}")
    if input("Giắc pin ĐỘNG CƠ đang RÚT ra? Gõ đúng 'DA RUT' rồi Enter: ").strip() != "DA RUT":
        return 2
    import serial
    path = ROOT / "diagnostics/results" / f"bench_motor.{datetime.now():%Y%m%d_%H%M%S}"
    path.mkdir(parents=True)
    link = bench = result = None
    try:
        with serial.Serial(str(ESP32_PORT), 115200, timeout=0, write_timeout=.02, exclusive=True) as port:
            port.reset_input_buffer()
            link = Link(port)
            link.connect()
            link.clear_latched()  # motor power is unplugged here (DA RUT)
            if link.last["state"] != "DISARMED" or link.last["pwm"] != [0, 0]:
                raise BenchError(f"ESP32 không ở DISARMED/PWM 0: {link.last['state']}")
            print(f"ESP32 {link.session.firmware}, DISARMED. Mục tiêu {wheel_speed(args.speed)} counts/s "
                  f"(≈{args.speed} m/s ở bánh).")
            bench = Bench(link, speed=args.speed)
            answer = input("Xe đã kê, hai bánh quay tự do. CẮM giắc pin động cơ, đặt tay sẵn ở giắc.\n"
                           "Thấy bất thường thì RÚT GIẮC NGAY. Gõ đúng 'BAT DAU' rồi Enter: ")
            if answer.strip() != "BAT DAU":
                raise BenchError("người dùng hủy")
            link.resume()
            try:
                result = bench.sequence(args.repeats)
            finally:
                finish(link, aborted=result is None)
    except (BenchError, OSError, KeyboardInterrupt) as error:
        print(f"\nDỪNG: {error or 'người dùng hủy'}. Đã gửi ESTOP. RÚT giắc pin động cơ.", file=sys.stderr)
        if bench:
            partial = bench.verdict()
            partial.update(ok=False, aborted=str(error) or "KeyboardInterrupt")
            (path / "result.json").write_text(json.dumps(partial, indent=2, ensure_ascii=False))
            print("\n".join(summary_lines(partial)))
        print(f"Kết quả: {path}")
        return 2
    finally:
        if link:
            (path / "samples.jsonl").write_text("".join(json.dumps(s) + "\n" for s in link.samples))
            (path / "host_io.jsonl").write_text("".join(json.dumps(e) + "\n" for e in link.log))
    (path / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print("\nRÚT giắc pin động cơ.\n" + "\n".join(summary_lines(result)))
    print(f"  I2C động cơ dài nhất {result['i2c_max_us']} µs · IMU {result['imu_max_us']} µs · PWM đỉnh {result['peak_pwm']} %")
    print(f"  Dòng lệnh bị bỏ: {result['dropped_lines']} · khôi phục bus I2C lúc khởi động: {result['bus_recovery']} xung")
    print(f"\n{'PASS_HARDWARE_BENCH' if result['ok'] else 'FAIL'} · Kết quả: {path}")
    print("Đây là bằng chứng cho Checkpoint B, CHƯA phải phê duyệt chạy động cơ.")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
