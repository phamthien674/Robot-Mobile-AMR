"""Protocol allowlist and regression for modeled timing evidence, no hardware."""
import csv
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stage_02"))
from test_regression import FIRMWARE, Session, reply

EVIDENCE = Path(os.environ["DOAN_VERIFY_RESULTS"])


class VerifyEvidence(unittest.TestCase):
    def test_motion_allowlist_is_exact(self):
        for fw in ("doan-drive-2.0", "doan-drive-2.0.1", "doan-drive-2.0.2",
                   FIRMWARE, "unverified-iot"):
            with self.subTest(fw=fw):
                link = Session()
                link.query(1.)
                allowed = link.reply(reply(link, fw=fw), 1.01)
                self.assertEqual(allowed, fw != "unverified-iot")
                self.assertFalse(link.motion_supported)
                self.assertIsNone(link.command("A", 1.02, reference=0))
                self.assertIsNone(link.command("V", 1.02, (1., 1.), reference=0))
                # Exercise the exact-match path using a mock approval, without hardware.
                with patch("serial_protocol.MOTION_APPROVED_FIRMWARE", (FIRMWARE,)):
                    self.assertEqual(link.motion_supported, fw == FIRMWARE)
                    self.assertEqual(bool(link.command("A", 1.02, reference=0)), fw == FIRMWARE)
                    self.assertEqual(bool(link.command("V", 1.02, (1., 1.), reference=0)), fw == FIRMWARE)

    def test_entry_matrix_has_exact_timings_and_preserves_failures(self):
        old = EVIDENCE / "deadline_matrix_2.0.1.csv"
        new = EVIDENCE / "deadline_matrix_2.0.2.csv"
        self.assertEqual(old.read_bytes(), new.read_bytes())
        with new.open(newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len(rows), 27)
        self.assertEqual({int(row["entry_us"]) for row in rows},
                         {140000, 150000, 155000, 160000, 175000, 195000, 199000, 200000, 201000})
        self.assertEqual(sum(row["stop_result"] == "FAIL_DEADLINE" for row in rows), 13)
        for row in rows:
            entry, duration, left, right, end = (int(row[key]) for key in
                                                  ("entry_us", "each_stop_us", "left_end_us",
                                                   "right_start_us", "right_end_us"))
            self.assertEqual(left, entry + duration)
            self.assertEqual(right, left)
            self.assertEqual(end, entry + 2 * duration)
            self.assertEqual(row["stop_result"] == "FAIL_DEADLINE", end > 200000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
