#!/usr/bin/env bash
# Verify the board and back up the running Robot image and NVS before replacing app0.
set -euo pipefail
umask 077

stop() {
    printf 'BLOCKED: %s\n' "$*" >&2
    exit 1
}
[[ $# == 1 && $1 == --diagnostic-approved-power-off ]] ||
    stop 'Requires authorization for the diagnostic app0 write and physical motor-power disconnection'

cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
storage=diagnostics/backups/stage_03B1_hw_test/firmware
layout="$storage/a2.Ylg7fL"
robot=diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware/robot_drive.ino.bin
fixture=diagnostics/results/stage_03B1_hw_test/mpu_fixture.2uw3RM/firmware/robot_io_check.ino.bin
robot_sha=4246fec617395466fe6d0cb86355099157828bc1154ca4ba65e3b7809d1d341c
fixture_sha=47a2594b9f96d6870e2c44a0bb9a2fa2d802051ace9521cb1e49dcdb92ff6316
mac='90:70:69:f6:d6:50'
rom_args=(--chip esp32s3 --port "$esp" --baud 115200 --after no_reset)

check_port() {
    local tty owner rc=0
    tty=$(readlink -e "$esp") || stop "ESP32 by-id unavailable: $esp"
    [[ -c $tty && -r $tty && -w $tty ]] || stop 'ESP32 port is not accessible'
    owner=$(fuser -v "$tty" 2>&1) || rc=$?
    [[ $rc == 1 && -z $owner ]] || stop "ESP32 port busy or fuser failed: $owner"
}

command -v fuser >/dev/null || stop 'fuser unavailable'
[[ -r $tool ]] || stop 'esptool 4.5.1 unavailable'
printf '%s  %s\n' "$robot_sha" "$robot" "$fixture_sha" "$fixture" | sha256sum -c - ||
    stop 'Robot or diagnostic binary checksum differs'
[[ $(stat -c %s "$robot") == 288000 && $(stat -c %s "$fixture") == 276992 ]] ||
    stop 'Unexpected application size'
check_port

r=$(mktemp -d "$PWD/$storage/pre_mpu_fixture.XXXXXX")
printf 'Backup and logs: %s\n' "$r"
printf 'step\tesptool_exit\tlog_exit\n' >"$r/exits.tsv"
( cd "$layout" && sha256sum -c SHA256SUMS ) >"$r/layout_manifest.log" ||
    stop 'A2 layout reference checksum differs'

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
grep -Eq '^Chip is ESP32-S3 \(revision v0\.2\)' "$r/security.log" || stop 'Unexpected ESP32 model'
grep -Eq '^Flags: 0x00000000([[:space:]]|$)' "$r/security.log" || stop 'Security flags differ'
grep -Eq '^Flash_Crypt_Cnt: 0x0[[:space:]]*$' "$r/security.log" || stop 'Flash encryption state differs'
rom flash_id flash_id
grep -Fq 'Detected flash size: 16MB' "$r/flash_id.log" || stop 'Flash size differs'
rom verify_layout verify_flash 0x0 "$layout/boot_region.bin" \
    0x8000 "$layout/partition_table.bin" 0xe000 "$layout/otadata_live.bin"
rom verify_robot verify_flash 0x10000 "$robot"
rom read_app0 read_flash 0x10000 0x140000 "$r/robot_app0.bin"
rom read_nvs read_flash 0x9000 0x5000 "$r/nvs_before_diagnostic.bin"
[[ $(stat -c %s "$r/robot_app0.bin") == 1310720 &&
   $(stat -c %s "$r/nvs_before_diagnostic.bin") == 20480 ]] || stop 'Incomplete backup'
cmp -s -n 288000 "$robot" "$r/robot_app0.bin" || stop 'Backup app0 does not start with the approved Robot binary'
rom verify_backup verify_flash 0x10000 "$r/robot_app0.bin" 0x9000 "$r/nvs_before_diagnostic.bin"

cp "$layout/"{boot_region.bin,partition_table.bin,partition_live.csv,otadata_live.bin} "$r/"
{
    date -Is
    printf 'port=%s\nmac=%s\napp0=0x10000,0x140000\nnvs=0x9000,0x5000\n' "$esp" "$mac"
    printf 'robot_sha256=%s\ndiagnostic_sha256=%s\nmotor_power=operator_confirmed_disconnected\n' "$robot_sha" "$fixture_sha"
} >"$r/metadata.txt"
( cd "$r" && sha256sum robot_app0.bin nvs_before_diagnostic.bin boot_region.bin \
    partition_table.bin partition_live.csv otadata_live.bin metadata.txt > SHA256SUMS &&
    sha256sum --quiet -c SHA256SUMS ) || stop 'Backup manifest failed'
printf 'PASS verified Robot app0 and NVS backup.\n' | tee "$r/status.log"

printf '%s  %s\n' "$fixture_sha" "$fixture" | sha256sum -c - ||
    stop 'Diagnostic binary changed after backup'
rom write_diagnostic write_flash 0x10000 "$fixture"
rom verify_diagnostic verify_flash 0x10000 "$fixture" 0x9000 "$r/nvs_before_diagnostic.bin"
printf 'PASS diagnostic app0 written and verified. ESP32 remains in bootloader.\n' |
    tee -a "$r/status.log"
