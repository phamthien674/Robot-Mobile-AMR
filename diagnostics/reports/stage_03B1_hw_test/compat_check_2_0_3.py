"""Đối chiếu bootloader/partition/otadata và header ảnh 2.0.3 — chỉ đọc file."""

import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
A2 = ROOT / "diagnostics/backups/stage_03B1_hw_test/firmware/a2.Ylg7fL"
FW = ROOT / "diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cmp_prefix(a, b, n):
    x, y = a[:n], b[:n]
    if x == y:
        return f"MATCH first {n} bytes"
    for i in range(min(len(x), len(y))):
        if x[i] != y[i]:
            return f"DIFF at 0x{i:x} (a=0x{x[i]:02x} b=0x{y[i]:02x})"
    return "DIFF length"


boot_region = (A2 / "boot_region.bin").read_bytes()
bootloader = (FW / "robot_drive.ino.bootloader.bin").read_bytes()
pt_live = (A2 / "partition_table.bin").read_bytes()
pt_build = (FW / "robot_drive.ino.partitions.bin").read_bytes()
otadata = (A2 / "otadata_live.bin").read_bytes()
app = (FW / "robot_drive.ino.bin").read_bytes()

print("== bootloader ==")
print(f"a2_boot_region_bytes={len(boot_region)} build_bootloader_bytes={len(bootloader)}")
print(f"a2_sha256={sha(A2 / 'boot_region.bin')}")
print(f"build_sha256={sha(FW / 'robot_drive.ino.bootloader.bin')}")
print(f"compare_at_0: {cmp_prefix(boot_region, bootloader, len(bootloader))}")

print("\n== partition table ==")
print(f"a2_partition_bytes={len(pt_live)} build_partition_bytes={len(pt_build)}")
print(f"a2_sha256={sha(A2 / 'partition_table.bin')}")
print(f"build_sha256={sha(FW / 'robot_drive.ino.partitions.bin')}")
print(f"compare: {cmp_prefix(pt_live, pt_build, len(pt_build))}")

print("\n== otadata ==")
for i in range(2):
    sec = otadata[i * 4096:(i + 1) * 4096]
    seq, label, state, crc = struct.unpack("<I20sII", sec[:32])
    state_hex = {0xffffffff: "UNDEFINED", 0xfffffffe: "INVALID", 0x00000000: "VALID"}.get(state, hex(state))
    label_txt = label.split(b"\x00")[0].decode(errors="replace")
    print(f"sector{i}: ota_seq={seq} state={state_hex} crc=0x{crc:08x} label={label_txt}")

print("\n== app image 2.0.3 ==")
magic = app[0]
chip_id = struct.unpack("<H", app[12:14])[0]
flash_size_nibble = (app[3] >> 4) & 0xF
print(f"magic=0x{magic:02x} chip_id={chip_id} (9=ESP32-S3) bytes={len(app)}")
print(f"flash_size_field=0x{flash_size_nibble:x} (0x1=2MB,0x2=4MB,0x3=8MB,0x4=16MB)")
app_desc = app[-1024:]
print(f"app_descriptor_last1024_sha256={hashlib.sha256(app_desc).hexdigest()}")
print(f"image_sha256={hashlib.sha256(app).hexdigest()}")
print(f"app0_slot_bytes=0x140000 fit={len(app) <= 0x140000}")
