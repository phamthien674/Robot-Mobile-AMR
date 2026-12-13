#!/usr/bin/env bash
# A2 readback only. Keep motor power physically disconnected.
set -uo pipefail
umask 077

if [[ $# != 1 || $1 != --a2-read-approved-power-off ]]; then
  printf '%s\n' 'Requires A2 approval and physical motor power disconnection.' >&2
  exit 2
fi

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd) || exit 1
cd "$root" || exit 1
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
decoder="$HOME/.arduino15/packages/esp32/hardware/esp32/2.0.17/tools/gen_esp32part.py"
old=diagnostics/backups/stage_03/firmware/app0.cPLdnG
reference=diagnostics/results/stage_03/rom_03a.hpX8WZ
boot_reference=diagnostics/results/stage_03/upload_03a.zUu9NE/boot_region.bin
[[ -r $tool && -r $decoder ]] || { printf '%s\n' 'Required installed toolchain unavailable' >&2; exit 1; }
[[ -c $esp && -r $esp && -w $esp ]] || { printf '%s\n' 'ESP32 by-id port unavailable or inaccessible' >&2; exit 1; }
mkdir -p diagnostics/backups/stage_03B1_hw_test/firmware || exit 1
r=$(mktemp -d "$PWD/diagnostics/backups/stage_03B1_hw_test/firmware/a2.XXXXXX") || exit 1
printf 'Logs: %s\n' "$r"
printf 'step\tcommand_exit\tlog_exit\n' >"$r/exits.tsv"

stop() {
  printf 'BLOCKED: %s\n' "$*" | tee -a "$r/status.log" >&2
  exit 1
}

record() {
  local name=$1
  shift
  "$@" 2>&1 | tee "$r/$name.log"
  local codes=("${PIPESTATUS[@]}")
  printf '%s\t%s\t%s\n' "$name" "${codes[0]}" "${codes[1]}" >>"$r/exits.tsv" || return 1
  ((codes[0] == 0 && codes[1] == 0))
}

check_port() {
  local tty code
  tty=$(readlink -e "$esp") || stop 'Cannot resolve ESP32 by-id'
  [[ -c $tty && -r $tty && -w $tty ]] || stop 'ESP32 port missing or inaccessible'
  command -v fuser >/dev/null || stop 'fuser unavailable'
  fuser -v "$tty" >"$r/serial_owner.log" 2>&1
  code=$?
  [[ $code == 1 && ! -s $r/serial_owner.log ]] || stop 'ESP32 port busy or fuser failed'
}

rom() {
  local label=$1
  shift
  check_port
  record "$label" python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200 "$@" ||
    stop "$label failed"
}

(cd "$old" && sha256sum -c SHA256SUMS) >"$r/prior_backup_sha256.log" ||
  stop 'Prior backup manifest mismatch'
rom security --no-stub get_security_info
grep -Fq 'Chip is ESP32-S3' "$r/security.log" || stop 'Unexpected chip type'
expected=$(grep -m1 '^MAC:' "$old/security.log") || stop 'Expected board MAC unavailable'
current=$(grep -m1 '^MAC:' "$r/security.log") || stop 'Current board MAC unavailable'
[[ ${expected%$'\r'} == "${current%$'\r'}" ]] || stop 'Board MAC changed'
grep -Eq '^Flags: 0x00000000([[:space:]]|$)' "$r/security.log" || stop 'Unexpected security flags'
grep -Eq '^Flash_Crypt_Cnt: 0x0[[:space:]]*$' "$r/security.log" || stop 'Unexpected flash encryption state'
rom flash_id flash_id
grep -Fq 'Detected flash size: 16MB' "$r/flash_id.log" || stop 'Flash geometry differs'
rom partition_read read_flash 0x8000 0x1000 "$r/partition_table.bin"
record partition_decode python3 "$decoder" "$r/partition_table.bin" "$r/partition_live.csv" ||
  stop 'Partition table decode failed'
cmp -s "$r/partition_table.bin" "$reference/partition_table.bin" ||
  stop 'Partition table changed; review new partition_live.csv before app read'
rom ota_read read_flash 0xe000 0x2000 "$r/otadata_live.bin"
cmp -s "$r/otadata_live.bin" "$old/otadata_live.bin" ||
  stop 'OTA boot selection changed; decode before app read'
rom boot_read read_flash 0x0 0x8000 "$r/boot_region.bin"
cmp -s "$r/boot_region.bin" "$boot_reference" ||
  stop 'Boot region changed; review bootloader before app read'

printf '%s\n' 'Partition + bootloader + OTA evidence matches app0 selection from 03A.' |
  tee "$r/slot_selection.log"
rom app_read read_flash 0x10000 0x140000 "$r/old_app.bin"
[[ $(stat -c %s "$r/old_app.bin") == 1310720 ]] || stop 'Incomplete app0 readback'
rom app_verify verify_flash 0x10000 "$r/old_app.bin"
{
  date -Is
  printf 'port=%s\nslot=app0\noffset=0x10000\nbytes=1310720\n' "$esp"
} >"$r/metadata.txt"
(cd "$r" && sha256sum old_app.bin partition_table.bin partition_live.csv otadata_live.bin boot_region.bin metadata.txt >SHA256SUMS) ||
  stop 'Could not record backup checksums'
record image_info python3 "$tool" --chip esp32s3 image_info --version 2 "$r/old_app.bin" ||
  stop 'Backup verified but image descriptor could not be read'
if cmp -s "$r/old_app.bin" "$old/old_app.bin"; then
  printf '%s\n' 'MATCH_KNOWN_IMAGE: exact whole-slot match to the pre-03A backup' | tee "$r/identity.log"
else
  record identity python3 -B diagnostics/reports/stage_03B1_hw_prep/identify_app_readback.py \
    "$r/old_app.bin" --slot-size 0x140000
  rc=$?
  if ((rc != 0)); then
    printf '%s\n' 'Backup verified; app identity needs review. Do not infer IoT or Robot runtime.' | tee "$r/status.log"
    exit 1
  fi
fi
printf '%s\n' 'Backup verified. App0 is selected by matching boot metadata; runtime handshake was not attempted.' |
  tee "$r/status.log"
