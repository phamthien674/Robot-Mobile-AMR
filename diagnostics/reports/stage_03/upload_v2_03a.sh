#!/usr/bin/env bash
set -uo pipefail

if [[ $# != 1 || $1 != --app0-write-approved-power-off ]]; then
  printf '%s\n' 'Requires explicit approval for the app0 write, with motor power physically disconnected.' >&2
  exit 2
fi
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd) || exit 1
cd "$root" || exit 1
artifact=diagnostics/results/stage_03/firmware
backup=diagnostics/backups/stage_03/firmware/app0.cPLdnG
observed=diagnostics/results/stage_03/rom_03a.hpX8WZ
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
run=$(mktemp -d "$PWD/diagnostics/results/stage_03/upload_03a.XXXXXX") || exit 1
printf 'Logs: %s\n' "$run"
printf 'step\tesptool_exit\tlog_exit\n' > "$run/exits.tsv"

stop() {
  printf '%s\n' "$*" | tee -a "$run/status.log" >&2
  exit 1
}

run_step() {
  local name=$1
  shift
  "$@" 2>&1 | tee "$run/$name.log"
  local codes=("${PIPESTATUS[@]}")
  printf '%s\t%s\t%s\n' "$name" "${codes[0]}" "${codes[1]}" >> "$run/exits.tsv" || return 1
  ((codes[0] == 0 && codes[1] == 0))
}

check_port() {
  [[ -L $esp && -c $esp && -r $esp && -w $esp ]] || stop "ESP32 USB by-id path unavailable or inaccessible"
  local tty status
  tty=$(readlink -f "$esp") || stop "Cannot resolve ESP32 port"
  command -v fuser >/dev/null || stop "fuser unavailable"
  if fuser -v "$tty" > "$run/serial_owner.log" 2>&1; then
    stop "ESP32 port in use"
  else
    status=$?
    [[ $status == 1 && ! -s $run/serial_owner.log ]] || stop "Could not rule out a serial-port owner"
  fi
}

(cd "$artifact" && sha256sum -c SHA256SUMS) | tee "$run/artifact_sha256.log" || stop "v2 checksum failed"
(cd "$backup" && sha256sum -c SHA256SUMS) | tee "$run/backup_sha256.log" || stop "backup checksum failed"
size=$(stat -c %s "$artifact/robot_drive.ino.bin") || stop "Cannot read v2 image size"
[[ $size -gt 0 && $size -le 1310720 ]] || stop "v2 image does not fit app0"
[[ $(stat -c %s "$backup/old_app.bin") == 1310720 ]] || stop "app0 rollback size mismatch"
cmp -s "$backup/otadata_live.bin" "$observed/otadata_live.bin" || stop "OTA evidence differs from backup"
cmp -s "$backup/partition_live.csv" "$observed/partition_live.csv" || stop "Partition evidence differs from backup"
run_step preflight_image python3 "$tool" --chip esp32s3 image_info --version 2 \
  "$artifact/robot_drive.ino.bin" || stop "Cannot inspect v2 application image"
for header in 'Flash size: 4MB' 'Flash freq: 80m' 'Flash mode: DIO' 'Chip ID: 9' \
  'Minimal chip revision: v0.0, (legacy min_rev = 0)' 'Maximal chip revision: v655.35'; do
  grep -aFxq "$header" "$run/preflight_image.log" || stop "Unexpected v2 image header: $header"
done
grep -aEq '^Checksum: .* \(valid\)$' "$run/preflight_image.log" || stop "Invalid v2 image checksum"
grep -aEq '^Validation hash: .* \(valid\)$' "$run/preflight_image.log" || stop "Invalid v2 image validation hash"
check_port

rom=(python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200)
run_step preflight_security "${rom[@]}" --no-stub get_security_info || stop "Cannot check chip/security"
grep -Fq 'Chip is ESP32-S3 (revision v0.2)' "$run/preflight_security.log" || stop "Unexpected chip or revision"
grep -Eq '^Flags: 0x00000000([[:space:]]|$)' "$run/preflight_security.log" || stop "Unexpected security flags"
grep -Eq '^Flash_Crypt_Cnt: 0x0[[:space:]]*$' "$run/preflight_security.log" || stop "Unexpected encryption counter"
expected_mac=$(grep -m1 '^MAC:' "$backup/security.log") || stop "Missing MAC in prior board evidence"
actual_mac=$(grep -m1 '^MAC:' "$run/preflight_security.log") || stop "Missing current board MAC"
[[ ${actual_mac%$'\r'} == "${expected_mac%$'\r'}" ]] || stop "Board identity changed"
run_step preflight_flash_id "${rom[@]}" flash_id || stop "Cannot verify flash device"
grep -q 'Detected flash size: 16MB' "$run/preflight_flash_id.log" || stop "Flash size differs from prior evidence"
run_step preflight_read_bootloader "${rom[@]}" read_flash 0x0 0x8000 "$run/boot_region.bin" ||
  stop "Cannot read installed bootloader"
run_step preflight_bootloader python3 "$tool" --chip esp32s3 image_info --version 2 "$run/boot_region.bin" ||
  stop "Cannot inspect installed bootloader"
grep -aFxq 'Chip ID: 9' "$run/preflight_bootloader.log" || stop "Unexpected bootloader chip ID"
grep -aEq '^Checksum: .* \(valid\)$' "$run/preflight_bootloader.log" || stop "Invalid bootloader checksum"
run_step preflight_partition "${rom[@]}" verify_flash 0x8000 "$observed/partition_table.bin" || stop "Partition table changed"
run_step preflight_ota "${rom[@]}" verify_flash 0xe000 "$backup/otadata_live.bin" || stop "OTA selection changed"
run_step preflight_old_app "${rom[@]}" verify_flash 0x10000 "$backup/old_app.bin" || stop "Current app0 differs from rollback image"
check_port

run_step write_app0 "${rom[@]}" write_flash 0x10000 "$artifact/robot_drive.ino.bin" ||
  stop "Write failed; no verify, rollback or motion command has been attempted"
run_step verify_app0 "${rom[@]}" verify_flash 0x10000 "$artifact/robot_drive.ino.bin" ||
  stop "Write completed but verify failed; do not proceed to hardware acceptance"
printf '%s\n' 'PASS app0 write and verify. Keep motor power disconnected for the handshake probe.' | tee "$run/status.log"
