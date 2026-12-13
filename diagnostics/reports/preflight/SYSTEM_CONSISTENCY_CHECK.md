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

## 2026-12-06 · SLAM–AMCL–Nav2

Source và artifact Robot 2.0.8. Phiên bản gần nhất đã thử trên giá là 2.0.7. Runtime hiện tại UNKNOWN. SLAM–AMCL–Nav2 kiểm thử cấu hình 6/6 PASS_OFFLINE. Chuyển động NO-GO. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_SLAM_AMCL_READINESS_20261206.md)

## 2026-12-06 15:51 +07 · Giám sát

Overlay build PASS. Bridge nhận `imu=null`. Firmware runtime, wiring và luồng scan/odometry/TF thực tế chưa xác minh. Tự hành NO-GO. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_MONITOR_IMU_NULL_20261206.md)

## 2026-12-06 · Chẩn đoán MPU Robot

Đã đối chiếu các nhánh tạo `imu=null` trong source. Kiểm tra USB và telemetry trực tiếp bị chặn. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_IMU_TRIAGE_20261206.md)

## 2026-12-06 16:00 +07 · FAULT khi giám sát

Runtime tự khai báo 2.0.7 và FAULT. Chờ reason đầy đủ và mẫu telemetry. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_IMU_FAULT_20261206.md)

## 2026-12-06 16:01 +07 · MOTOR_I2C

Telemetry xác nhận lỗi I²C ở cả hai lệnh STOP. Firmware bỏ đọc MPU khi STOP chưa được xác nhận. Chuyển động NO-GO. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_IMU_MOTOR_I2C_20261206.md)

## 2026-12-06 · Kiểm tra trực tiếp MPU

Đối chiếu fixture và hồ sơ WHO_AM_I. Chưa có phép đo mới. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_MPU_DIRECT_20261206.md)

## 2026-12-06 16:04 +07 · Theo dõi IMU và FAULT

State vẫn FAULT/MOTOR_I2C. Chờ telemetry cùng phiên để kiểm ACK hiện tại. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_IMU_FAULT_FOLLOWUP_20261206.md)

## 2026-12-06 16:06 +07 · IMU có mẫu trở lại

Telemetry có sáu giá trị IMU và ACK STOP ở hai kênh. FAULT vẫn khóa, chuyển động NO-GO. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_IMU_RECOVERED_20261206.md)

## 2026-12-06 · Bản đồ SLAM trong RViz

Chuyển RViz khi nhận bản đồ SLAM đầu tiên hợp lệ. Build cách ly và regression offline PASS. Chưa kiểm trên xe. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_SLAM_RVIZ_MAP_20261206.md)

## 2026-12-06 · Điều khiển từ xa

Dashboard có tab Điều khiển. Phiên giám sát khóa chuyển động, firmware chưa được duyệt lái. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_REMOTE_TELEOP_20261206.md)

## 2026-12-06 · Kiểm tra lại Checkpoint B

Regression 15/15 nhóm offline và bench tool 23/23. Ma trận STOP vẫn ghi 13/27 FAIL_DEADLINE. Đo phần cứng BLOCKED, chuyển động NO-GO. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_CHECKPOINT_B_RECHECK_20261206.md)

## 2026-12-06 16:48 +07 · Checkpoint B giám sát với công suất ngắt

WSL thấy đúng ESP32. Runtime tự khai báo 2.0.7. 276 mẫu báo ACK STOP hai kênh, IMU có dữ liệu và FAULT còn khóa. Chuyển động NO-GO. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_CHECKPOINT_B_MONITOR_20261206.md)

## 2026-12-06 · Trước phép đo dừng điện

Kiểm tra trace và tiêu chí ngắt công suất. Chờ xác định phần cứng ngắt và dụng cụ đo. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_CHECKPOINT_B_CUTOFF_20261206.md)

## 2026-12-06 · Nguyên nhân FAULT/MOTOR_I2C

Xác định nhánh firmware khóa lỗi do ghi STOP thất bại. Nguyên nhân vật lý chưa xác định. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_MOTOR_I2C_CAUSE_20261206.md)

## 2026-12-06 · Chuẩn bị thử lại MOTOR_I2C

Đã xác nhận đúng ESP32 ở ttyACM0. Cổng đang có tiến trình giữ. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_MOTOR_I2C_RETEST_READY_20261206.md)

## 2026-12-06 · Thực hiện SLAM

Đã lưu và đọc lại bản đồ ROS. Chuyển động motor NO-GO. [Báo cáo](SYSTEM_CONSISTENCY_CHECK_SLAM_EXECUTION_20261206.md)

## 2026-12-06 · Chuẩn bị đối chiếu flash 2.0.7

SHA256 artifact 2.0.7 khớp manifest. ESP32 5CF7072537 hiện ở ttyACM0 và Python PID 39047 đang giữ cổng. Runtime theo ROS gần nhất là 2.0.7. Đọc flash chờ cổng rảnh và xác nhận ngắt nguồn công suất, đồng ý reset. Không mở cổng, viết flash hay thay đổi cấu hình.

