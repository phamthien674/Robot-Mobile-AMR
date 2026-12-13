from collections import deque


class WheelSpeed:
    """Estimate signed RPM from a short window of encoder samples."""

    def __init__(self):
        self.samples = deque(maxlen=32)
        self.settings = None
        self.elapsed_us = 0

    def clear(self):
        self.samples.clear()

    def update(self, tick, left, right, counts, signs):
        settings = (*counts, *signs)
        if settings != self.settings:
            self.clear()
            self.settings = settings
        if self.samples:
            delta = (tick - self.samples[-1][0]) & 0xffffffff
            if not 0 < delta <= 250000:
                self.clear()
            else:
                self.elapsed_us += delta
        if not self.samples:
            self.elapsed_us = 0
        self.samples.append((tick, self.elapsed_us, left, right))
        while len(self.samples) > 1 and self.elapsed_us - self.samples[1][1] >= 200000:
            self.samples.popleft()
        _, start, old_left, old_right = self.samples[0]
        dt = (self.elapsed_us - start) / 1e6
        if dt < 0.18:
            return None, None
        result = []
        for new, old, cpr, sign in zip((left, right), (old_left, old_right), counts, signs):
            delta = ((new - old + 2**31) % 2**32) - 2**31
            result.append(60 * delta * sign / (cpr * dt) if cpr > 0 else None)
        return tuple(result)
