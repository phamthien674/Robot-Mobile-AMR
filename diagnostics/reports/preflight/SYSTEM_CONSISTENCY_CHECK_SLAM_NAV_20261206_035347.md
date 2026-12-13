# Preflight — SLAM-NAV-DRYRUN (20261206_035347)

**Nhiệm vụ:** kiểm tra SLAM Toolbox, AMCL, Nav2 và cho chạy được. Người dùng chọn: mở trong chế độ giám sát, Nav2 chạy thử không lái.

## Bước 0
- Manifest imu_rviz.20261206_002703: 5 file khác, đều do sửa sự cố USB 00:35 (switch_firmware, monitor_launcher, 2 test, baseline) — đã biết.
- Firmware: 00:54 ghi + verify Robot 2.0.4 (`firmware_switch/20261206_005404_to_robot`, app0 trước đó `iot`). Probe sau ghi chưa nhận → runtime UNKNOWN.
- Sao lưu kèm SHA256: `diagnostics/backups/slam_nav.20261206_035347/`. Regression trước sửa 12/12.

## Hiện trạng tìm thấy
Gói đã cài (slam_toolbox, navigation2, nav2_amcl/bringup/map_server/rviz_plugins); slam.yaml, map_panel (SLAM/lưu bản đồ), navigation_panel (AMCL/Nav2), nav_config (tham số theo footprint), bridge `/cmd_vel` + lease. Bị khóa trong chế độ giám sát.

## Thay đổi
- `gui/map_panel.py`: SLAM bật được khi giám sát.
- `gui/navigation_panel.py`: AMCL bật được; Nav2 "chạy thử, không lái" khi giám sát — không bao giờ phát lease True, phát False khi bật; vẫn dừng khi mất định vị.
- `gui/qt_robot_panel.py`: dòng trạng thái giám sát.
- Mới: `launch/slam.launch.py`, `launch/navigation.launch.py`; README.
- Không đổi firmware, usb_bridge, serial_protocol (allowlist rỗng), watchdog, EKF, calibration, GPIO/I²C.

## Regression (PASS_OFFLINE)
GUI smoke (thay assertion "khóa" bằng: SLAM/AMCL bật, Nav2 chạy thử, không lease True; đột biến heartbeat → FAIL như mong đợi), launcher 7/7 (thêm lease + /cmd_vel khi giám sát không ghi serial), launch 4/4, imu_markers 7/7, switch 19/19, runner 12/12, ma trận STOP không đổi, overlay build; legacy 644.

## Chưa xác minh
- Probe Robot 2.0.4 sau 00:54. Encoder có đếm khi đẩy tay với nguồn công suất ngắt. SLAM/AMCL/Nav2 trên dữ liệu thật.

## GO/NO-GO
GO: SLAM, AMCL, Nav2 chạy thử (giám sát). **NO-GO chuyển động.**
