#!/usr/bin/env bash
# In log A2 phục vụ đối chiếu recovery. Chỉ đọc file, không mở cổng.
set -u
cd /home/thienkhoi/DoAn_Robot/diagnostics/backups/stage_03B1_hw_test/firmware/a2.Ylg7fL || exit 1
for f in slot_selection.log partition_decode.log partition_live.csv metadata.txt image_info.log identity.log boot_read.log ota_read.log app_verify.log exits.tsv prior_backup_ ; do
  echo "===== $f ====="
  cat "$f" 2>&1
  echo
done
echo "===== SHA256SUMS ====="
cat SHA256SUMS
echo
echo "===== file sizes ====="
ls -l
