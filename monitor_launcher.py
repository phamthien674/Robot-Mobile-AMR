"""Prepare and start the workspace's read-only motor-control profile."""
import fcntl
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys

PORTS = {
    "ROBOT_ESP_PORT": ("esp_port", "5CF7072537"),
    "ROBOT_LIDAR_PORT": ("lidar_port", "5B90000071"),
}
ROS_SETUP = Path("/opt/ros/humble/setup.bash")
PACKAGE = "robot_bringup"
REBUILD = "Chạy python3 app.py --build-monitor từ thư mục DoAn_Robot."


def source_signature(root):
    digest = hashlib.sha256(os.fsencode(root))
    paths = [root / "app.py", root / "monitor_launcher.py"]
    for directory in ("gui", "src/robot_bringup"):
        paths.extend(p for p in (root / directory).rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")
    for path in sorted(paths):
        digest.update(os.fsencode(path.relative_to(root)))
        digest.update(b"\0")
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(65536), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def port_arguments(environment):
    arguments = []
    for variable, (argument, serial_id) in PORTS.items():
        name = f"usb-1a86_USB_Single_Serial_{serial_id}-if00"
        port = Path("/dev/serial/by-id") / name
        configured = environment.get(variable)
        if configured and Path(configured) != port:
            raise RuntimeError(f"{variable} phải trỏ tới {port}; kiểm tra lại ~/.bashrc.")
        if not port.is_char_device():
            print(f"Chưa thấy {port}. Kiểm tra USB/WSL nếu cảm biến không có mẫu.",
                  file=sys.stderr)
        arguments.append(f"{argument}:={port}")
    return arguments


def stuck_flash_tools(serial_ids=(PORTS["ROBOT_ESP_PORT"][1],), proc=Path("/proc")):
    """PIDs of esptool processes still addressing the ESP32 (e.g. stuck in USB I/O)."""
    found = []
    for entry in proc.glob("[0-9]*"):
        try:
            command = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            continue
        if "esptool" in command and any(serial_id in command for serial_id in serial_ids):
            found.append(int(entry.name))
    return sorted(found)


def build_overlay(root, cache, signature):
    receipt = cache / "source.sha256"
    receipt.unlink(missing_ok=True)
    command = [
        "colcon", "--log-base", str(cache / "log"), "build", "--base-paths",
        str(root / "src/robot_bringup"), "--packages-select", PACKAGE,
        "--build-base", str(cache / "build"), "--install-base", str(cache / "install"),
    ]
    subprocess.run([
        "bash", "-c", 'source "$1" && source "$2" && shift 2 && exec "$@"',
        "build-monitor", str(ROS_SETUP), str(root / "install/local_setup.bash"), *command,
    ], cwd=root, check=True)

    executables = cache / "install" / PACKAGE / "lib" / PACKAGE
    for name in ("robot_control.py", "bench_wheels", "tune_speed"):
        path = executables / name
        path.chmod(stat.S_IMODE(path.stat().st_mode) & ~0o111)
    if source_signature(root) != signature:
        raise RuntimeError(f"Mã nguồn đã đổi trong lúc build. {REBUILD}")
    receipt.write_text(f"{signature}\n")
    print(f"Overlay giám sát sẵn sàng tại {cache / 'install'}.")


def start_overlay(root, cache, signature, lock, *, control=False):
    receipt = cache / "source.sha256"
    local_setup = cache / "install/local_setup.bash"
    prefix = cache / "install" / PACKAGE
    executables = prefix / "lib" / PACKAGE
    if (not local_setup.is_file() or not receipt.is_file() or
            receipt.read_text().strip() != signature):
        raise RuntimeError(f"Overlay giám sát thiếu hoặc cũ. {REBUILD}")
    for name in ("app.py", "usb_bridge"):
        if not os.access(executables / name, os.X_OK):
            raise RuntimeError(f"Overlay giám sát thiếu executable {name}. {REBUILD}")
    stuck = stuck_flash_tools()
    if stuck:
        raise RuntimeError(
            f"esptool vẫn giữ cổng ESP32 (pid {', '.join(map(str, stuck))}); bridge sẽ không mở được cổng. "
            "Nếu không kill được (trạng thái D), gỡ và gắn lại USB bằng usbipd detach/attach.")
    gui_python = Path.home() / ".venvs/doan-qt/bin/python"
    if not os.access(gui_python, os.X_OK):
        raise RuntimeError(f"Thiếu trình Python PyQt6 tại {gui_python}; xem README.md để cài.")

    if control:
        # Motion still needs firmware in MOTION_APPROVED_FIRMWARE and a deliberate ARM in the GUI.
        print("Chế độ ĐIỀU KHIỂN: kê bánh hoặc chọn chỗ rộng; tay sẵn sàng ngắt nguồn động cơ.",
              file=sys.stderr)
    arguments = [
        *port_arguments(os.environ), f"gui_python:={gui_python}",
        f"monitor_only:={'false' if control else 'true'}",
        "main_imu_verified:=false", "ekf_profile:=wheel", "rviz_view:=none",
    ]
    # Keep the lock owned by the foreground ros2 process, including during ROS shutdown.
    os.set_inheritable(lock.fileno(), True)
    os.execvp("bash", [
        "bash", "-c",
        'source "$1" && source "$2" && source "$3" || exit 1; '
        'if [ "$(ros2 pkg prefix robot_bringup)" != "$4" ]; then '
        'echo "ROS 2 không trỏ tới overlay giám sát." >&2; exit 1; fi; '
        'shift 4; exec ros2 launch robot_bringup robot.launch.py "$@"',
        "run-monitor", str(ROS_SETUP), str(root / "install/local_setup.bash"),
        str(local_setup), str(prefix), *arguments,
    ])


# Viewers/helpers the dashboard starts. If one outlives the dashboard it keeps the inherited
# lock fd and blocks every new session (2026-12-07: an orphan rviz2, earlier async_slam_toolbox).
# They never drive the motors, so they may be stopped. Anything else (usb_bridge, dashboard,
# colcon build, ros2 launch) still blocks with the usual message.
STALE_HELPERS = {"rviz2", "async_slam_tool", "map_saver_cli", "amcl", "map_server",
                 "lifecycle_manag", "controller_ser", "planner_server", "bt_navigator",
                 "behavior_serve", "smoother_serve", "waypoint_follo", "velocity_smoot"}


def lock_holders(path, proc=Path("/proc")):
    target = os.path.realpath(path)
    holders = {}
    for entry in proc.iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            fds = list((entry / "fd").iterdir())
            if any(os.path.realpath(fd) == target for fd in fds):
                holders[int(entry.name)] = (entry / "comm").read_text().strip()
        except OSError:
            continue
    return holders


def release_stale_holders(path, *, wait=5.0, kill=os.kill):
    import signal
    import time
    holders = lock_holders(path)
    holders.pop(os.getpid(), None)
    if not holders or any(name not in STALE_HELPERS for name in holders.values()):
        return False
    for pid, name in holders.items():
        print(f"DoAn_Robot: dừng {name} (PID {pid}) còn sót từ phiên trước.", file=sys.stderr)
        try:
            kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if not set(lock_holders(path)) & set(holders):
            return True
        time.sleep(.2)
    for pid in set(lock_holders(path)) & set(holders):
        try:
            kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    time.sleep(.5)
    return not set(lock_holders(path)) & set(holders)


def run(root, *, build=False, control=False):
    cache = Path.home() / ".cache/doan_robot/monitor"
    if not ROS_SETUP.is_file() or not (root / "install/local_setup.bash").is_file():
        print("Thiếu môi trường ROS Humble hoặc underlay DoAn_Robot; xem README.md.",
              file=sys.stderr)
        return 1
    try:
        cache.mkdir(parents=True, exist_ok=True)
        with (cache / "session.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                if not release_stale_holders(cache / "session.lock"):
                    raise RuntimeError("Đang có phiên giám sát DoAn_Robot hoặc đang build overlay.") from None
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            signature = source_signature(root)
            if build:
                build_overlay(root, cache, signature)
            else:
                start_overlay(root, cache, signature, lock, control=control)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"DoAn_Robot: {error}", file=sys.stderr)
        return 1
    return 0
