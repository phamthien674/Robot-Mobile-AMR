#!/usr/bin/env python3
"""Điều khiển xe bằng phím trong terminal (chạy trên máy xe, qua SSH).

Giữ phím mũi tên (hoặc W/S/A/D) để chạy; nhả phím thì xe dừng sau tối đa
~0,6 s. Lệnh được tạo ngay trên máy xe, nên không phụ thuộc X11 qua mạng.
Nếu SSH rớt, phím ngừng tới và xe tự dừng; watchdog 200 ms của ESP32 vẫn giữ.

  m  ARM tay      x  DISARM      Space  dừng      q / Ctrl+C  thoát (DISARM)
"""
import json
import select
import sys
import termios
import time
import tty

import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from std_msgs.msg import String

FIRST_HOLD = 0.6    # chờ hết độ trễ tự lặp phím đầu tiên của terminal
REPEAT_HOLD = 0.25  # giữa các lần tự lặp phím sau đó
PERIOD = 0.02  # same 20 ms resend as the GUI: keeps commands inside the bridge's 120 ms freshness budget over USB/IP

KEYS = {"\x1b[A": "f", "\x1b[B": "b", "\x1b[D": "l", "\x1b[C": "r",
        "w": "f", "s": "b", "a": "l", "d": "r"}
NAMES = {"f": "TIẾN", "b": "LÙI", "l": "QUAY TRÁI", "r": "QUAY PHẢI", None: "dừng"}


def main():
    rclpy.init()
    node = rclpy.create_node("teleop_keys")
    pub = node.create_publisher(String, "/robot/command",
                                QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
    safety = {}

    def on_safety(msg):
        try:
            safety.update(json.loads(msg.data))
        except ValueError:
            pass

    node.create_subscription(String, "/robot/safety_state", on_safety,
                             QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))

    def send(request):
        if request in ("s", "disarm"):
            pub.publish(String(data=request))
            return
        session = safety.get("session")
        if session is not None:
            pub.publish(String(data=f"{request}:{session}:{time.monotonic_ns()}"))

    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    tty.setcbreak(fd)
    direction, deadline, last_send, last_status = None, 0.0, 0.0, ""
    print(__doc__)
    try:
        while True:
            rclpy.spin_once(node, timeout_sec=0)
            ready, _, _ = select.select([sys.stdin], [], [], 0.02)
            now = time.monotonic()
            if ready:
                key = sys.stdin.read(1)
                if key == "\x1b":
                    key += sys.stdin.read(2)
                key = key.lower() if len(key) == 1 else key
                if key == "q":
                    break
                if key == "m":
                    send("arm_manual")
                elif key == "x":
                    direction = None
                    send("disarm")
                elif key == " ":
                    direction = None
                    send("s")
                elif key in KEYS:
                    new = KEYS[key]
                    deadline = now + (REPEAT_HOLD if new == direction else FIRST_HOLD)
                    if new != direction:
                        direction = new
                        last_send = 0.0
            if direction and now > deadline:
                direction = None
                send("s")
            armed = safety.get("connected") and safety.get("mode") == "manual" and \
                safety.get("state") in ("ARMED", "RUNNING")
            if direction and not armed:
                direction = None
            if direction and now - last_send >= PERIOD:
                send(direction)
                last_send = now
            status = (f"ESP32 {safety.get('state')} · {safety.get('reason')} · "
                      f"mode={safety.get('mode')} · lệnh: {NAMES[direction]}")
            if status != last_status:
                print("\r" + status.ljust(70), end="", flush=True)
                last_status = status
    except KeyboardInterrupt:
        pass
    finally:
        send("s")
        send("disarm")
        time.sleep(0.1)
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        print("\nĐã dừng và DISARM.")
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
