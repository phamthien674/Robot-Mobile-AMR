#!/usr/bin/env python3
import json
import math
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import serial
from serial.tools.list_ports import comports


def telemetry(line):
    try:
        data = json.loads(line)
        left, right, imu = data["left"], data["right"], data["imu"]
        if type(left) is not int or type(right) is not int:
            return None
        if imu is not None and (
            not isinstance(imu, list)
            or len(imu) != 6
            or not all(type(v) in (int, float) and math.isfinite(v) for v in imu)
        ):
            return None
        return left, right, imu
    except (ValueError, TypeError, KeyError, OverflowError):
        return None


class RobotControl:
    def __init__(self, root):
        self.root = root
        self.port = None
        self.buffer = bytearray()
        self.motion = None
        self.last_sample = float("-inf")
        self.last_send = 0
        root.title("DoAn Robot")
        root.minsize(620, 370)

        panel = ttk.Frame(root, padding=20)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Điều khiển robot", font=("TkDefaultFont", 19, "bold")).pack(anchor="w")
        connection = ttk.Frame(panel, padding=(0, 12))
        connection.pack(fill="x")
        self.devices = ttk.Combobox(connection, width=47, state="readonly")
        self.devices.pack(side="left", fill="x", expand=True)
        ttk.Button(connection, text="Làm mới", command=self.refresh).pack(side="left", padx=6)
        self.connect_button = ttk.Button(connection, text="Kết nối", command=self.toggle)
        self.connect_button.pack(side="left")

        self.status = tk.StringVar(value="Chưa kết nối")
        ttk.Label(panel, textvariable=self.status).pack(anchor="w")
        body = ttk.Frame(panel, padding=(0, 14))
        body.pack(fill="both", expand=True)
        drive = ttk.LabelFrame(body, text="Di chuyển", padding=10)
        drive.pack(side="left", fill="y", padx=(0, 12))
        self.direction_buttons = []
        for text, key, row, col in (
            ("Tiến", b"f", 0, 1), ("Trái", b"l", 1, 0),
            ("Phải", b"r", 1, 2), ("Lùi", b"b", 2, 1),
        ):
            button = ttk.Button(drive, text=text, width=7, state="disabled", takefocus=False)
            button.grid(row=row, column=col, padx=2, pady=2)
            button.bind("<ButtonPress-1>", lambda event, direction=key: self.start(direction))
            self.direction_buttons.append(button)
        ttk.Button(drive, text="Dừng", width=7, command=self.stop).grid(row=1, column=1)
        metrics = ttk.LabelFrame(body, text="Cảm biến", padding=12)
        metrics.pack(side="left", fill="both", expand=True)
        self.values = []
        for row, label in enumerate(("Encoder trái / phải", "Gia tốc X / Y / Z (g)", "Con quay X / Y / Z (°/s)")):
            value = tk.StringVar(value="—")
            self.values.append(value)
            ttk.Label(metrics, text=label).grid(row=row * 2, column=0, sticky="w")
            ttk.Label(metrics, textvariable=value, font=("TkFixedFont", 11)).grid(
                row=row * 2 + 1, column=0, sticky="w", pady=(2, 10)
            )

        root.bind_all("<ButtonRelease-1>", self.on_release)
        root.bind("<FocusOut>", self.on_focus_out)
        root.bind("<Unmap>", lambda event: self.stop() if event.widget == root else None)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.poll()

    def refresh(self):
        stable = sorted(Path("/dev/serial/by-id").glob("*"))
        covered = {str(path.resolve()) for path in stable}
        devices = [str(path) for path in stable]
        devices.extend(port.device for port in comports() if port.device not in covered)
        self.devices["values"] = devices
        if self.devices.get() not in devices:
            self.devices.set("")

    def toggle(self):
        if self.port:
            self.disconnect("Đã ngắt kết nối")
            return
        if not self.devices.get():
            self.status.set("Chọn cổng USB của ESP32")
            return
        try:
            self.port = serial.Serial(self.devices.get(), 115200, timeout=0, write_timeout=0.05, exclusive=True)
        except (OSError, serial.SerialException) as error:
            self.status.set(str(error))
            return
        self.buffer.clear()
        self.last_sample = float("-inf")
        self.connect_button.configure(text="Ngắt kết nối")
        self.status.set("Đang chờ dữ liệu ESP32")

    def send(self, command):
        if self.port:
            try:
                if self.port.write(command) != len(command):
                    self.disconnect("Gửi lệnh không đầy đủ", send_stop=False)
            except (OSError, serial.SerialException) as error:
                self.disconnect(str(error), send_stop=False)

    def fresh(self):
        return self.port is not None and time.monotonic() - self.last_sample < 1

    def start(self, direction):
        if self.fresh():
            self.motion = direction
            self.last_send = time.monotonic()
            self.send(direction)

    def stop(self):
        self.motion = None
        self.send(b"s")

    def on_release(self, _event):
        if self.motion:
            self.stop()

    def on_focus_out(self, _event):
        if self.motion:
            self.stop()

    def disconnect(self, message, send_stop=True):
        if send_stop and self.port:
            self.stop()
        if self.port:
            self.port.close()
        self.port = None
        self.motion = None
        self.connect_button.configure(text="Kết nối")
        self.status.set(message)
        for value in self.values:
            value.set("—")

    def poll(self):
        if self.port:
            try:
                self.buffer.extend(self.port.read(4096))
                lines = self.buffer.split(b"\n")
                self.buffer = lines.pop()
                if len(self.buffer) > 1024:
                    self.buffer.clear()
                for line in lines:
                    sample = telemetry(line)
                    if sample is None:
                        continue
                    left, right, imu = sample
                    self.last_sample = time.monotonic()
                    self.status.set("Đã kết nối" if imu is not None else "Đã kết nối · IMU không phản hồi")
                    self.values[0].set(f"{left} / {right}")
                    for value, offset in zip(self.values[1:], (0, 3)):
                        value.set(" / ".join(f"{n:.2f}" for n in imu[offset:offset + 3]) if imu is not None else "—")
            except (OSError, serial.SerialException) as error:
                self.disconnect(str(error))

        if not self.fresh():
            if self.motion:
                self.stop()
            if self.port and math.isfinite(self.last_sample):
                self.status.set("Mất dữ liệu ESP32")
                for value in self.values:
                    value.set("—")
        elif self.motion and time.monotonic() - self.last_send >= 0.1:
            self.last_send = time.monotonic()
            self.send(self.motion)

        for button in self.direction_buttons:
            button.state(["!disabled"] if self.fresh() else ["disabled"])
        self.root.after(25, self.poll)

    def close(self):
        self.disconnect("Đã ngắt kết nối")
        self.root.destroy()


if __name__ == "__main__":
    import sys

    if "--ros" in sys.argv:
        from ros_panel import launch_panel
        launch_panel()
    else:
        root = tk.Tk()
        RobotControl(root)
        root.mainloop()
