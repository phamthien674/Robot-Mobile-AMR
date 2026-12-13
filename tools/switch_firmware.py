#!/usr/bin/env python3
"""Chuyển app0 của ESP32-S3 dùng chung giữa firmware Robot và IoT.

Mỗi lần chạy: kiểm cổng/chip, sao lưu và verify layout + NVS + app0 đang có,
nhận diện firmware, xác nhận gõ tay, ghi rồi verify. Board được giữ ở
bootloader sau khi ghi (nhấn EN/RST để chạy). Không ARM, không gửi lệnh motor.

  python3 tools/switch_firmware.py robot --motor-power-off
  python3 tools/switch_firmware.py iot --motor-power-off [--iot-snapshot DIR] [--keep-nvs]
  python3 tools/switch_firmware.py robot-iot --motor-power-off   # bản gộp Robot + IoT
  python3 tools/switch_firmware.py snapshots
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ESP_BY_ID = Path("/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00")
LIDAR_BY_ID = Path("/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B90000071-if00")
MAC = "90:70:69:f6:d6:50"
ESPTOOL = Path(os.environ.get(
    "DOAN_ESPTOOL", Path.home() / ".arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"))
BACKUPS = ROOT / "diagnostics/backups/firmware_switch"

# Robot image approved for app0 and its identity (FIRMWARE_REGISTRY.md).
ROBOT_IMAGE = ROOT / "diagnostics/results/fw_2_0_9.20261207_002830/firmware/robot_drive.ino.bin"
ROBOT_SHA256 = "e3754b63d2e7df4ec60f5f7901d31f68c7b055309f5775e92148e8d67e2f6f9e"
ROBOT_BYTES = 297840
ROBOT_VERSION = "doan-drive-2.0.9"
ROBOT_LABEL = "robot-2.0.9"
# Earlier registered Robot images: recognised (and replaced by "robot"), never written.
ROBOT_PREVIOUS = {
    "robot-2.0.4": (288000, "9b06fc0718afca8d9cca9d5ad336ef861f0962ae9063c4ec6c3d2f7086b5af9d"),
    "robot-2.0.5": (288000, "62f207283e4fa99f1880a2ef83bfb25eb00f06de69763477ddc4d77054822698"),
    "robot-2.0.6": (288192, "007ec98884b141776ed18d28b653357a4ccbc19bdf795ffad38b3f9b9d975c70"),
    "robot-2.0.7": (288192, "1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569"),
    "robot-2.0.8": (297856, "464e68fd0e2f714856e549979be22ef49c6c7a7f0636fcfb2d951e4c89bd88f5"),
}
# Shared Robot+IoT build (firmware/robot_iot). Robot code identical to 2.0.4; IoT has no motor path.
ROBOT_IOT_IMAGE = ROOT / "diagnostics/results/robot_iot.20261205_222614/firmware_build/robot_iot.ino.bin"
ROBOT_IOT_SHA256 = "638a75c7b30850c783a73293268b49cd472fee8407f43eea912a5c4cb15c6318"
ROBOT_IOT_BYTES = 754960
ROBOT_IOT_VERSION = "doan-drive-2.1.0-iot"

# Layout proven to boot both Robot 2.0.x and the IoT image (A2 and pre-fixture readbacks).
LAYOUT_REF = ROOT / "diagnostics/backups/stage_03B1_hw_test/firmware/pre_mpu_fixture.2azJ84"
REGIONS = {  # name: (offset, size)
    "boot_region": (0x0, 0x8000),
    "partition_table": (0x8000, 0x1000),
    "nvs": (0x9000, 0x5000),
    "otadata": (0xe000, 0x2000),
    "app0": (0x10000, 0x140000),
}
LAYOUT_FILES = {"boot_region": "boot_region.bin", "partition_table": "partition_table.bin",
                "otadata": "otadata_live.bin"}
MARKERS = {
    "robot-iot": (b"doan-drive-2.1.0-iot", b'"type":"sample"'),
    "robot": (b"doan-drive-2.0", b'"type":"sample"'),
    "iot": (b"VIB DROP", b"MKE-M18 detected"),
    "robot_io_check": (b"robot-io-check-mpu",),
}


class Blocked(RuntimeError):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def classify(app0):
    found = [name for name, marks in MARKERS.items() if all(m in app0 for m in marks)]
    if len(found) != 1:
        return "unknown"
    if found[0] == "robot":
        if sha256(app0[:ROBOT_BYTES]) == ROBOT_SHA256:
            return ROBOT_LABEL
        for label, (size, digest) in ROBOT_PREVIOUS.items():
            if sha256(app0[:size]) == digest:
                return label
    if found[0] == "robot-iot" and sha256(app0[:ROBOT_IOT_BYTES]) != ROBOT_IOT_SHA256:
        return "robot-iot-unregistered"
    return found[0]


def check_port(esp=ESP_BY_ID, lidar=LIDAR_BY_ID):
    try:
        tty = esp.resolve(strict=True)
    except OSError:
        raise Blocked(f"Không thấy ESP32 {esp}. Gắn lại USB vào WSL (usbipd attach).") from None
    if lidar.exists() and lidar.resolve() == tty:
        raise Blocked("Cổng ESP32 trùng cổng LiDAR; dừng.")
    if not (tty.is_char_device() and os.access(tty, os.R_OK | os.W_OK)):
        raise Blocked(f"Không đủ quyền đọc/ghi {tty} (nhóm dialout).")
    users = subprocess.run(["fuser", str(tty)], capture_output=True, text=True)
    if users.returncode == 0 or users.stdout.strip():
        raise Blocked(f"{tty} đang bị tiến trình khác giữ ({users.stdout.strip()}). "
                      "Đóng app.py, Serial Monitor, Arduino IDE.")
    return tty


def ask(prompt):
    if not sys.stdin.isatty():
        raise Blocked("Cần terminal tương tác để xác nhận ghi flash.")
    return input(prompt)


# Seconds per esptool step: 1.3 MB app0 read at 115200 takes ~2-3 min.
STEP_TIMEOUT = {"read": 600, "write": 600, "verify": 600}
DEFAULT_STEP_TIMEOUT = 90
USB_HUNG = ("USB tới ESP32 bị treo (thường do usbipd/WSL). Trong PowerShell (Admin): "
            "usbipd detach --busid <BUSID> rồi usbipd attach --wsl --busid <BUSID>, "
            "hoặc rút/cắm lại cáp. Sau đó nhấn EN/RST và chạy lại.")


def run_bounded(command, timeout):
    """Run a tool with a hard limit; never wait forever on a process stuck in USB I/O."""
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, err = process.communicate(timeout=timeout)
        return process.returncode, out + err
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            out, err = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            out, err = "", f"[pid {process.pid} không thoát sau SIGKILL: kẹt trong driver USB]"
        return None, (out or "") + (err or "")


class Session:
    def __init__(self, port, baud, out):
        self.port, self.baud, self.out = port, baud, out
        self.steps = []

    def rom(self, name, *args, no_stub=False):
        command = [sys.executable, "-B", str(ESPTOOL), "--chip", "esp32s3", "--port", str(self.port),
                   "--baud", str(self.baud), "--after", "no_reset"]
        command += ["--no-stub"] if no_stub else []
        timeout = next((limit for key, limit in STEP_TIMEOUT.items() if name.startswith(key)),
                       DEFAULT_STEP_TIMEOUT)
        returncode, log = run_bounded(command + list(args), timeout)
        (self.out / f"{name}.log").write_text(log)
        self.steps.append((name, returncode))
        if returncode is None:
            raise Blocked(f"esptool {name} quá {timeout} s không trả lời. {USB_HUNG}")
        if returncode != 0:
            raise Blocked(f"esptool {name} lỗi (exit {returncode}); xem {self.out / (name + '.log')}")
        if not re.search(rf"^MAC: {re.escape(MAC)}\s*$", log, re.M | re.I):
            raise Blocked(f"MAC khác {MAC} ở bước {name}; không phải board đã đăng ký.")
        return log


def verify_args(items):
    args = []
    for offset, path in items:
        args += [hex(offset), str(path)]
    return args


def find_iot_snapshot(explicit=None):
    candidates = [Path(explicit)] if explicit else sorted(BACKUPS.glob("*"), reverse=True)
    for directory in candidates:
        meta = directory / "metadata.json"
        if not meta.is_file():
            continue
        data = json.loads(meta.read_text())
        if data.get("current") != "iot" or not data.get("backup_verified"):
            if explicit:
                raise Blocked(f"{directory} không phải bản sao lưu IoT đã verify.")
            continue
        check = subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=directory,
                               capture_output=True, text=True)
        if check.returncode != 0:
            raise Blocked(f"SHA256SUMS của {directory} không khớp.")
        app0 = (directory / "app0.bin").read_bytes()
        if classify(app0) != "iot":
            raise Blocked(f"app0 trong {directory} không còn nhận diện là IoT.")
        return directory
    raise Blocked("Chưa có bản sao lưu IoT. Bản IoT được lưu tự động khi chuyển từ IoT sang Robot; "
                  "hoặc nạp IoT bằng Arduino IDE như bình thường.")


def list_snapshots():
    for directory in sorted(BACKUPS.glob("*")):
        meta = directory / "metadata.json"
        if meta.is_file():
            data = json.loads(meta.read_text())
            print(f"{directory.name}\tcurrent={data.get('current')}\ttarget={data.get('target')}\t"
                  f"result={data.get('result')}")
    return 0


def switch(target, *, baud=115200, iot_snapshot=None, keep_nvs=False, restore_layout=False):
    if target in ("robot", "robot-iot"):
        path, size, digest = ((ROBOT_IMAGE, ROBOT_BYTES, ROBOT_SHA256) if target == "robot" else
                              (ROBOT_IOT_IMAGE, ROBOT_IOT_BYTES, ROBOT_IOT_SHA256))
        image = path.read_bytes() if path.is_file() else b""
        if len(image) != size or sha256(image) != digest:
            raise Blocked(f"Binary {target} thiếu hoặc khác SHA256 đã đăng ký.")
        source = None
    else:
        source = find_iot_snapshot(iot_snapshot)
    references = {name: (LAYOUT_REF / file).read_bytes() for name, file in LAYOUT_FILES.items()}
    port = check_port()

    os.umask(0o077)
    BACKUPS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
    out = BACKUPS / f"{stamp}_to_{target}"
    suffix = 1
    while out.exists():
        suffix += 1
        out = BACKUPS / f"{stamp}_{suffix}_to_{target}"
    out.mkdir()
    meta = dict(time=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                target=target, port=str(ESP_BY_ID), tty=str(port), mac=MAC,
                motor_power="operator_confirmed_disconnected", backup_verified=False,
                result="BLOCKED")
    print(f"Log và bản sao lưu: {out}")
    session = Session(ESP_BY_ID, baud, out)

    def save():
        meta["steps"] = session.steps
        (out / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    try:
        security = session.rom("security", "get_security_info", no_stub=True)
        if not re.search(r"^Chip is ESP32-S3 \(revision v0\.2\)", security, re.M):
            raise Blocked("Chip khác ESP32-S3 rev v0.2.")
        if not re.search(r"^Flags: 0x00000000(\s|$)", security, re.M) or \
                not re.search(r"^Flash_Crypt_Cnt: 0x0\s*$", security, re.M):
            raise Blocked("Secure boot/flash encryption khác hồ sơ.")
        if "Detected flash size: 16MB" not in session.rom("flash_id", "flash_id"):
            raise Blocked("Dung lượng flash khác 16MB.")

        files = {name: out / f"{name}.bin" for name in REGIONS}
        for name, (offset, size) in REGIONS.items():
            session.rom(f"read_{name}", "read_flash", hex(offset), hex(size), str(files[name]))
        session.rom("verify_backup", "verify_flash",
                    *verify_args((REGIONS[n][0], files[n]) for n in REGIONS))
        data = {name: path.read_bytes() for name, path in files.items()}
        (out / "SHA256SUMS").write_text("".join(f"{sha256(data[n])}  {files[n].name}\n" for n in REGIONS))
        meta["backup_verified"] = True
        meta["sha256"] = {name: sha256(value) for name, value in data.items()}
        current = classify(data["app0"])
        meta["current"] = current

        layout_ok = all(data[n] == references[n] for n in ("boot_region", "partition_table"))
        ota_ok = data["otadata"] in (references["otadata"], b"\xff" * REGIONS["otadata"][1])
        meta["layout_matches_reference"] = layout_ok
        meta["otadata_selects_app0"] = ota_ok
        print(f"Firmware hiện tại trong app0: {current}. Đã sao lưu và verify.")

        if (target, current) in (("robot", ROBOT_LABEL), ("iot", "iot"), ("robot-iot", "robot-iot")):
            meta["result"] = "ALREADY_TARGET"
            print("Board đã chạy đúng firmware đích; không ghi.")
            return out
        if not (layout_ok and ota_ok) and not restore_layout:
            raise Blocked("Bootloader/bảng phân vùng/otadata khác layout đã kiểm chứng "
                          "(có thể do Arduino IDE ghi lại). Bản sao lưu đã lưu. "
                          "Chạy lại với --restore-layout nếu đồng ý ghi layout tham chiếu.")

        writes = []
        if not (layout_ok and ota_ok):
            writes += [(REGIONS[n][0], LAYOUT_REF / LAYOUT_FILES[n]) for n in LAYOUT_FILES]
        if target == "robot":
            writes.append((REGIONS["app0"][0], ROBOT_IMAGE))
            label = f"Robot {ROBOT_VERSION} (SHA256 {ROBOT_SHA256[:12]}…)"
        elif target == "robot-iot":
            writes.append((REGIONS["app0"][0], ROBOT_IOT_IMAGE))
            label = f"Robot+IoT {ROBOT_IOT_VERSION} (SHA256 {ROBOT_IOT_SHA256[:12]}…)"
        else:
            writes.append((REGIONS["app0"][0], source / "app0.bin"))
            if not keep_nvs:
                writes.append((REGIONS["nvs"][0], source / "nvs.bin"))
            label = f"IoT từ {source.name}" + ("" if keep_nvs else " kèm NVS của IoT")
        meta["writes"] = [[hex(o), str(p)] for o, p in writes]
        phrase = {"robot": "NAP ROBOT", "iot": "NAP IOT", "robot-iot": "NAP ROBOT-IOT"}[target]
        print(f"\nSẽ ghi: {label}\nThay cho: {current}. Board MAC {MAC}.")
        print("Nguồn công suất động cơ phải đang NGẮT bằng tay.")
        if ask(f"Gõ đúng '{phrase}' để ghi, Enter để hủy: ").strip() != phrase:
            meta["result"] = "CANCELLED"
            print("Đã hủy; không ghi flash.")
            return out
        meta["operator_confirmed"] = phrase
        session.rom("write", "write_flash", *verify_args(writes))
        session.rom("verify_write", "verify_flash", *verify_args(writes))
        meta["result"] = "PASS_WRITE_VERIFIED"
        print(f"PASS: đã ghi và verify {label}. Board đang ở bootloader; nhấn EN/RST để chạy.")
        if target in ("robot", "robot-iot"):
            print("Sau đó kiểm tra: python3 diagnostics/reports/stage_03/probe_esp32.py "
                  "--motor-power-off --seconds 10")
        return out
    finally:
        save()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", choices=["robot", "iot", "robot-iot", "snapshots"])
    parser.add_argument("--motor-power-off", action="store_true",
                        help="Xác nhận nguồn công suất động cơ đã ngắt vật lý")
    parser.add_argument("--iot-snapshot", help="Thư mục sao lưu IoT cụ thể (mặc định: mới nhất)")
    parser.add_argument("--keep-nvs", action="store_true", help="Không ghi lại NVS khi chuyển sang IoT")
    parser.add_argument("--restore-layout", action="store_true",
                        help="Ghi bootloader/bảng phân vùng/otadata tham chiếu nếu đang khác")
    parser.add_argument("--baud", type=int, default=115200)
    args = parser.parse_args(argv)
    if args.target == "snapshots":
        return list_snapshots()
    try:
        if not args.motor_power_off:
            raise Blocked("Cần --motor-power-off: ngắt nguồn công suất động cơ bằng tay trước.")
        if args.keep_nvs and args.target != "iot":
            raise Blocked("--keep-nvs chỉ dùng khi chuyển sang IoT.")
        if not ESPTOOL.is_file():
            raise Blocked(f"Không thấy esptool tại {ESPTOOL}.")
        switch(args.target, baud=args.baud, iot_snapshot=args.iot_snapshot,
               keep_nvs=args.keep_nvs, restore_layout=args.restore_layout)
    except Blocked as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Đã hủy bằng Ctrl+C. Kiểm tra lại: pgrep -af esptool (tiến trình kẹt cần gỡ USB).",
              file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
