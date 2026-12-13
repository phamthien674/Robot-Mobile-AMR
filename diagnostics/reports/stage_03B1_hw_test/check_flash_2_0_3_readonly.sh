#!/usr/bin/env bash
# Verify the existing ESP32 flash against the recorded recovery files.
# esptool may reset the board to enter the ROM bootloader. No flash writes.
set -euo pipefail
umask 077

if [[ $# != 1 || $1 != --motor-power-physically-off ]]; then
    echo 'This check requires motor power to be physically disconnected.' >&2
    exit 2
fi
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
base=diagnostics/backups/stage_03B1_hw_test/firmware
app="$base/a2.Ylg7fL"
nvs="$base/nvs.20261205_164546"
artifact=diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware
expected_sha=4246fec617395466fe6d0cb86355099157828bc1154ca4ba65e3b7809d1d341c

stop() {
    printf 'BLOCKED: %s\n' "$*" >&2
    exit 1
}
check_port() {
    local tty rc owner
    tty=$(readlink -e "$esp") || stop "ESP32 by-id is unavailable: $esp"
    [[ -c $tty && -r $tty && -w $tty ]] || stop 'ESP32 port is not readable/writable'
    rc=0
    owner=$(fuser -v "$tty" 2>&1) || rc=$?
    [[ $rc == 1 && -z $owner ]] || stop "Serial port busy or fuser failed: $owner"
}
command -v fuser >/dev/null || stop 'fuser unavailable'
[[ -r $tool ]] || stop 'esptool 4.5.1 unavailable'
check_port

r=$(mktemp -d "$PWD/diagnostics/results/stage_03B1_hw_test/flash_precheck.XXXXXX")
printf 'Logs: %s\n' "$r"
for folder in "$artifact" "$app" "$nvs"; do
    (cd "$folder" && sha256sum -c SHA256SUMS) >>"$r/manifest.log" 2>&1 ||
        stop "Manifest check failed in $folder"
done
printf '%s  %s\n' "$expected_sha" "$artifact/robot_drive.ino.bin" |
    sha256sum -c >>"$r/manifest.log" || stop 'Candidate SHA256 differs'
[[ $(stat -c %s "$artifact/robot_drive.ino.bin") == 288000 ]] || stop 'Candidate size differs'

rom() {
    local name=$1
    shift
    check_port
    python3 -B "$tool" --chip esp32s3 --port "$esp" --baud 115200 --after no_reset "$@"         2>&1 | tee "$r/$name.log" || stop "$name failed. Inspect $r/$name.log"
}
rom security --no-stub get_security_info
grep -Eq '^Chip is ESP32-S3 \(revision v0\.2\)' "$r/security.log" || stop 'Chip differs from A2'
grep -Eiq '^MAC: 90:70:69:f6:d6:50[[:space:]]*$' "$r/security.log" || stop 'MAC differs from A2'
grep -Eq '^Flags: 0x00000000([[:space:]]|$)' "$r/security.log" || stop 'Security flags differ from A2'
grep -Eq '^Flash_Crypt_Cnt: 0x0[[:space:]]*$' "$r/security.log" || stop 'Flash encryption differs from A2'
rom flash_id flash_id
grep -Fq 'Detected flash size: 16MB' "$r/flash_id.log" || stop 'Flash size differs from A2'
rom layout verify_flash 0x0 "$app/boot_region.bin" 0x8000 "$app/partition_table.bin" 0xe000 "$app/otadata_live.bin"
rom recovery verify_flash 0x10000 "$app/old_app.bin" 0x9000 "$nvs/nvs_0x9000_0x5000_read1.bin"
echo 'PASS read-only precheck. No firmware was written.' | tee "$r/status.log"
