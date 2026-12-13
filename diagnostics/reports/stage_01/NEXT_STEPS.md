# Nhiệm vụ 02 — Việc đề xuất theo ưu tiên

Các vị trí dưới đây dùng số dòng của workspace tại thời điểm audit. Toàn bộ
thay đổi chỉ là đề xuất cho lượt tiếp theo. Không có patch vận hành nào được
áp dụng trong Nhiệm vụ 01.

## 1. P0 — Chặn điều khiển trước khi xác nhận an toàn

| Việc | File, hàm và điểm sửa | Tiêu chí nghiệm thu |
|---|---|---|
| Trạng thái disarmed và stop giữ trạng thái | `firmware/robot_drive/robot_drive.ino:91–95` `stopMotors`; `141–146` `stopSpeed`; `246–256` `setup`; `259–338` `loop`. GUI `gui/qt_robot_panel.py:360–369` `emergency_stop/stop`; bridge `usb_bridge:77–94,96–130` `write/drop/command`. | Boot, reset và mất kết nối đều vào trạng thái dừng; motor command không tự arm. Chỉ mở khóa khi có thao tác rõ ràng và kiểm tra driver/encoder. Tách tác vụ ngắt công suất độc lập trong thiết kế phần cứng. |
| Chặn stall và giới hạn trong firmware | `robot_drive.ino:107–122` `WheelPI::pwm`; `148–175` `speedCommand`; `223–244` `updateSpeed`; `308–314` nhánh `F` trong `loop`. | Test giả lập encoder đứng, một bên kẹt, lỗi I²C, watchdog quá hạn và lần chạy đầu sau reset. Giới hạn firmware và dừng cả hai bên. Quy định mode PWM mở chỉ cho bài bench đã được cấp phép. |
| Xác nhận nguồn IMU trước khi hợp nhất | `robot_drive.ino:16,34–75` `configureImu/reportTelemetry`; `robot_io_check.ino:35–42` `readImuIdentity`; `robot.launch.py:167–173` `nodes`. | Có sơ đồ bus và phép nhận dạng độc lập hai MPU. Trường `imu` chỉ chứa MPU chính. Giữ EKF wheel-only khi chưa xác minh nguồn và bias. |

## 2. P1 — Giao thức, timestamp và quyền điều khiển

| Việc | File, hàm và điểm sửa | Tiêu chí nghiệm thu |
|---|---|---|
| Định danh firmware và giao thức có phiên | `robot_drive.ino:45–75,148–175,259–338` `reportTelemetry/speedCommand/loop`; `usb_bridge:83–94,168–224` `drop/poll/parse_sample`. | Handshake mô tả phiên bản build, capability và epoch boot. Bridge từ chối điều khiển khi chưa xác minh. Frame dở hết hạn, có kiểm tra giới hạn và schema. Bench vẫn được nhận dạng rõ. |
| Tách deadline monotonic, tuổi dữ liệu và lease | `usb_bridge:44–75,83–94,132–166,181–210,226–229` `__init__/drop/navigation_lease/velocity_command/send_velocity/poll/publish_sample`; `sample_clock.py:12–59` `stamp_batch`. | Timer điều khiển dùng steady clock, dt tích phân dùng tick. Giữ timestamp ROS cho message. Thu hồi lease khi disconnect và reset. Batch cũ, lệnh ở phiên trước, clock bước ±2,7 s không cấp quyền chạy. |
| Đồng nhất rollover, phân quyền và mất scan | `robot_drive.ino:18–32,230–241` ISR và `updateSpeed`; `usb_bridge:132–153,259–298` `velocity_command/publish_wheel_joints/wheel_sample`; `gui/map_panel.py:57–76` `on_scan/ready`; `gui/navigation_panel.py:176–204` `refresh`. | Counter thao tác modulo tường minh; test hai chiều qua biên. Quyền cho nguồn lệnh xác định, stop luôn ưu tiên. Điều hướng mất freshness của scan hoặc lease thì dừng. Giữ topic ROS hiện có hoặc chỉ đổi sau kiểm tra tất cả consumer. |

## 3. P2 và P3 — Độ chính xác và vận hành

- **P2.** `src/robot_bringup/config/robot.yaml:2–20`, `measure_gyro:22–55`,
  `bench_wheels:147–171` và `tune_speed:65–121,125–155`. Xác minh riêng CPR,
  dấu và đường kính lăn từng bánh qua nhiều lượt đo. Đo độ lệch IMU chính,
  kiểm tra track khi quay và đánh giá có tải trước khi đổi PI. Giữ giá trị
  450,6/494,8, 0,065 m, 0,208613076 m và 0,08/0,5 cho đến khi có bằng chứng.
  Chuẩn hóa mô tả và validation thời lượng bench với 100 ms tối thiểu.
- **P3.** `app.py:6–15`, `src/robot_bringup/package.xml:8–35`,
  `gui/qt_robot_panel.py:386–423`, `gui/robot_control.py:13–27`. Bổ sung
  hướng dẫn dependency PyQt6 trên Ubuntu Native và trạng thái firmware/lease/
  nguồn IMU. Chọn cách duy trì GUI Tk và parser cũ sau khi đã ổn định giao thức.
  Giữ bản RViz lưu tay cho đến khi người dùng quyết định cần đưa vào source.

Chỉ chuyển sang thử bench có motor sau khi có định danh firmware và điều kiện
an toàn trong [SAFETY_REVIEW.md](SAFETY_REVIEW.md). Dữ liệu nghiệm thu LiDAR và
cấu hình NTP/USB/IP hiện có được xem là đầu vào của công việc sau.
