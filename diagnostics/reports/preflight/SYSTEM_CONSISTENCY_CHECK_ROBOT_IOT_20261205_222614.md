# Preflight — ROBOT-IOT-MERGE (20261205_222614)

**Nhiệm vụ:** gộp firmware IoT `ESP32_Robot_Left_IoT.ino` (SHA256 8aca72a5…) với Robot 2.0.4 và nạp.
**Quyết định người dùng:** bỏ lái qua Wi-Fi; nguồn công suất động cơ đã ngắt.

## Bước 0
- Manifest workspace trước sửa khớp (iot_detect.20261205_221310). Sao lưu 5 file + source IoT kèm SHA256: `diagnostics/backups/robot_iot.20261205_222614/`.
- Regression trước sửa 12/12 PASS: `diagnostics/results/robot_iot.20261205_222614/before/`.
- Cổng ESP32 `5CF7072537` → ttyACM0, không tiến trình giữ. LiDAR `5B90000071` không mở.

## Firmware
| Lớp | Giá trị |
|---|---|
| Source | firmware/robot_iot (+ robot_drive.ino có hook) — doan-drive-2.1.0-iot |
| Binary | 754.960 B, SHA256 `638a75c7b30850c783a73293268b49cd472fee8407f43eea912a5c4cb15c6318`, Core 2.0.17 / IDF 4.4.7, FQBN esp32:esp32:esp32s3 DIO/80 MHz/4 MB, partition giống 2.0.4 |
| Đang chạy | IoT sketch (quan sát 21:40–22:10); chưa ghi bản gộp |
| ROS | overlay giám sát rebuild; KNOWN_FIRMWARE thêm 2.1.0-iot; MOTION_APPROVED_FIRMWARE = () |

Robot-only rebuild khác 2.0.4 đúng 64 byte (descriptor/ELF hash), cùng kích thước 288.000 B.

## Xung đột Robot–IoT và xử lý
- Động cơ: chỉ USB v2 của Robot; bỏ WebServer/MKE lib/PI/encoder x4 của IoT.
- Serial: IoT không in gì; luồng chỉ còn JSON v2 (mock kiểm từng dòng).
- I²C GPIO8/9 100 kHz: 0x40, 0x69 (Robot) và 0x68 (rung) đều trong `loop()`; rung bỏ qua khi RUNNING, khởi động lại FIFO sau khi dừng (mock kiểm không có giao dịch 0x68 khi RUNNING; thử đột biến làm test FAIL).
- CPU: task HTTP core 0 priority 1; loop core 1.
- Sửa lỗi POST hai lần của source IoT.
- Bí mật (AP password, token) nằm trong `firmware/robot_iot/iot_secrets.h` (gitignore, 600), không có trong log/báo cáo.

## Regression (PASS_OFFLINE)
Runner 12/12, ma trận STOP giống trước (vẫn 13/27 vi phạm đã biết), robot_iot mock PASS, switch_firmware 18/18, GUI smoke, launcher test, overlay build.

## Chưa xác minh
- Ghi flash, boot, probe v2 với bản gộp; IMU 0x69 và MPU rung 0x68 trên dây thật.
- Jitter loop/telemetry khi Wi-Fi + HTTP hoạt động; ảnh hưởng tới STOP khi RUNNING.

## GO/NO-GO
- GO: ghi bản gộp bằng `tools/switch_firmware.py robot-iot` khi người dùng xác nhận tại terminal.
- **NO-GO chuyển động** (Checkpoint B không đổi).

### Cập nhật phần cứng 23:25
- Ghi + verify app0 PASS (`firmware_switch/20261205_231822_to_robot-iot`). Probe sau EN/RST PASS: fw doan-drive-2.1.0-iot, 248/248 mẫu IMU, imu_null 0, DISARMED.
- Sai lệch P1: telemetry 24,8 Hz (2.0.4: 33,0 Hz), max tick gap 80 ms (2.0.4: 60 ms); vẫn trong giới hạn freshness 120 ms, 0 frame stale. Nguyên nhân nghi ngờ: thời gian I²C đọc FIFO rung trong loop làm chậm việc đẩy TX — chưa đo.
- IoT dashboard: UNKNOWN. Motion: NO-GO.
