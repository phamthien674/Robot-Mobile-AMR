"""Versioned USB framing, session freshness and strict telemetry validation."""
import json
import math
import secrets

VERSION = 2
FIRMWARE = "doan-drive-2.0.9"
MONITOR_ONLY_FIRMWARE = "doan-drive-2.0"
KNOWN_FIRMWARE_VERSIONS = (
    MONITOR_ONLY_FIRMWARE, "doan-drive-2.0.1", "doan-drive-2.0.2", "doan-drive-2.0.3", "doan-drive-2.0.4",
    "doan-drive-2.0.5", "doan-drive-2.0.6", "doan-drive-2.0.7", "doan-drive-2.0.8", FIRMWARE,
    # Shared-board build: Robot 2.0.4 control code + IoT vibration monitoring.
    "doan-drive-2.1.0-iot",
)
# Bench test 2026-12-06: owner approved 2.0.8 for manual wheel-lifted tests (backup: motion_unlock.20261206_191153).
# 2026-12-07: owner asked for full motor power on the loaded robot; 2.0.9 raises the wheel cap to
# 0.60 m/s and relaxes the stall fault. The bridge's speed caps now exceed 2.0.8's 0.25 m/s, so
# only 2.0.9 may drive (2.0.8 stays known, monitor-only). Backup: fw_2_0_9.20261207_002741.
MOTION_APPROVED_FIRMWARE = (FIRMWARE,)
MASK = 0xffffffff
FRAME_LIMIT = 768
MAX_SAMPLE_AGE_S = .12
MAX_REPLY_RTT_S = .08
SYNC_PERIOD_S = 2.
MAX_SYNC_AGE_S = 6.
CLOCK_DRIFT = .001
STATES = {"DISARMED", "ARMED", "RUNNING", "ESTOP", "FAULT"}
REASONS = {"BOOT", "SESSION", "MANUAL", "WATCHDOG", "ESTOP", "CLEARED",
           "LEFT_ENCODER_OR_STALL", "RIGHT_ENCODER_OR_STALL", "MOTOR_I2C",
           "CONTROL_TIMING", "NONE"}


# Plain-text log lines of ESP32_Robot_Left_IoT. The board is shared between both projects.
IOT_MARKERS = (b"VIB DROP", b"| RPM L:", b"MKE-M18 detected", b"VIB MPU")


def foreign_firmware(line):
    """Name a known non-Robot firmware from a line that is not a v2 frame."""
    return "iot" if any(marker in line for marker in IOT_MARKERS) else None


def uint32(value):
    return type(value) is int and 0 <= value <= MASK


def int32(value):
    return type(value) is int and -(1 << 31) <= value < 1 << 31


def delta32(new, old):
    return ((new - old + (1 << 31)) & MASK) - (1 << 31)


def bounded_numbers(values, limits):
    return isinstance(values, list) and len(values) == len(limits) and all(
        type(value) in (float, int) and abs(value) <= limit
        for value, limit in zip(values, limits)
    )


def unique_object(pairs):
    data = dict(pairs)
    if len(pairs) != len(data):
        raise ValueError("duplicate JSON field")
    return data


def no_constant(value):
    raise ValueError(f"non-finite JSON constant: {value}")


def parse(line):
    if not 0 < len(line) <= FRAME_LIMIT:
        return None
    try:
        data = json.loads(line.decode("ascii"), object_pairs_hook=unique_object, parse_constant=no_constant)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or type(data.get("v")) is not int:
        return None
    kind = data.get("type")
    if not all(uint32(data.get(name)) for name in ("us", "session", "boot")):
        return None
    if not data["session"] or not data["boot"]:
        return None
    if kind in ("hello", "sync"):
        if uint32(data.get("challenge")) and isinstance(data.get("fw"), str):
            return data
        return None
    if kind != "sample" or data["v"] != VERSION:
        return None
    if not all(uint32(data.get(k)) for k in ("seq", "arm_seq")) or not all(int32(data.get(k)) for k in ("left", "right")):
        return None
    imu = data.get("imu")
    if "imu" not in data or (imu is not None and not bounded_numbers(imu, (2.01,) * 3 + (251.,) * 3)):
        return None
    if not isinstance(data.get("state"), str) or data["state"] not in STATES:
        return None
    if not isinstance(data.get("reason"), str) or data["reason"] not in REASONS:
        return None
    # 2.0.9 wheel cap: .60 m/s = ~1327 counts/s (650 was 2.0.8's .25 m/s plus margin; a
    # 2.0.9 sample above it was dropped as invalid and the bridge disarmed mid-drive).
    if not bounded_numbers(data.get("target"), (1400., 1400.)):
        return None
    if not bounded_numbers(data.get("actual"), (2400., 2400.)):
        return None
    if not bounded_numbers(data.get("integral"), (1e5, 1e5)):
        return None
    pwm = data.get("pwm")
    if not bounded_numbers(pwm, (100, 100)) or any(type(value) is not int for value in pwm):
        return None
    ack, result = data.get("motor_ack_pwm"), data.get("motor_i2c")
    if "motor_ack_pwm" in data or "motor_i2c" in data:
        if (not isinstance(ack, list) or len(ack) != 2 or
                any(x is not None and (type(x) is not int or abs(x) > 100) for x in ack) or
                not isinstance(result, list) or len(result) != 2 or
                any(type(x) is not int or not -1 <= x <= 5 for x in result)):
            return None
    # 2.0.6+ diagnostics: CONTROL_TIMING cause and longest I2C times since ARM.
    if "ct" in data and (type(data["ct"]) is not int or not 0 <= data["ct"] <= 4 or
                         not uint32(data.get("i2c_max_us")) or not uint32(data.get("imu_max_us"))):
        return None
    # 2.0.8+: command lines dropped (queue full) and I2C bus recovery at boot (-1 = SDA stuck).
    if "drop" in data and not uint32(data["drop"]):
        return None
    if "bus" in data and (type(data["bus"]) is not int or not -1 <= data["bus"] <= 9):
        return None
    return data


