# Nhiệm vụ 01 — Kết quả kiểm thử và bằng chứng

## Tái lập bộ test offline

Thực hiện tại workspace trong Ubuntu có ROS 2 Humble. Bộ test import lớp message
ROS và dùng mock transport, không khởi tạo ROS node, không mở cổng serial và
không gửi bất cứ byte nào tới ESP32.

```bash
cd ~/DoAn_Robot
source /opt/ros/humble/setup.bash
set -o pipefail
PYTHONDONTWRITEBYTECODE=1 python3 diagnostics/reports/stage_01/test_offline.py 2>&1 |
  tee diagnostics/reports/stage_01/offline_test.log
```

Kết quả [offline_test.log](offline_test.log) là **17 ca: 13 PASS, 4 FAIL đã
tái hiện**. Runner dùng `expectedFailure` cho bốn hành vi cần sửa để phân
biệt với lỗi phát sinh trong suite. Dòng `OK (expected failures=4)` nghĩa là
suite đã tái hiện đúng bốn lỗi sản phẩm đã ghi nhận. Sau khi vá, gỡ đánh dấu
`expectedFailure` ở ca tương ứng và giữ assertion.

| Trạng thái | Bằng chứng |
|---|---|
| PASS | Parse Python/YAML, kể cả các script không có đuôi; parser nhận JSON hợp lệ và `imu:null`, loại dòng lỗi/NaN; serial giả ghép dòng theo LF, loại text bench và xóa fragment quá dài. |
| PASS | Đổi IMU từ g/°/s sang m/s² và rad/s, gắn frame `imu_link` và kiểm tra stamp. |
| PASS | Tick 32 bit wrap, tick trùng, reset ESP32, ROS clock lùi; bước nhảy tiến +2,760 s re-anchor timestamp ROS nhưng khoảng cách các mẫu trong batch còn 20 ms theo tick. Re-anchor là hành vi thiết kế, không phải lỗi vòng tính dt. Mức phục hồi EKF/TF trên robot chưa được đo. |
| PASS | Động học vi sai, bảo toàn tỉ lệ khi giới hạn bánh, ramp và caster đứng yên/tiến/lùi; odometry và joint state qua biên counter; odometry loại dt 4 ms và delta encoder quá lớn; GUI quy đổi RPM/quãng đường. |
| PASS | Mock xác nhận ba tình huống gửi `s` — hết hạn lệnh, hết hạn telemetry, hết hạn lease; revoke lease tức thời; clamp Twist, giá trị NaN gọi stop; reconnect xóa motion và ghi `s` đầu tiên sau khi mở cổng giả. |
| FAIL | `test_parser_rejects_counter_outside_int32` — `left=-2147483649` được parser chấp nhận. |
| FAIL | `test_parser_rejects_boolean_imu_axis` — trục IMU `true` được chấp nhận vì `math.isfinite(True)` trả về true. |
| FAIL | `test_reconnect_revokes_previous_lease` — `drop()` không gán lại `nav_until`. Không suy ra robot thực tế tự chạy lại. |
| FAIL | `test_stale_batch_does_not_refresh_motor_eligibility` — mock giữ một mẫu tick cũ, nhận ở giây 4 sau mẫu trước tại giây 1. Re-anchor khiến `last_sample` tăng từ 1 lên 4. Thiếu guard độ mới thực tế, chưa có bằng chứng đã xảy ra trên xe. |

## Kiểm tra môi trường và artifact

Bằng chứng lệnh và output nằm trong [environment.log](environment.log).

