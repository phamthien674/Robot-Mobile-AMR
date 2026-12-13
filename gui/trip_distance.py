import math

# Firmware rejects encoder rates above this (drive_safety.h Limits::maxMeasured).
MAX_COUNTS_PER_S = 2400


class TripDistance:
    """Distance travelled from cumulative encoder counters.

    The counters are cumulative, so samples the GUI misses (busy event loop, dropped
    messages) cost nothing: the next sample of the same ESP32 boot/session carries the
    whole delta. Distance is only lost when the counters restart (new boot/session) or
    jump beyond what the wheel can physically do in the elapsed time.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.total = [0., 0., 0.]
        self.previous = None
        self.identity = None
        self.interrupted = False  # some samples were missed (distance bridged from counters)
        self.lost = False         # some distance could not be recovered

    def interrupt(self):
        # Stale data: keep the anchor so the next sample bridges the gap.
        if self.previous is not None:
            self.interrupted = True

    def update(self, sample):
        counts = sample.get("wheel_counts", (0, 0))
        diameters = sample.get("wheel_diameters", (0, 0))
        if not all(value > 0 and math.isfinite(value) for value in (*counts, *diameters)):
            if self.previous is not None:
                self.interrupted = self.lost = True
            self.previous = None
            return False
        identity = sample.get("boot"), sample.get("session")
        if identity != self.identity:
            if self.previous is not None:
                self.interrupted = self.lost = True
            self.previous, self.identity = None, identity
        current = sample["us"], sample["left"], sample["right"]
        previous = self.previous
        if previous is None:
            self.previous = current
            return True
        elapsed = (current[0] - previous[0]) & 0xffffffff
        if not 0 < elapsed < 2**31:
            return True  # duplicate or out-of-order sample: keep the newer anchor
        self.previous = current
        deltas = [((new - old + 2**31) % 2**32) - 2**31
                  for new, old in zip(current[1:], previous[1:])]
        limit = [cpr + MAX_COUNTS_PER_S * elapsed / 1e6 for cpr in counts]
        if any(abs(d) > bound for d, bound in zip(deltas, limit)):
            self.interrupted = self.lost = True
            return True
        if elapsed > 250000:
            self.interrupted = True
        left, right = (delta * sign * math.pi * diameter / cpr
                       for delta, sign, diameter, cpr in
                       zip(deltas, sample.get("wheel_signs", (1, 1)), diameters, counts))
        self.total[0] += abs((left + right) / 2)
        self.total[1] += abs(left)
        self.total[2] += abs(right)
        return True
