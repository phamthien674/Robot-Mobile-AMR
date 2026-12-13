import time
from datetime import datetime

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan


class LidarDiagnostic(Node):
    def __init__(self):
        super().__init__('lidar_diagnostic')

        self.last_rx = None
        self.last_wall = None
        self.last_stamp = None
        self.count = 0
        self.errors = 0
        self.max_gap = 0.0
        self.start = time.monotonic()

        self.sub = self.create_subscription(
            LaserScan,
            '/scan',
            self.callback,
            qos_profile_sensor_data
        )

        self.timer = self.create_timer(5.0, self.report)
        print("Monitoring /scan...", flush=True)

    def callback(self, msg):
        now = time.monotonic()
        wall = time.time()

        stamp = (
            msg.header.stamp.sec
            + msg.header.stamp.nanosec * 1e-9
        )

        self.count += 1

        if self.last_rx is not None:
            rx_gap = now - self.last_rx
            wall_gap = wall - self.last_wall
            stamp_gap = stamp - self.last_stamp

            self.max_gap = max(self.max_gap, rx_gap)

            if (rx_gap > 0.3
                    or abs(wall_gap - rx_gap) > 0.1
                    or stamp_gap > 0.3
                    or stamp_gap < 0):
                self.errors += 1

                print(
                    f"[GAP #{self.errors}] "
                    f"{datetime.now().isoformat()} "
                    f"RX={rx_gap:.3f}s "
                    f"WALL={wall_gap:.3f}s "
                    f"STAMP={stamp_gap:.3f}s",
                    flush=True
                )

        self.last_rx = now
        self.last_wall = wall
        self.last_stamp = stamp

    def report(self):
        elapsed = time.monotonic() - self.start
        age = (
            time.monotonic() - self.last_rx
            if self.last_rx is not None else float('inf')
        )

        print(
            f"[STATUS] Time={elapsed:.1f}s "
            f"Scans={self.count} "
            f"Avg={self.count / max(elapsed, 0.001):.2f}Hz "
            f"Gaps={self.errors} "
            f"MaxGap={self.max_gap:.3f}s "
            f"Age={age:.3f}s",
            flush=True
        )


def main():
    rclpy.init()
    node = LidarDiagnostic()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.report()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
