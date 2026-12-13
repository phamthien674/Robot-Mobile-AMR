# Preflight — IMU-RVIZ-DISPLAY (20261206_002703)

**Nhiệm vụ:** hiển thị dữ liệu MPU Robot (0x69) trong RViz song song mô hình và LiDAR. Người dùng tạm bỏ qua IoT.

## Bước 0
- Manifest robot_iot.20261205_222614 khớp, trừ SYSTEM_BASELINE.yaml (đã cập nhật sau manifest khi ghi kết quả phần cứng 23:25 — thay đổi đã biết).
- Firmware đang chạy (quan sát gần nhất 23:25): doan-drive-2.1.0-iot, IMU 248/248, 24,8 Hz. Không mở cổng ESP32/LiDAR trong nhiệm vụ này.
- Sao lưu 5 file kèm SHA256: `diagnostics/backups/imu_rviz.20261206_002703/`.

## Thay đổi
- Mới: `src/robot_bringup/scripts/imu_markers` (MarkerArray `/robot/imu_markers`), test `diagnostics/reports/imu_rviz/test_imu_markers.py`.
- Sửa: CMakeLists (install), robot.launch.py (thêm node), 3 file .rviz (display MarkerArray).
- Không đổi firmware, bridge, EKF, Madgwick, calibration, GPIO/I²C. Không thêm phụ thuộc (rviz_imu_plugin chưa cài; dùng plugin mặc định).

## Regression (PASS_OFFLINE)
7 test mới (gồm node ROS chạy thật trên domain riêng), runner 12/12, ma trận STOP không đổi, GUI smoke, launcher, overlay build; lệnh legacy vẫn 644.

## Chưa xác minh
- Hiển thị trên RViz với board thật. Hướng trục IMU so với `imu_link` CAD (main_imu_verified=false); tư thế Madgwick có trôi yaw do gyro chưa hiệu chuẩn.

## GO/NO-GO
GO hiển thị giám sát. **NO-GO chuyển động.**

### Sự cố 00:30 — IMU không hiển thị (USB treo)
- 00:29:34 người dùng chạy `switch_firmware.py robot`; esptool `get_security_info` treo ở `usb_kill_urb` (trạng thái D, pid 19173), không bước nào hoàn tất, **không ghi flash** (metadata BLOCKED, steps rỗng). Firmware trên board vẫn là doan-drive-2.1.0-iot (lần quan sát cuối).
- 00:30:15 `app.py` khởi động: usb_bridge kẹt ở `tty_lock_interruptible` chờ cổng ESP32; driver LiDAR cũng kẹt D ở `usb_kill_urb` → lớp USB/IP (usbipd) treo. Dashboard: ESP32 chưa kết nối, LiDAR chờ scan, IMU chờ ESP32.
- Sửa công cụ (P1): esptool có giới hạn thời gian mỗi bước (90 s; read/write/verify 600 s), không chờ vô hạn tiến trình kẹt, Ctrl+C thoát rõ ràng; `app.py` từ chối khởi động khi còn esptool giữ cổng ESP32. Test: switch 19/19, launcher 7/7, runner 12/12.
- Khôi phục cần thao tác phía Windows (usbipd detach/attach hoặc rút cắm) — không thực hiện được từ WSL. Bằng chứng: `diagnostics/results/imu_rviz.20261206_002703/stuck_processes_0035.txt`.