## 2026-12-06 · Firmware để lái quét map

Source 2.0.8 đã có ARM/V có điều kiện, hàng đợi Serial và khôi phục bus. Hash artifact 2.0.7/2.0.8 khớp hồ sơ. Runtime ROS gần nhất 2.0.7 FAULT/MOTOR_I2C. Overlay monitor không cấp quyền lái. Regression mới 15/15, ma trận vẫn 13/27 vi phạm hạn STOP. [Log](../../results/slam_firmware_review_20261206/). Không thay source, wiring, Robot–IoT hay quyền lái. Đọc flash chờ xác nhận công suất ngắt và reset. Dừng điện/cutoff chưa xác minh, chuyển động NO-GO.

## 2026-12-06 · Readback ESP32 2.0.7

Người dùng xác nhận ngắt công suất và reset bootloader. Cổng ESP32 đã đối chiếu và rảnh. Readback 288192 byte từ 0x10000 khớp từng byte artifact 2.0.7, SHA256 1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569. Log tại diagnostics/results/readback_207.t1rkvegv/. Không ghi flash, không đo mới wiring/Robot–IoT hoặc dừng điện. Chuyển động NO-GO.

## 2026-12-06 · Logic bàn phím

Đối chiếu GUI, bridge và firmware; test PyQt offscreen với ROS mock PASS cho bốn hướng, bỏ auto-repeat, nhả phím, mất focus và khóa monitor. Log tại diagnostics/results/keyboard_review_20261206/keyboard.log. Runtime thực địa chưa kiểm mới; firmware 2.0.7 đã có readback trước. Không mở cổng, đổi code hoặc chạy motor. Chuyển động NO-GO.

## 2026-12-06 · Thử lại 2.0.8 offline

Binary SHA256 464e68fd0e2f714856e549979be22ef49c6c7a7f0636fcfb2d951e4c89bd88f5 khớp hồ sơ. Source/overlay 2.0.8, ảnh trên ESP32 đối chiếu gần nhất 2.0.7. 15/15 nhóm offline đạt, còn 13/27 vi phạm hạn STOP mô phỏng. Chưa kiểm lại GPIO/I²C, điện hoặc chạy đồng thời Robot–IoT. Chưa mở serial hay nạp. Chờ xác nhận riêng cho ghi flash và ngắt công suất hiện tại. Chuyển động NO-GO. [Log](../../results/fw_2_0_8_retest_20261206/)

## 2026-12-06 · Nạp và thử 2.0.8 với công suất ngắt

Người dùng xác nhận ngắt công suất và đồng ý nạp. Dừng riêng ROS USB bridge để nhả cổng. Sao lưu và verify 2.0.7, NVS và layout. Ghi duy nhất app0, verify PASS 2.0.8 SHA256 464e68fd0e2f714856e549979be22ef49c6c7a7f0636fcfb2d951e4c89bd88f5. [Metadata](../../backups/firmware_switch/20261206_174451_to_robot/metadata.json). Khởi động lại, hello protocol 2 / 2.0.8, 248/248 mẫu DISARMED, ACK [0,0], motor_i2c [0,0], IMU có mẫu, bus 0, drop 0. Probe ghi 4 frame invalid, 3 khoảng trống sequence. [Probe](../../results/fw_2_0_8_retest_20261206/probe.log). PASS phần cứng với công suất ngắt. Không cấp công suất, ARM hoặc chạy motor. Overlay vẫn khóa quyền lái. USB bridge phiên cũ đã dừng; cần mở lại dashboard để phục hồi ROS telemetry. Chưa xác minh dừng điện/cutoff hoặc chạy chung IoT. Chuyển động NO-GO.

## 2026-12-06 · Mở lại dashboard sau nạp

ESP32 không có tiến trình giữ trước khi mở app. RViz cũ PID 44320 giữ session.lock, đã đóng riêng tiến trình và xác minh khóa rảnh. Khởi động lại app.py monitor, USB bridge PID 44438 khởi động, Madgwick nhận mẫu IMU đầu tiên. Không đổi source, wiring, firmware, ROS hoặc Robot–IoT. 2.0.8 đã xác minh ở phép nạp trước; không có phép đo công suất mới. Chuyển động NO-GO.

## 2026-12-06 · Rà đường lái và SLAM sau nạp

WSL thấy ESP32 ttyACM0 và LiDAR ttyACM1. Phiên ROS vừa kiểm không có /scan và không nhận safety_state, log launch trước xác nhận shutdown sạch. Runtime cuối đã ghi 2.0.8 DISARMED khi công suất ngắt. GUI/bridge/firmware có đường lái tay, launcher đặt monitor_only=true và allowlist rỗng. Thông số track, CPR và PI có trong source nhưng chưa đủ chứng minh an toàn. Không thay code, firmware, dây hoặc IoT. Chờ dụng cụ đo và xác minh ngắt công suất độc lập. Chuyển động NO-GO.
