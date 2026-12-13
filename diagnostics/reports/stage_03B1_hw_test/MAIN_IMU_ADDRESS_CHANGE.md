# Đổi địa chỉ MPU chính — 03B.1-HW-TEST

**GO_OFFLINE · BLOCKED_HARDWARE · FIRMWARE DEPLOYMENT NOT READY · Checkpoint B NO-GO.**

Bước 0 đã đối chiếu checksum source Robot trước chỉnh sửa, binary 2.0.2,
backup A2 và 18 file IoT đã lập kiểm kê. Source IoT giữ nguyên. Overlay máy
đang dùng giữ nguyên và hồ sơ phiên bản A2 vẫn là app0 `UNKNOWN_IMAGE`,
`PROBABLE_SOURCE_MATCH` với IoT; runtime hiện hành UNKNOWN.
[Preflight](../../results/stage_03B1_hw_test/main_imu_2_0_3/preflight.log) ·
[Backup file Robot trước sửa](../../backups/main_imu_address.of2QX5/SHA256SUMS).

## Thay đổi triển khai

| File | Thay đổi |
| --- | --- |
| `firmware/robot_drive/robot_drive.ino` | MPU chính từ 0x68 sang 0x69 cho cả cấu hình và đọc sample. Trước khi cấu hình, đọc WHO_AM_I tại 0x69 và chấp nhận giá trị 0x68 theo MPU6050. Không thử bus address 0x68. Firmware ID 2.0.3. |
| `firmware/robot_io_check/robot_io_check.ino` | WHO_AM_I chỉ gửi tới 0x69, log ghi địa chỉ để đối chiếu. ACK MKE-M18 vẫn ở 0x40. |
| `src/robot_bringup/scripts/serial_protocol.py`, `usb_bridge` | Robot 2.0–2.0.3 nhận diện cho monitor, allowlist ARM/V rỗng khi chưa có phê duyệt. Giữ protocol v2. Log khi IMU null có địa chỉ 2.0.3. |
| `diagnostics/reports/stage_02/firmware_mock/Wire.h` và `stage_03B1_verify/test_verify_evidence.py` | Mock WHO_AM_I theo register/address. Kiểm chính sách hiện hành khóa ARM/V và tập chính xác một bản khi giả lập phê duyệt. |
| `diagnostics/reports/stage_03B1_hw_prep/identify_app_readback.py` | Đăng ký artifact 2.0.3 và xác minh manifest khi nhận dạng ảnh. |
| `diagnostics/reports/stage_03B1_hw_test/main_imu_mock_test.cpp`, `test_main_imu_address.py`, `run_main_imu_offline.sh` | Harness kiểm địa chỉ và các lỗi MPU, bridge/launch gate, runner hồi quy offline. |

Nguồn dữ liệu bị từ chối khi không ACK, đọc thiếu hoặc sai WHO_AM_I,
công bố dưới dạng `imu:null` theo schema hiện có. Bridge bỏ publish raw
IMU cho mẫu null và log cảnh báo có throttle. Khởi tạo chỉ thử lại khi
đã dừng, giữ đường đọc MPU đang chạy dưới kiểm tra deadline hiện có.
Giữ watchdog 200 ms, reserve 45 ms, timeout danh nghĩa 20 ms,
GPIO/bus 100 kHz, dải đo, DLPF, chu kỳ lấy mẫu, PI và encoder.
Giữ `main_imu_verified=false`; mô phỏng launch kiểm chứng cấu hình EKF
encoder-only ngay cả khi có pose và bias. [Hardware Resource Map](HARDWARE_RESOURCE_MAP.md).

## Kết quả offline và build

| Nhóm | Kết quả |
| --- | --- |
| MPU mock | 7/7 PASS: chỉ MPU Robot, mất MPU, chỉ MPU IoT, cả hai, sai WHO_AM_I, lỗi đọc, I²C kéo qua watchdog. Harness theo dõi địa chỉ và xác nhận STOP hai kênh tại MKE 0x40. |
| Bridge/launch bổ sung | 3/3 PASS: khóa lệnh, null không publish, gate EKF. |
| Hồi quy, fault-injection, harness firmware | 28/28 PASS dưới giả lập với quyền đã duyệt, 22/22 PASS, hai nhóm C++ PASS. Các tình huống ESTOP và STOP failure cũ giữ assertion. |
| Deadline | CSV 27 ca khớp từng byte với 2.0.2. **13/27 FAIL_DEADLINE** cho hoàn thành STOP. Tại ca 195 ms với mỗi STOP 15 ms, STOP trái 195–210 ms, phải 210–225 ms. |
| Probe, Bridge, bằng chứng, GUI | 9/9 probe, 3/3 compatibility, 2/2 evidence và PyQt6 offscreen PASS. |
| ESP32 build | Hai sketch PASS offline. FQBN `esp32:esp32:esp32s3`, Arduino Core 2.0.17, ESP-IDF 4.4.7, DIO/80 MHz/4 MB, layout mặc định khớp bảng A2. |
| ROS 2 | Colcon PASS trong overlay riêng. Đã kiểm prefix và file parser cài đặt. Sau kiểm, bốn executable đã được cách ly ở overlay thử nghiệm như overlay mặc định. |
| Hardware | BLOCKED: AD0/dây/module chưa xác minh, firmware chưa nạp, chưa đo timing phần cứng hoặc ngắt công suất. |

Chạy lại từ gốc workspace với
`bash diagnostics/reports/stage_03B1_hw_test/run_main_imu_offline.sh "$(mktemp -d)"`.
Mô phỏng lỗi hiện giữ nguyên kết luận NO-GO; thời gian thực trên ESP32,
I²C WCET, thời gian mất công suất và thời gian dừng cơ học còn chưa có.
[Log và kết quả](../../results/stage_03B1_hw_test/main_imu_2_0_3/).

## Binary mới và triển khai có điều kiện

- **doan-drive-2.0.3**, protocol v2, ảnh application **288.000 byte**.
- SHA256
  `4246fec617395466fe6d0cb86355099157828bc1154ca4ba65e3b7809d1d341c`.
- ELF build ID theo descriptor
  `1c76c29608c834d929772bc129841ee93639298899887b5f10a28c5be33bc8b0`.
- Ảnh vừa app0 A2 `0x10000`, 1.310.720 byte. Phạm vi sector dự kiến
  `[0x10000,0x57000)` khi chỉ ghi ảnh này. Layout vật lý cần xác nhận lại
  trước triển khai. Binary 2.0.2 lưu riêng làm lịch sử.
- Checkpoint NVS cần phê duyệt đọc riêng `0x9000` dài `0x5000`, bảo quản
  riêng tư, SHA256 và verify. Bản app0 A2 là ứng viên rollback IoT.
  Checkpoint FLASH cần phê duyệt riêng đúng binary 2.0.3 sau xác minh
  board, boot selection, sao lưu dữ liệu và nguồn công suất đã ngắt.
  Giữ quy trình verify ảnh trước boot. Lượt này chỉ kiểm thử offline.

[Binary 2.0.3](../../results/stage_03B1_hw_test/main_imu_2_0_3/firmware/robot_drive.ino.bin) ·
[SHA256 và options](../../results/stage_03B1_hw_test/main_imu_2_0_3/firmware/SHA256SUMS) ·
[Recovery](FIRMWARE_READBACK_AND_RECOVERY.md).
