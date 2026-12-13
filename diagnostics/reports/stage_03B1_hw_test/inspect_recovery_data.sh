#!/usr/bin/env bash
# Đối chiếu otadata, image header 2.0.3 và trạng thái cổng. Chỉ đọc.
set -u
cd /home/thienkhoi/DoAn_Robot || exit 1
A2=diagnostics/backups/stage_03B1_hw_test/firmware/a2.Ylg7fL
FW=diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware

echo "===== otadata sector0 first 64 bytes ====="
xxd -l 64 "$A2/otadata_live.bin"
echo "===== otadata sector1 first 64 bytes ====="
xxd -l 64 -s 4096 "$A2/otadata_live.bin"

echo
echo "===== status.log ====="
cat "$A2/status.log"
echo
echo "===== security.log ====="
cat "$A2/security.log"
echo
echo "===== prior_backup_sha256.log ====="
cat "$A2/prior_backup_sha256.log"

echo
echo "===== image_info 2.0.3 (full) ====="
python3 "$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py" --chip esp32s3 image_info "$FW/robot_drive.ino.bin" 2>&1

echo
echo "===== serial by-id hiện tại ====="
ls -l /dev/serial/by-id/ 2>&1
echo
echo "===== fuser (không mở cổng) ====="
for p in /dev/ttyACM*; do echo "$p: $(fuser "$p" 2>&1)"; done
