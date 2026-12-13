#!/usr/bin/env bash
# Replace the verified MPU diagnostic in app0 with the approved Robot image.
# Keep the board in the bootloader after verification.
set -euo pipefail
umask 077

stop() {
    printf 'BLOCKED: %s\n' "$*" >&2
    exit 1
}
[[ $# == 1 && $1 == --robot-2-0-4-approved-power-off ]] ||
    stop 'Requires approval for Robot 2.0.4 app0 and physical motor-power disconnection'

cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
backup=diagnostics/backups/stage_03B1_hw_test/firmware/pre_mpu_fixture.2azJ84
robot=diagnostics/results/stage_03B1_hw_test/mpu6500_fix.seFVA2/firmware/robot_drive.ino.bin
fixture=diagnostics/results/stage_03B1_hw_test/mpu_fixture.2uw3RM/firmware/robot_io_check.ino.bin
robot_sha=9b06fc0718afca8d9cca9d5ad336ef861f0962ae9063c4ec6c3d2f7086b5af9d
fixture_sha=47a2594b9f96d6870e2c44a0bb9a2fa2d802051ace9521cb1e49dcdb92ff6316
mac='90:70:69:f6:d6:50'
rom_args=(--chip esp32s3 --port "$esp" --baud 115200 --after no_reset)

check_port() {
    local tty owner rc=0
    tty=$(readlink -e "$esp") || stop "ESP32 by-id unavailable: $esp"
    [[ -c $tty && -r $tty && -w $tty ]] || stop 'ESP32 port is not accessible'
    owner=$(fuser -v "$tty" 2>&1) || rc=$?
    [[ $rc == 1 && -z $owner ]] || stop "Serial port busy or fuser failed: $owner"
}

command -v fuser >/dev/null || stop 'fuser unavailable'
[[ -r $tool ]] || stop 'esptool 4.5.1 unavailable'
printf '%s  %s\n' "$robot_sha" "$robot" "$fixture_sha" "$fixture" | sha256sum -c - ||
    stop 'Candidate or diagnostic checksum differs'
[[ $(stat -c %s "$robot") == 288000 && $(stat -c %s "$fixture") == 276992 ]] ||
    stop 'Candidate or diagnostic size differs'
( cd "$backup" && sha256sum --quiet -c SHA256SUMS ) ||
    stop 'Robot 2.0.3 and NVS backup manifest failed'
check_port

r=$(mktemp -d "$PWD/diagnostics/results/stage_03B1_hw_test/flash_2_0_4.XXXXXX")
printf 'Logs: %s\n' "$r"
printf 'step\tesptool_exit\tlog_exit\n' >"$r/exits.tsv"
{
    date -Is
    printf 'mac=%s\nport=%s\napp0=0x10000\nfirmware=doan-drive-2.0.4\nsha256=%s\n' "$mac" "$esp" "$robot_sha"
    printf 'motor_power=operator_confirmed_disconnected\nrollback_backup=%s\n' "$backup"
} >"$r/metadata.txt"

rom() {
    local name=$1
    shift
    check_port
    set +e
    python3 -B "$tool" "${rom_args[@]}" "$@" 2>&1 | tee "$r/$name.log"
    local result=("${PIPESTATUS[@]}")
    set -e
    printf '%s\t%s\t%s\n' "$name" "${result[0]}" "${result[1]}" >>"$r/exits.tsv"
    ((result[0] == 0 && result[1] == 0)) || stop "$name failed; preserve $r"
    grep -Eiq "^MAC: $mac[[:space:]]*$" "$r/$name.log" || stop "MAC differs in $name"
}

rom security --no-stub get_security_info
grep -Eq '^Chip is ESP32-S3 \(revision v0\.2\)' "$r/security.log" || stop 'Chip differs'
grep -Eq '^Flags: 0x00000000([[:space:]]|$)' "$r/security.log" || stop 'Security flags differ'
grep -Eq '^Flash_Crypt_Cnt: 0x0[[:space:]]*$' "$r/security.log" || stop 'Flash encryption state differs'
rom flash_id flash_id
grep -Fq 'Detected flash size: 16MB' "$r/flash_id.log" || stop 'Flash size differs'
rom verify_layout verify_flash 0x0 "$backup/boot_region.bin" \
    0x8000 "$backup/partition_table.bin" 0xe000 "$backup/otadata_live.bin"
rom verify_current verify_flash 0x10000 "$fixture" 0x9000 "$backup/nvs_before_diagnostic.bin"

printf '%s  %s\n' "$robot_sha" "$robot" | sha256sum -c - || stop 'Candidate changed after precheck'
rom write_robot write_flash 0x10000 "$robot"
rom verify_robot verify_flash 0x10000 "$robot" 0x9000 "$backup/nvs_before_diagnostic.bin"
echo 'PASS Robot 2.0.4 app0 written and verified. ESP32 remains in bootloader.' | tee "$r/status.log"
