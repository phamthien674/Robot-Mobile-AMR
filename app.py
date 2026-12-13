#!/usr/bin/env python3
import sys
from pathlib import Path


def dashboard(args):
    import rclpy
    from PyQt6.QtWidgets import QApplication

    # A source checkout keeps widgets under gui; installed modules are siblings.
    sys.path.insert(0, str(Path(__file__).resolve().parent / "gui"))
    from qt_robot_panel import Panel

    rclpy.init(args=args)
    node = rclpy.create_node("robot_panel")
    try:
        app = QApplication([sys.argv[0]])
        app.setStyle("Fusion")
        app.setStyleSheet("""
            QMainWindow { background: #eef3f7; color: #142333; }
            QLabel#title { font-size: 24px; font-weight: bold; }
            QGroupBox { background: white; margin-top: 12px; padding: 12px 8px 8px; }
            QPushButton { padding: 8px; }
            QPushButton#stop { background: #a52132; color: white; font-weight: bold; }
        """)
        window = Panel(app, node, monitor_only=node.declare_parameter("monitor_only", False).value)
        window.show()
        return app.exec()
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def main():
    args = sys.argv[1:]
    if args[:1] == ["--dashboard-only"]:
        return dashboard(args[1:])
    root = Path(__file__).resolve().parent
    if not (root / "src/robot_bringup").is_dir() or args[:1] == ["--ros-args"]:
        return dashboard(args)

    if args in ([], ["--build-monitor"], ["--control"]):
        from monitor_launcher import run
        return run(root, build=args == ["--build-monitor"], control=args == ["--control"])
    print("Cách dùng: python3 app.py [--control | --build-monitor | --dashboard-only]", file=sys.stderr)
    return 0 if args in (["--help"], ["-h"]) else 2


if __name__ == "__main__":
    sys.exit(main())
