#!/usr/bin/env bash
# 03B.1-HW-TEST — NVS backup (read-only) cho firmware doan-drive-2.0.3
# Phạm vi được phê duyệt: NVS 0x9000 + 0x5000. Không ghi flash.
set -uo pipefail

ROOT="$HOME/DoAn_Robot"
ESP="/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00"
ET=(python3 "$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py")
APP0_EXPECT="19baae5d34f486b41924af5dc642cdeb0041ec2620d52b0d0571acb560f02b87"
ID="nvs.$(date +%Y%m%d_%H%M%S)"
RUN="$ROOT/diagnostics/results/stage_03B1_hw_test/$ID"
BAK="$ROOT/diagnostics/backups/stage_03B1_hw_test/firmware/$ID"

mkdir -p "$RUN" "$BAK"
exec > >(tee "$RUN/run.log") 2>&1

echo "=== session $ID ==="
date -Is
echo "port_link=$ESP"
if [ ! -e "$ESP" ]; then echo "ABORT: persistent serial path missing"; exit 2; fi
readlink -f "$ESP"
fuser -v "$ESP" 2>&1 || echo "fuser: no owning process (ok)"

echo "=== 1. flash_id ==="
"${ET[@]}" --chip esp32s3 --port "$ESP" flash_id || { echo "ABORT: flash_id"; exit 3; }
echo "=== 2. read_mac ==="
"${ET[@]}" --chip esp32s3 --port "$ESP" read_mac || { echo "ABORT: read_mac"; exit 3; }

echo "=== 3. NVS read #1 (0x9000, 0x5000) ==="
"${ET[@]}" --chip esp32s3 --port "$ESP" --baud 460800 \
  read_flash 0x9000 0x5000 "$BAK/nvs_0x9000_0x5000_read1.bin" || { echo "ABORT: nvs read1"; exit 4; }

echo "=== 4. NVS read #2 (độc lập, kiểm tra ổn định) ==="
"${ET[@]}" --chip esp32s3 --port "$ESP" --baud 460800 \
  read_flash 0x9000 0x5000 "$BAK/nvs_0x9000_0x5000_read2.bin" || { echo "ABORT: nvs read2"; exit 4; }

echo "=== 5. verify_flash NVS (so với flash thật) ==="
"${ET[@]}" --chip esp32s3 --port "$ESP" --baud 460800 \
  verify_flash 0x9000 "$BAK/nvs_0x9000_0x5000_read1.bin" || { echo "ABORT: nvs verify"; exit 5; }

echo "=== 6. app0 slot recheck (0x10000, 0x140000) ==="
"${ET[@]}" --chip esp32s3 --port "$ESP" --baud 921600 \
  read_flash 0x10000 0x140000 "$RUN/app0_recheck.bin" || { echo "ABORT: app0 recheck"; exit 6; }

echo "=== 7. checksums ==="
chmod 600 "$BAK"/nvs_*.bin
( cd "$BAK" && sha256sum nvs_*.bin | tee SHA256SUMS )
( cd "$RUN" && sha256sum app0_recheck.bin )
APP0_GOT=$(sha256sum "$RUN/app0_recheck.bin" | awk '{print $1}')
echo "app0_expected=$APP0_EXPECT"
echo "app0_actual=$APP0_GOT"

echo "=== 8. read1 vs read2 ==="
if cmp -s "$BAK/nvs_0x9000_0x5000_read1.bin" "$BAK/nvs_0x9000_0x5000_read2.bin"; then
  echo "NVS_READ_STABLE=YES"
else
  echo "NVS_READ_STABLE=NO"
fi
stat -c '%s %n' "$BAK"/nvs_*.bin "$RUN/app0_recheck.bin"

echo "=== 9. kết luận ==="
if [ "$APP0_GOT" = "$APP0_EXPECT" ]; then
  echo "APP0_UNCHANGED=YES"
else
  echo "APP0_UNCHANGED=NO — DỪNG, đánh giá lại recovery trước mọi thao tác"
fi
echo "backup_dir=$BAK"
echo "results_dir=$RUN"
echo "=== done ==="
