#!/usr/bin/env python3
"""TripDistance must not lose distance when the GUI misses telemetry samples (2026-12-06:
1.00 m push shown as 0.33 m with "Có đoạn thiếu dữ liệu encoder")."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "gui"))
from trip_distance import TripDistance  # noqa: E402

CPR, DIA = (451.75, 450.95), (0.065, 0.065)
PER_M = [c / (math.pi * d) for c, d in zip(CPR, DIA)]


def sample(t_s, metres, boot=1, session=7):
    return dict(boot=boot, session=session, us=int(t_s * 1e6) & 0xFFFFFFFF,
                left=int(round(-metres * PER_M[0])) & 0xFFFFFFFF, right=int(round(metres * PER_M[1])),
                wheel_counts=CPR, wheel_signs=(-1, 1), wheel_diameters=DIA)


def push(trip, times, speed=0.25):
    for t in times:
        trip.update(sample(t, speed * t))


class Trip(unittest.TestCase):
    def test_continuous_push(self):
        trip = TripDistance()
        push(trip, [i * 0.04 for i in range(101)])  # 4 s at 0.25 m/s
        self.assertAlmostEqual(trip.total[0], 1.0, delta=0.003)
        self.assertFalse(trip.interrupted or trip.lost)

    def test_missed_samples_are_bridged_by_cumulative_counts(self):
        trip = TripDistance()
        times = [i * 0.04 for i in range(101)]
        kept = [t for t in times if not 0.5 < t < 1.7 and not 2.2 < t < 3.3]  # two GUI stalls > 250 ms
        for t in kept:
            if t > 1.7 and t - 0.04 < 1.7:
                trip.interrupt()  # GUI saw stale data during the stall
            trip.update(sample(t, 0.25 * t))
        self.assertAlmostEqual(trip.total[0], 1.0, delta=0.003)
        self.assertTrue(trip.interrupted)
        self.assertFalse(trip.lost)

    def test_reboot_loses_unknown_distance(self):
        trip = TripDistance()
        push(trip, [i * 0.04 for i in range(26)])
        trip.update(sample(0.0, 0.0, boot=2))  # counters restart from zero
        trip.update(sample(0.04, 0.01, boot=2))
        self.assertTrue(trip.lost)
        self.assertAlmostEqual(trip.total[0], 0.25 + 0.01, delta=0.003)

    def test_implausible_jump_is_discarded(self):
        trip = TripDistance()
        push(trip, [0.0, 0.04])
        trip.update(sample(0.08, 5.0))  # 5 m in 40 ms
        self.assertTrue(trip.lost)
        self.assertLess(trip.total[0], 0.02)

    def test_out_of_order_sample_ignored(self):
        trip = TripDistance()
        push(trip, [0.0, 0.04, 0.08])
        trip.update(sample(0.04, 0.01))
        trip.update(sample(0.12, 0.03))
        self.assertAlmostEqual(trip.total[0], 0.03, delta=0.003)
        self.assertFalse(trip.lost)


if __name__ == "__main__":
    unittest.main(verbosity=2)
