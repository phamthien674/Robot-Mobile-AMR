"""Synthetic-only commissioning probe checks. No imports of pySerial."""
import json
import unittest

from probe_esp32 import exchange
from test_preparation import MockPort


class NoisyPort(MockPort):
    def read(self, length):
        packet = super().read(length)
        if not packet:
            return packet
        data = json.loads(packet)
        if data.get("type") == "sample" and data["seq"] == 2:
            old = dict(data, seq=1)
            backwards = dict(data, seq=0)
            bad_tick = dict(data, seq=3, us=0)
            stale = dict(data, seq=3, us=4_000_000)
            return (b'malformed\n' + b'x' * 769 + b'\n' +
                    b'\n'.join(json.dumps(row).encode() for row in (old, backwards, bad_tick, stale)) +
                    b'\n' + packet)
        return packet


class Probe03A(unittest.TestCase):
    def test_counts_and_sixty_second_window(self):
        port = NoisyPort()
        events = []
        exchange(port, 60., events.append, lambda: port.clock, port.advance)
        summary = events[-1]
        self.assertEqual(summary["outcome"], "PASS")
        self.assertEqual(summary["invalid_frames"], 2)
        self.assertEqual(summary["oversize_frames"], 1)
        self.assertEqual(summary["total_frames"], summary["samples"] + 6 +
                         sum(event["check"] == "challenge_verified" for event in events))
        self.assertEqual(summary["imu_null"], summary["samples"])
        self.assertEqual(summary["imu_available"], 0)
        windows = summary["rate_windows"]
        self.assertEqual([(row["start_s"], row["end_s"]) for row in windows],
                         [(start, start + 10) for start in range(0, 60, 10)])
        self.assertEqual(sum(row["samples"] for row in windows), summary["samples"])
        self.assertTrue(all(49. < row["hz"] <= 50.1 for row in windows))
        for key in ("duplicate_frames", "out_of_order_frames", "timestamp_errors", "stale_or_future_frames"):
            self.assertEqual(summary[key], 1, key)
        self.assertIn("DISARMED", summary["states"])
        self.assertGreaterEqual(summary["sample_window_s"], 59.97)
        self.assertAlmostEqual(summary["max_host_receive_gap_ms"], 40.)  # mock SYNC replaces one sample
        self.assertTrue(all(p.startswith((b"H,", b"P,")) for p in port.writes))

    def test_120_second_window_and_wire_evidence(self):
        port = NoisyPort()
        events = []
        exchange(port, 120., events.append, lambda: port.clock, port.advance)
        summary = events[-1]
        self.assertEqual(summary["outcome"], "PASS")
        self.assertEqual(len(summary["rate_windows"]), 12)
        self.assertEqual(summary["rate_windows"][-1]["end_s"], 120.)
        bad = [event for event in events if event["check"] == "invalid_frame"]
        self.assertEqual(len(bad), 2)
        self.assertEqual(bytes.fromhex(bad[0]["raw_hex"]), b"malformed")
        self.assertEqual(bad[0]["rx_bytes"], len(b"malformed\n"))
        self.assertEqual(bad[1]["kind"], "oversize")
        self.assertTrue(all(event["rx_bytes"] > 0 for event in events if event["check"] == "fresh_sample"))

    def test_reconnect_comparison(self):
        port = MockPort()
        events = []
        exchange(port, 1., events.append, lambda: port.clock, port.advance,
                 previous_boot=1, previous_session=77)
        status = next(e for e in events if e["check"] == "probe_reconnect_identity")
        self.assertFalse(status["boot_changed"])
        self.assertTrue(status["session_changed"])
        self.assertEqual(events[-1]["last_state"], "DISARMED")

    def test_fault_keeps_partial_summary_without_arm(self):
        port = MockPort(state="FAULT")
        events = []
        with self.assertRaisesRegex(RuntimeError, "FAULT"):
            exchange(port, 60., events.append, lambda: port.clock, port.advance)
        self.assertEqual(events[-1]["outcome"], "BLOCKED_OR_FAIL")
        self.assertEqual(events[-1]["states"], {"FAULT": 1})
        self.assertEqual(len(port.writes), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
