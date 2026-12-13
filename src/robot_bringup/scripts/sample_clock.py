class SampleClock:
    """Align ESP32 microsecond ticks to ROS time without stamping a batch at once."""

    mask = 0xffffffff
    max_interval_us = 250_000

    def __init__(self):
        self.tick = None
        self.stamp = None
        self.arrival = None

    def stamp_batch(self, samples, arrival_ns):
        if not samples:
            return []
        clock_reset = self.arrival is not None and arrival_ns < self.arrival
        last_stamp = None if clock_reset else self.stamp
        anchor = last_stamp
        previous = None if clock_reset else self.tick
        elapsed = 0
        segment = []
        reset = anchor is None
        for sample in samples:
            tick = sample["us"]
            if previous is not None:
                delta = (tick - previous) & self.mask
                if delta == 0:
                    continue
                if delta > self.max_interval_us:
                    # Drop the earlier segment when the ESP32 starts a new epoch.
                    segment.clear()
                    elapsed = 0
                    anchor = None
                    reset = True
                else:
                    elapsed += delta * 1000
            previous = tick
            segment.append((sample, elapsed))
        if not segment:
            return []

        predicted_end = anchor + elapsed if anchor is not None else arrival_ns
        end = min(predicted_end, arrival_ns)
        if arrival_ns - end > self.max_interval_us * 1000:
            end = arrival_ns
            reset = True
        stamped = []
        for sample, offset in segment:
            stamp = end - elapsed + offset
            if stamp < 0 or (last_stamp is not None and stamp <= last_stamp):
                reset = True
                continue
            stamped.append((sample, stamp, reset))
            last_stamp = stamp
            reset = False
        if stamped:
            self.tick = stamped[-1][0]["us"]
            self.stamp = stamped[-1][1]
            self.arrival = arrival_ns
        return stamped
