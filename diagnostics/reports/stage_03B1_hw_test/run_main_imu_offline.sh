#!/usr/bin/env bash
# Run only host-side tests. Pass a fresh results directory to retain prior logs.
cd "$(dirname "$0")/../../.." || exit 1
if [[ $# != 1 ]]; then
    echo "Usage: bash $0 RESULTS_DIRECTORY" >&2
    exit 2
fi
d=$1
mkdir -p "$d" || exit 1
s=diagnostics/reports
source /opt/ros/humble/setup.bash || exit 1
source install/local_setup.bash || exit 1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD/src/robot_bringup/scripts:$PWD/$s/stage_02:${PYTHONPATH:-}"
export DOAN_VERIFY_RESULTS="$PWD/diagnostics/results/stage_03B1_verify/run.YFwjYR"
run() {
    local name=$1
    shift
    "$@" > "$d/$name.log" 2>&1
    printf '%s\t%s\n' "$name" "$?"
}
{
    run main_imu_python python3 "$s/stage_03B1_hw_test/test_main_imu_address.py"
    # Historical motion tests exercise deliberately approved capability only in a host mock.
    run regression python3 -c '
import runpy
from unittest.mock import patch
from serial_protocol import FIRMWARE
with patch("serial_protocol.MOTION_APPROVED_FIRMWARE", (FIRMWARE,)):
    runpy.run_path("diagnostics/reports/stage_02/test_regression.py", run_name="__main__")
'
    run compatibility python3 "$s/stage_03/bridge_deadline_compat_test.py"
    run verify_evidence python3 "$s/stage_03B1_verify/test_verify_evidence.py"
    run probe python3 "$s/stage_03/test_probe_03a.py"
    run gui env QT_QPA_PLATFORM=offscreen "$HOME/.venvs/doan-qt/bin/python" "$s/stage_02/gui_smoke.py"
    run cpp_build bash -ec '
        s=$1; d=$2
        for path in "$s/stage_02/firmware_mock_test.cpp" "$s/stage_03/test_motor_deadline_faults.cpp" "$s/stage_03B1_verify/deadline_matrix.cpp" "$s/stage_03B1_hw_test/main_imu_mock_test.cpp" "$s/fw_2_0_5/power_bound_test.cpp" "$s/fw_2_0_7/serial_race_test.cpp" "$s/fw_2_0_8/command_queue_test.cpp"; do
            g++ -std=c++17 -Wall -Wextra -Werror -I"$s/stage_02/firmware_mock" "$path" -o "$d/$(basename "$path" .cpp)"
        done
    ' _ "$s" "$d"
    run firmware_mock "$d/firmware_mock_test"
    run main_imu_mock bash -ec '
        for scenario in main main-6500 missing iot-only both both-6500 wrong-model config-error read-error imu-overrun stop-unconfirmed; do
            "$1" "$scenario"
        done
    ' _ "$d/main_imu_mock_test"
    run fault_injection bash -ec 'for scenario in {1..22}; do "$1" "$scenario"; done' _ "$d/test_motor_deadline_faults"
    run deadline_matrix bash -ec '
        printf "%s\n" "entry_us,each_stop_us,left_start_us,left_end_us,right_start_us,right_end_us,stop_result"
        for duration in 630 15000 20000; do
            for offset in 140000 150000 155000 160000 175000 195000 199000 200000 201000; do
                "$1" matrix "$offset" "$duration"
            done
        done
    ' _ "$d/deadline_matrix"
    run power_bound "$d/power_bound_test"
    run serial_race "$d/serial_race_test"
    run command_queue "$d/command_queue_test"
    run deadline_comparison cmp "$d/deadline_matrix.log" "$DOAN_VERIFY_RESULTS/deadline_matrix_2.0.2.csv"
} | tee "$d/test_status.tsv"
awk -F '\t' '$2 != 0 {bad=1} END {exit (bad || NR != 15)}' "$d/test_status.tsv"
