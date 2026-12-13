"""Phân tích otadata bằng CRC32 — chỉ đọc file backup, không mở thiết bị."""

import struct
import zlib
from pathlib import Path

p = Path("/home/thienkhoi/DoAn_Robot/diagnostics/backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/otadata_live.bin")
data = p.read_bytes()

for i in range(2):
    sec = data[i * 4096:(i + 1) * 4096]
    seq = struct.unpack("<I", sec[:4])[0]
    entry = sec[:32]
    stored_crc24 = struct.unpack("<I", sec[24:28])[0]
    stored_state24 = struct.unpack("<I", sec[28:32])[0]
    stored_crc28 = struct.unpack("<I", sec[28:32])[0]
    stored_state28 = struct.unpack("<I", sec[24:28])[0]
    c24 = zlib.crc32(entry[:24])
    c28 = zlib.crc32(entry[:28])
    print(f"sector{i}: seq={seq} (0x{seq:08x})")
    print(f"  layoutA state@24=0x{stored_state24:08x} crc@28=0x{stored_crc28:08x} "
          f"calc_crc28=0x{c28:08x} valid={c28 == stored_crc28}")
    print(f"  layoutB crc@24=0x{stored_crc24:08x} state@28=0x{stored_state28:08x} "
          f"calc_crc24=0x{c24:08x} valid={c24 == stored_crc24}")

print()
for name, val in [
    ("NEW", 0xFFFFFFFF), ("PENDING_VERIFY", 0xFFFFFFFE), ("VALID", 0xFFFFFFFC),
    ("INVALID", 0xFFFFFFF8), ("ABORTED", 0xFFFFFFF0), ("UNDEFINED", 0x0),
]:
    print(f"state 0x{val:08x} = {name} (theo giả định cần đối chiếu header)")