| Lệnh hoặc kiểm tra | Kết quả |
|---|---|
| `cat /etc/os-release`, `uname -r`, `python3 --version`, kiểm tra ESP32 core trên filesystem | PASS. Ubuntu 22.04.5 WSL2, Python 3.10.12, ESP32 core 2.0.17 hiện diện. |
| `git status --short`, `git -C src/hclidar_driver_ros2 status --short`, `git … diff --stat` | PASS kiểm kê. Gốc không là Git; driver có diff có sẵn. |
| `ros2 pkg executables robot_bringup`, `ros2 pkg prefix`, import PyQt6/rclpy/serial | PASS. Đủ executable/package đã liệt kê. |
| `check_urdf` cho URDF thật và preview | PASS. Đây là kiểm tra parse, không đo TF trên graph. |
| `cmp` script, launch, config và GUI giữa source/install | PASS với tất cả file so khớp, trừ `robot_preview_3d.rviz` đã có khác biệt. Khác biệt là bản layout lưu cục bộ, không sửa hoặc rebuild đè lên bản cài. |
| `lsusb`, `ls -l /dev/serial/by-id/` | BLOCKED. `unable to initialize libusb: -99` và `No such file or directory`. Không suy ra việc thiết bị đã bị rút khỏi Windows. |
| `ros2 node list --no-daemon`, `ros2 topic list --no-daemon` | BLOCKED đối với live graph. DDS báo `getifaddrs: Operation not permitted` và `Error creating socket: Operation not permitted`; `/parameter_events` và `/rosout` là kết quả cục bộ, không xác nhận driver/node đang chạy. |
| `systemctl is-enabled systemd-timesyncd`, `w32tm.exe /query /source` | BLOCKED. D-Bus bị từ chối và WSL interop báo `UtilBindVsockAnyPort … socket failed 1`. NTP Cloudflare, Hyper-V TimeSync và trạng thái timesyncd là thông tin người dùng cung cấp, chưa đọc độc lập. |
| Compile, flash hoặc đọc firmware trên board | BLOCKED xác minh phiên bản đang nạp. Không có `arduino-cli` trên PATH và không có thiết bị nhìn thấy trong phiên này. Không build hoặc flash MCU. |
| Thử motor, watchdog vật lý, rút cáp, stall, dừng khẩn, bản đồ/điều hướng | BLOCKED theo phạm vi Nhiệm vụ 01. Chỉ kiểm thử offline. |

## Dữ liệu phần cứng có sẵn trước audit

- LiDAR do người dùng báo nghiệm thu: 599,3 s, 4.338 bản tin, 7,24 Hz,
  MaxGap 0,151 s, 0 GAP, `/scan`, `laser_scan_frame`, BEST_EFFORT và VOLATILE.
  Script kiểm tra tại `diagnostics/lidar_diagnostic.py:32–82` dùng monotonic
  cho khoảng cách nhận, đồng thời ghi riêng độ lệch wall time và header.
  Không chạy lại bài 10 phút trong nhiệm vụ này.
- CSV lịch sử trong home, đã mở chỉ để đọc với `csv.DictReader`. Lấy cực đại
  tuyệt đối của `left_error_pct/right_error_pct` và cực đại `rpm_difference_pct`
  qua bốn hướng trong mỗi file. Các file dùng Kp 0,08 và Ki 0,5.

| File lịch sử | Tốc độ mục tiêu | Sai số RPM lớn nhất | Chênh RPM hai bánh lớn nhất |
|---|---:|---:|---:|
| `wheel_speed_tune_020_summary.csv` | 0,20 m/s | 0,071% | 0,116% |
| `wheel_speed_tune_050_summary.csv` | 0,50 m/s | 0,072% | 0,105% |
| `wheel_speed_tune_060_summary.csv` | 0,60 m/s | 0,059% | 0,048% |
| `wheel_speed_tune_070_summary.csv` | 0,70 m/s | 0,661% | 0,649% |
| `wheel_speed_tune_080_summary.csv` | 0,80 m/s | 11,055% | 7,311% |

Bản `wheel_bench_255_summary.csv` ghi bốn hướng PWM 255 với chênh RPM khoảng
3,64–10,33%. RPM sử dụng CPR hiệu chuẩn có sẵn. Số liệu này hỗ trợ giữ nguyên
gain hiện tại, nhưng không dùng để xác nhận CPR độc lập, pin, tải trên sàn,
ngắt khẩn hoặc phiên bản firmware hiện tại.
