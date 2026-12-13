# System consistency check · FW-2.0.5-OFFLINE · 20261206_124441

**Nhiệm vụ:** sửa firmware P1 (giới hạn tốc độ theo CPR đo) và P0 (thời hạn cấp điện độc lập với STOP phần mềm). Chỉ offline.

- **Bước 0:** backup SHA256 `diagnostics/backups/fw_2_0_5.20261206_124441/`; regression trước sửa 12/12 PASS (`diagnostics/results/fw_2_0_5.20261206_124441/before`).
- **Firmware:** source 2.0.5 (`robot_drive.ino`, `drive_safety.h`); binary 2.0.5 build PASS, `62f207283e4fa99f1880a2ef83bfb25eb00f06de69763477ddc4d77054822698`; **đang chạy trên board: 2.0.4** (quan sát 11:57 qua ROS); chưa nạp 2.0.5.
- **ROS:** `serial_protocol.FIRMWARE` 2.0.5, 2.0.4 vẫn được giám sát; `MOTION_APPROVED_FIRMWARE=()`. Overlay giám sát cần build lại để dùng.
- **Phần cứng / GPIO / I²C:** không đổi. MPU 0x69 = MPU6500, NCS đã nối 3,3 V (người dùng); định danh vật lý LIKELY qua tap test (thiếu đối chứng module IoT).
- **Robot–IoT:** IoT không còn dùng trên board (quyết định người dùng).
- **Regression:** runner 13/13 (thêm power_bound), các bộ test khác PASS_OFFLINE. Ma trận STOP giữ nguyên 13/27 FAIL_DEADLINE của lệnh STOP phần mềm.
- **Sai lệch còn mở:** P0 hành vi hết xung MKE-M18, I²C WCET, ngắt công suất độc lập (UNVERIFIED/BLOCKED); P2 encoder phải nhiễu; P2 dải speed 0–255 so với PI ±100.
- **GO/NO-GO:** GO offline; FLASH cần duyệt riêng; chuyển động **NO-GO**.

[Báo cáo firmware](../fw_2_0_5/FIRMWARE_2_0_5.md)

## Cập nhật 2026-12-06T15:26+07:00 · BENCH-2.0.7

- Firmware đang chạy: `doan-drive-2.0.7` (switch_firmware ghi+verify 15:05). Source = binary đăng ký trong `tools/switch_firmware.py`.
- Thay đổi so với 2.0.5: PWM % → thang 0–255 của MKE-M18; telemetry `ct`/`i2c_max_us`/`imu_max_us`; sửa race backlog Serial. `drive_safety.h` không đổi.
- Thử trên giá PASS_HARDWARE_BENCH: watchdog, STOP, DISARM, ESTOP, khóa ESTOP (`diagnostics/reports/stage_03/CHECKPOINT_B_RESULTS.md`).
- Bridge/GUI: `MOTION_APPROVED_FIRMWARE` vẫn rỗng; app.py chỉ giám sát.
- **GO/NO-GO: chuyển động NO-GO.** Blockers: ngắt công suất độc lập cho chạy trên sàn; firmware bỏ dòng lệnh thứ 2 khi có dòng chờ (P1); treo I²C sau reset (P1); tự hết xung MKE-M18 chưa đo; danh tính MPU LIKELY.