class LineReader:
    def __init__(self):
        self.buffer = bytearray()
        self.discard = False

    def feed(self, chunk):
        for byte in chunk:
            if byte == 10:
                if self.buffer and not self.discard:
                    yield bytes(self.buffer)
                self.buffer.clear()
                self.discard = False
            elif not self.discard:
                if len(self.buffer) < FRAME_LIMIT:
                    self.buffer.append(byte)
                else:
                    self.buffer.clear()
                    self.discard = True


class Session:
    def __init__(self):
        self.boot = self.id = None
        self.firmware = None
        self.sequence = self.tick = None
        self.anchor = None
        self.pending = None
        self.incompatible = False
        self.command_sequence = 0

    @property
    def motion_supported(self):
        return self.firmware in MOTION_APPROVED_FIRMWARE

    def query(self, now):
        if self.incompatible:
            return None
        if self.pending and now - self.pending[2] < .25:
            return None
        if self.anchor and not self.pending and now - self.anchor[2] < SYNC_PERIOD_S:
            return None
        kind = "sync" if self.id is not None else "hello"
        challenge = secrets.randbelow(MASK) + 1
        self.pending = (kind, challenge, now)
        if kind == "hello":
            return f"H,{VERSION},{challenge}\n"
        return f"P,{self.id},{challenge}\n"

    def reply(self, data, now):
        if not self.pending:
            return False
        kind, challenge, sent = self.pending
        if (data["type"], data["challenge"]) != (kind, challenge):
            return False
        if now - sent > MAX_REPLY_RTT_S or now < sent:
            return False
        if data["v"] != VERSION or data["fw"] not in KNOWN_FIRMWARE_VERSIONS:
            self.incompatible = True
            return False
        if kind == "sync" and (data["session"] != self.id or data["boot"] != self.boot or
                               data["fw"] != self.firmware):
            return False
        self.id, self.boot = data["session"], data["boot"]
        self.firmware = data["fw"]
        self.anchor = data["us"], sent, now
        # The firmware answers a SYNC in place of one 25 Hz sample, so the sample gap
        # doubles to ~80 ms. Plus the USB/IP round trip (20-40 ms under WSL), the newest
        # sample tick then briefly exceeded MAX_SAMPLE_AGE_S and the bridge dropped the
        # link and disarmed mid-drive. The reply tick is an equally genuine firmware
        # time from this session, so it also serves as the freshest reference.
        if kind == "sync" and (self.tick is None or delta32(data["us"], self.tick) > 0):
            self.tick = data["us"]
        self.pending = None
        return True

    def fresh_tick(self, tick, now):
        if self.anchor is None:
            return False
        reference, sent, received = self.anchor
        elapsed = now - received
        if not 0 <= elapsed <= MAX_SYNC_AGE_S:
            return False
        firmware_elapsed = delta32(tick, reference) / 1e6
        uncertainty = CLOCK_DRIFT * abs(firmware_elapsed) + .002
        earliest = sent + firmware_elapsed - uncertainty
        latest = received + firmware_elapsed + uncertainty
        # Require worst-case age and rule out a tick that could only be in the future.
        return earliest <= now and latest >= now - MAX_SAMPLE_AGE_S and now - earliest <= MAX_SAMPLE_AGE_S

    def reference_at(self, issued):
        """Newest firmware tick that the ESP32 surely had passed at monotonic time `issued`.

        The anchor tick was taken somewhere in [sent, received]; counting forward from
        `received` with the drift bound and a 2 ms margin never lands ahead of the real
        firmware clock, so the ESP32 never sees a command as younger than it is. Unlike
        the newest sample tick, it carries no 40-80 ms sample-period lag.
        """
        if self.anchor is None:
            return None
        reference, _, received = self.anchor
        elapsed = issued - received
        elapsed *= (1 - CLOCK_DRIFT) if elapsed >= 0 else (1 + CLOCK_DRIFT)
        return (reference + math.floor((elapsed - .002) * 1e6)) & MASK

    def accept_sample(self, data, now):
        if self.id is None or (data["session"], data["boot"]) != (self.id, self.boot):
            return False
        if self.sequence is not None and (delta32(data["seq"], self.sequence) <= 0 or
                                          delta32(data["us"], self.tick) <= 0):
            return False
        if not self.fresh_tick(data["us"], now):
            return False
        self.sequence, self.tick = data["seq"], data["us"]
        return True

    def command(self, op, now, pair=None, reference=None):
        if op in ("A", "V") and not self.motion_supported:
            return None
        tick = self.tick if reference is None else reference
        if self.id is None or tick is None or not self.fresh_tick(tick, now):
            return None
        self.command_sequence = (self.command_sequence + 1) & MASK
        line = f"{op},{self.id},{self.command_sequence},{tick}"
        if pair is not None:
            line += f",{pair[0]:.3f},{pair[1]:.3f}"
        return line + "\n"
