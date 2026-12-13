# Báo cáo triển khai Nhiệm vụ 02

Baseline trước khi sửa có 17 ca, 13 PASS và 4 lỗi đã tái hiện.
[Log baseline](baseline.log) · [Audit trước thay đổi](../stage_01/SYSTEM_AUDIT.md)

## File và hành vi

| File tương đối với workspace | Thay đổi |
|---|---|
| `firmware/robot_drive/robot_drive.ino` | Bỏ lệnh chạy trực tiếp `F`, hướng legacy và PWM bench. Parser v2 có challenge/session/seq/tuổi, byte stop ưu tiên, đệm hữu hạn. Phản hồi ARM, trạng thái, lý do, mục tiêu, tốc độ, PI và PWM. Counter ISR dùng modulo tường minh. |
| `firmware/robot_drive/drive_safety.h` **mới** | Máy trạng thái, watchdog, giữ hai vòng PI và chống windup, slew từng bánh, guard timing và encoder/stall. Cùng code cho firmware và harness. |
| `src/robot_bringup/scripts/usb_bridge` | Phiên xác minh, thu hồi quyền, xác nhận ARM và clock steady. Tách thời gian nhận với tuổi mẫu MCU. Giữ dt phần cứng của odometry và stamp ROS. Chuyển lệnh tay và ROS vào cùng nhánh tốc độ. |
| `src/robot_bringup/scripts/serial_protocol.py` **mới** | Parser kiểu/range/finite/size chặt, đệm theo dòng, session bảo vệ replay và đo tuổi theo challenge. |
| `src/robot_bringup/scripts/bench_wheels`, `tune_speed` | Giữ hai executable, chuyển thành ghi CSV v2. Tùy chọn cũ gửi lệnh serial/PWM bị argparse từ chối. |
| `src/robot_bringup/scripts/calibration_capture.py` **mới** | CSV từ `/robot/telemetry` v2, xuất RPM từng bánh và chỉ xuất IMU khi đã xác minh nguồn. |
| `src/robot_bringup/scripts/measure_gyro` | Chỉ nhận mẫu v2 từ MPU chính đã xác minh, DISARMED và cùng boot/session trong lượt đo. |
| `gui/qt_robot_panel.py` | ARM tay/ROS, DISARM, DỪNG KHẨN, xác nhận xóa lỗi, lý do firmware. GUI reset baseline khi boot/session đổi. |
| `src/robot_bringup/launch/robot.launch.py` | `main_imu_verified` mặc định false; chỉ fusion IMU sau khi xác nhận nguồn chính, bias và TF. |
| `src/robot_bringup/CMakeLists.txt` | Cài hai module hỗ trợ trong package hiện có. |
| `README.md` | Đánh dấu lệnh PWM/PI cũ là lịch sử và dẫn tới hướng dẫn v2. |

Giữ `sample_clock.py` và `drive_math.py`. Tầng MCU thay việc chạy PWM trực
tiếp bằng slew, giới hạn, PI và mốc hết hạn. Giữ động học vi sai ở host và
PI ở ESP32. Không thay `robot.yaml`, cấu hình SLAM/Nav2, driver LiDAR, URDF,
QoS LiDAR hoặc cơ chế thời gian hệ điều hành. EKF vẫn sở hữu `odom → base_link`.

## Backup và artifact

- Chín file đã tồn tại được sao lưu theo đường dẫn tương đối.
  [SHA256SUMS](../../backups/stage_02/SHA256SUMS) và
  [CHANGED_FILES.txt](../../backups/stage_02/CHANGED_FILES.txt) mô tả bản gốc
  và phần thay đổi. `PROTECTED.sha256` dùng để kiểm file driver LiDAR,
  lidar_viewer, URDF, config và file RViz đã lưu trong bản cài trước.
- Build ROS ở overlay riêng, [đường dẫn](ros_build_path.txt), giữ nguyên
  `~/DoAn_Robot/install`. Firmware được compile ở /tmp. Không flash hoặc đọc
  flash. Các lệnh tái lập nằm ở [TEST_RESULTS.md](TEST_RESULTS.md).
- Tiếp theo xác minh firmware đang nạp, timing dừng và ngắt công suất trên
  bench, xác định MPU chính, rồi mới thu dữ liệu hiệu chuẩn truyền động.
  [HARDWARE_TEST_PLAN.md](HARDWARE_TEST_PLAN.md)
