#!/usr/bin/env bash
# App0-only deployment. Leave the board in the bootloader after verification.
set -euo pipefail
umask 077

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "$here/../../.."

esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
bin=diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware/robot_drive.ino.bin
sha=4246fec617395466fe6d0cb86355099157828bc1154ca4ba65e3b7809d1d341c

stop() {
    printf 'BLOCKED: %s\n' "$*" >&2
    exit 1
}

printf '%s  %s\n' "$sha" "$bin" | sha256sum -c - || stop 'Firmware checksum differs'
[[ $(stat -c %s "$bin") == 288000 ]] || stop 'Firmware size differs'
[[ -t 0 ]] || stop 'Run interactively in the Ubuntu terminal'
[[ -c $esp && -r $esp && -w $esp ]] || stop "ESP32 port unavailable: $esp"

cat <<'CONFIRM'
Firmware Robot doan-drive-2.0.3, app0 at 0x10000.
The image currently in app0 will be replaced and ESP32 IoT service will pause.
Confirm the motor power supply is physically disconnected, ESP32 logic power
is connected via USB, and the ESP32 serial port is free.
CONFIRM
read -r -p 'Type NAP 2.0.3 to confirm the above and authorize this write: ' reply
[[ $reply == 'NAP 2.0.3' ]] || stop 'Write not confirmed'

r=$(mktemp -d "$PWD/diagnostics/results/stage_03B1_hw_test/flash_2_0_3.XXXXXX")
printf 'Logs: %s\n' "$r"
{
    date -Is
    printf 'port=%s\napp0=0x10000\nfirmware=doan-drive-2.0.3\nsha256=%s\nconfirmation=%s\n' "$esp" "$sha" "$reply"
} >"$r/authorization.txt"
bash "$here/check_flash_2_0_3_readonly.sh" --motor-power-physically-off 2>&1 |
    tee "$r/precheck.log" || stop 'Read-only precheck failed; no write attempted'
printf '%s  %s\n' "$sha" "$bin" | sha256sum -c - || stop 'Firmware changed after precheck'

rom() {
    local name=$1 tty owner rc
    shift
    tty=$(readlink -e "$esp") || stop 'ESP32 port disappeared'
    [[ -c $tty && -r $tty && -w $tty ]] || stop 'ESP32 port is inaccessible'
    rc=0
    owner=$(fuser -v "$tty" 2>&1) || rc=$?
    [[ $rc == 1 && -z $owner ]] || stop 'ESP32 port is busy or fuser failed'
    set +e
    python3 -B "$tool" --chip esp32s3 --port "$esp" --baud 115200 --after no_reset "$@" 2>&1 |
        tee "$r/$name.log"
    local codes=("${PIPESTATUS[@]}")
    set -e
    printf '%s\t%s\t%s\n' "$name" "${codes[0]}" "${codes[1]}" >>"$r/exits.tsv"
    ((codes[0] == 0 && codes[1] == 0)) || stop "$name failed; stop and keep the logs"
}

printf 'step\tesptool_exit\tlog_exit\n' >"$r/exits.tsv"
rom write_flash write_flash 0x10000 "$bin"
rom verify_flash verify_flash 0x10000 "$bin"
echo 'PASS app0 write and verify. ESP32 remains in bootloader.' | tee "$r/status.log"
