# Kết quả kiểm thử Nhiệm vụ 02

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| Baseline trước khi sửa | 17 ca, 13 PASS và 4 FAIL đã biết | [baseline.log](baseline.log) |
| Regression Python | **28/28 PASS**, gồm 17 ca tương đương baseline và 11 ca mới | [regression.log](regression.log) |
| Harness C++ | **2 nhóm PASS**, chạy sketch và logic sản xuất với Serial, Wire và đồng hồ giả | [firmware_mock.log](firmware_mock.log) |
| PyQt6 offscreen | **PASS**, dashboard thật với endpoint giả, kiểm tra xác nhận ARM, quyền và nút ESTOP | [gui_smoke.log](gui_smoke.log) |
| Python/YAML, package ROS | **PASS**, build robot_bringup ở overlay riêng | [ros_build.log](ros_build.log), [ros_build_path.txt](ros_build_path.txt) |
| Compile Arduino | **PASS**, Arduino CLI 1.6.0, ESP32 core 2.0.17, FQBN esp32:esp32:esp32s3. 286.593 byte flash, 20.360 byte RAM tĩnh | [firmware_build.log](firmware_build.log) |
| USB/DDS thực tế | **BLOCKED**, phiên này không có quyền truy cập USB và discovery | [environment.log](environment.log) |

| Nhóm test | Kết quả |
|---|---|
| Parser thiếu trường, kiểu sai, Boolean, NaN/Infinity, int32, uint32, array, giới hạn PWM, ghép dòng và bỏ dòng quá lớn | PASS. |
| Telemetry cũ, sai session, seq trùng hoặc lùi, boot ID đổi, HELLO sai version hoặc SYNC chậm | PASS. Mẫu bị loại không được publish, reset xóa lease và baseline. |
| Rollover encoder/micros/seq, ±2,7 s, re-anchor ROS, dt 4 ms và delta lỗi | PASS. Clock nhảy không đổi hardware dt. |
| Mục tiêu/ramp, Twist NaN, nhiều publisher, lease hết hạn, reconnect, giữ ý định ESTOP ở host | PASS. Mock xác nhận byte dừng được gửi vào transport giả. |
| DDS metadata Humble, xác nhận ARM sai/đúng, GUI và nhánh tay | PASS offline. Adapter giữ metadata, GUI chờ phản hồi MCU; legacy F/v không tới PWM. |
| Firmware và adapter | PASS. Boot DISARMED, ARM không phát lệnh quay, lệnh quá tuổi/trùng/sai thứ tự bị loại, ESTOP giữa frame, clear về DISARMED, sync không kéo dài deadline, watchdog wrap, lỗi encoder từng bánh, NACK I²C. |
| CSV và IMU | PASS. RPM tính riêng từng bánh và CSV bỏ trường IMU khi nguồn chưa được xác minh. |

Giữ 17 ca baseline về hành vi. Thay fixture parser/serial/control theo v2.
Bốn assertion từng FAIL được chạy như test thường và hiện PASS, không còn
expected failure trong regression. Trong lúc tích hợp, toolchain Humble
được phát hiện bỏ metadata trong executor mặc định. Adapter đã được bổ sung.
Fixture C++ ban đầu tiến 100 ms một bước làm fault timing trước khi watchdog
hết hạn. Đổi fixture thành vòng lặp 20 ms để kiểm đúng đường watchdog.

## Lệnh tái lập

```bash
cd ~/DoAn_Robot
source /opt/ros/humble/setup.bash
d=diagnostics/reports/stage_02
PYTHONDONTWRITEBYTECODE=1 python3 "$d/test_regression.py"

g++ -std=c++17 -Wall -Wextra -Werror -I"$d/firmware_mock" \
  "$d/firmware_mock_test.cpp" -o /tmp/doan-stage02-firmware-test
/tmp/doan-stage02-firmware-test

source install/setup.bash
out="$(mktemp -d /tmp/doan-stage02-ros.XXXXXX)"
colcon --log-base "$out/log" build --base-paths src/robot_bringup \
  --packages-select robot_bringup --build-base "$out/build" --install-base "$out/install"
source "$out/install/local_setup.bash"
QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 \
  ~/.venvs/doan-qt/bin/python "$d/gui_smoke.py"
```

Arduino CLI trích từ AppImage Arduino IDE đã có. Core và thư viện đã cài.

```bash
cli="$(cat /tmp/doan-stage02-arduino-path)/squashfs-root/resources/app/lib/backend/resources/arduino-cli"
"$cli" --config-file "$HOME/.arduinoIDE/arduino-cli.yaml" \
  compile --fqbn esp32:esp32:esp32s3 --build-path "$(mktemp -d /tmp/doan-stage02-fw.XXXXXX)" \
  firmware/robot_drive
```

Firmware đang nạp, đáp ứng thật của MKE-M18, thời gian dừng, wiring hai MPU,
jitter USB/DDS, chạy trên Ubuntu Native và điều hướng thật chưa xác minh.
Không flash, mở Serial thật, chạy motor, SLAM, Nav2 hoặc hiệu chuẩn.
