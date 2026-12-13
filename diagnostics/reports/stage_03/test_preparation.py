import csv
import io
import json
import unittest
import yaml

from normalize_capture import FIELDS, ROOT, normalize
from probe_esp32 import exchange

WHEELS = yaml.safe_load((ROOT / "src/robot_bringup/config/robot.yaml").read_text())["wheels"]


class MockPort:
    def __init__(self, firmware="doan-drive-2.0", state="DISARMED"):
        self.clock = 0.
        self.firmware = firmware
        self.state = state
        self.sequence = 0
        self.link = False
        self.writes = []
        self.reply = None

    def write(self, packet):
        self.writes.append(packet)
        kind, _, challenge = packet.decode().strip().split(",")
        assert kind in ("H", "P")
        self.reply = dict(v=2, boot=1, session=2, us=round(self.clock * 1e6),
                          challenge=int(challenge), fw=self.firmware,
                          type="hello" if kind == "H" else "sync")
        self.link = True
        return len(packet)

    def read(self, _length):
        if self.reply:
            result, self.reply = self.reply, None
        elif self.link and round(self.clock * 1000) % 20 == 0:
            self.sequence += 1
            result = dict(type="sample", v=2, boot=1, session=2, seq=self.sequence,
                          us=round(self.clock * 1e6), left=0, right=0, imu=None,
                          arm_seq=0, state=self.state, reason="SESSION", target=[0, 0],
                          actual=[0, 0], pwm=[0, 0], integral=[0, 0])
        else:
            return b""
        return json.dumps(result).encode() + b"\n"

    def advance(self, seconds):
        self.clock += seconds


def row(**overrides):
    return dict(boot="1", session="2", seq="1", us="20000", left_count="0", right_count="0",
                state="DISARMED", reason="SESSION", target_left_counts_s="0",
                target_right_counts_s="0", actual_left_counts_s="450.6", actual_right_counts_s="494.8",
                left_rpm="60", right_rpm="60", left_pwm="0", right_pwm="0", left_integral="0",
                right_integral="0", main_imu_verified="False", ax_g="", ay_g="", az_g="1",
                gx_deg_s="", gy_deg_s="", gz_deg_s="", **overrides)


class Preparation(unittest.TestCase):
    def test_probe_hello_sync_without_motion_bytes(self):
        port = MockPort()
        evidence = []
        self.assertGreater(exchange(port, 3., evidence.append, lambda: port.clock, port.advance), 100)
        self.assertTrue(port.writes[0].startswith(b"H,2,"))
        self.assertTrue(port.writes[1].startswith(b"P,2,"))
        self.assertTrue(all(packet.startswith((b"H,", b"P,")) for packet in port.writes))
        self.assertAlmostEqual(evidence[-1]["observed_hz"], 50.)

    def test_probe_reports_incompatible_build(self):
        port = MockPort(firmware="test-incompatible")
        with self.assertRaisesRegex(RuntimeError, "Unexpected firmware"):
            exchange(port, .2, lambda _: None, lambda: port.clock, port.advance)

    def test_probe_reports_fault_with_no_attempt_to_clear(self):
        port = MockPort(state="FAULT")
        with self.assertRaisesRegex(RuntimeError, "FAULT"):
            exchange(port, .2, lambda _: None, lambda: port.clock, port.advance)
        self.assertEqual(len(port.writes), 1)
        self.assertTrue(port.writes[0].startswith(b"H,2,"))

    def test_normalization_wrap_schema_and_unavailable_values(self):
        a = row()
        a.update(seq=str(0xffffffff), us=str(0xfffff000), left_count=str(2**31 - 1))
        b = row()
        b.update(seq="0", us=str(0x4000), left_count=str(-2**31))
        data = list(normalize([a, b], "synthetic_only", "", WHEELS))
        self.assertAlmostEqual(data[1]["sample_dt_s"], .02048)
        self.assertEqual(data[1]["left_delta_count"], 1)
        self.assertEqual(data[1]["right_measured_rpm"], 60)
        self.assertTrue(data[1].keys() <= set(FIELDS))
        stream = io.StringIO()
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(data)
        stream.seek(0)
        last = list(csv.DictReader(stream))[-1]
        for field in ("timestamp_ros_ns", "timestamp_monotonic_ns", "az_g", "supply_v", "supply_a"):
            self.assertEqual(last[field], "")

    def test_normalization_rejects_mixed_session_duplicates_and_gaps_are_segmented(self):
        a, b = row(), row()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(normalize([a, b], "synthetic_only", "", WHEELS))
        b.update(boot="2")
        with self.assertRaisesRegex(ValueError, "one boot/session"):
            list(normalize([a, b], "synthetic_only", "", WHEELS))
        b.update(boot="1", seq="3", us="60000")
        last = list(normalize([a, b], "synthetic_only", "", WHEELS))[-1]
        self.assertEqual(last["missing_frames"], 1)
        self.assertNotIn("sample_dt_s", last)


if __name__ == "__main__":
    unittest.main(verbosity=2)
