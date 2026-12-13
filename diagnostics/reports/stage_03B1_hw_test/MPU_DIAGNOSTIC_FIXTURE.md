# Sketch chẩn đoán MPU Robot trên ESP32-S3

Telemetry hiện hành do người dùng gửi có DISARMED, motor_i2c [0,0] và
imu:null. Hai lệnh STOP đã được ACK trong mẫu này. Người dùng không có
USB–I²C hoặc ESP32 dự phòng. Đã mở rộng sketch robot_io_check, giữ nguyên
firmware Robot 2.0.3 và source IoT.

## Phép đọc

- Serial 115200. Bus GPIO8/9, 100 kHz, Wire timeout 20 ms.
- Sketch kiểm ACK MKE-M18 0x40 với giao dịch địa chỉ, không gửi payload.
  MCU không phát ARM, PWM, STOP hay lệnh motor trong sketch này.
- Với MPU Robot 0x69, chỉ thăm ACK và ghi con trỏ thanh ghi để đọc.
  Không tiếp cận địa chỉ IoT 0x68 và không ghi giá trị cấu hình MPU.
- Nếu ACK được và thanh ghi 0x75 trả 0x68, đọc PWR_MGMT_1 và thử đọc
  14 byte từ 0x3B. Bit sleep có thể bằng 1 nếu MPU chưa được firmware
  đánh thức. Burst đủ byte chỉ xác nhận đường đọc, chưa chứng minh sample
  mới hoặc IMU hoạt động đầy đủ khi cảm biến đang ngủ.
- Nếu ACK lỗi, kiểm nguồn, GND, AD0 và bus. Nếu WHO_AM_I khác 0x68,
  xác định model/phần cứng trước khi sửa hỗ trợ trong Robot. Nếu identity
  và burst đúng, kiểm tiếp các lệnh ghi cấu hình của Robot; sketch này
  cố ý chưa thử các lệnh đó.

## Binary chẩn đoán và kế hoạch khôi phục

Định danh log: `robot-io-check-mpu-v1`. Build ESP32-S3 bằng FQBN
`esp32:esp32:esp32s3`, Arduino Core 2.0.17, DIO/80 MHz/4 MB. Binary app
276.992 byte, SHA256
`47a2594b9f96d6870e2c44a0bb9a2fa2d802051ace9521cb1e49dcdb92ff6316`.
Bảng partition compile bằng bảng đọc A2; vùng sector dự kiến khi ghi tại
0x10000 là `[0x10000,0x54000)`. Build và kiểm thử mock ACK/NACK, ID sai,
burst đủ/thiếu byte đều PASS_OFFLINE.
[Binary](../../results/stage_03B1_hw_test/mpu_fixture.2uw3RM/firmware/robot_io_check.ino.bin) ·
[Log mock](../../results/stage_03B1_hw_test/mpu_fixture.2uw3RM/mock.log).

**Chưa duyệt ghi.** Với duy nhất một ESP32, việc nạp tạm sẽ thay app0
đang chứa Robot 2.0.3. Trước khi triển khai phải dừng app, xác nhận nguồn
công suất ngắt và cổng rảnh, đối chiếu lại chip/partition/OTA/security,
sao lưu và verify app0/NVS **hiện tại** riêng tư, rồi duyệt ghi đúng binary
chẩn đoán. Bản A2 trước đây chứa ảnh IoT, cần giữ riêng cho mục đích khôi
phục IoT. Chỉ ghi và verify app0. Sau khi lấy log chẩn đoán, phê duyệt
riêng việc ghi lại app0 Robot và verify; kiểm handshake DISARMED khi
công suất vẫn ngắt. Chưa đo trên thiết bị và chưa ghi flash trong lượt này.
Checkpoint B vẫn NO-GO.

## Phê duyệt triển khai

Người dùng xác nhận đã ngắt vật lý nguồn công suất motor và duyệt sao lưu
rồi ghi tạm sketch diagnostic vào app0. Phiên Codex vẫn thiếu cổng by-id;
chưa sao lưu hoặc ghi thiết bị. Script
[flash_mpu_fixture.sh](flash_mpu_fixture.sh) dùng terminal Ubuntu thật.
Script xác minh ROM, layout, app Robot hiện hành, sao lưu toàn app0 và
NVS vào thư mục riêng, verify bản sao, rồi ghi và verify sketch tại
0x10000. Test mock xác nhận lỗi verify backup chặn toàn bộ ghi flash.
[Log mock](../../results/stage_03B1_hw_test/mpu_fixture.2uw3RM/flash_script_mock.log).

Nếu PASS, giữ nguồn motor ngắt và lấy log ở 115200 khi nhấn EN/RST
không giữ BOOT. Không mở app.py khi đang dùng sketch chẩn đoán.
Phê duyệt hiện tại áp dụng cho lần ghi diagnostic; chưa tiến hành rollback.

## Ghi app0 trên thiết bị — PASS_HARDWARE

Terminal người dùng đã xác minh đúng ESP32-S3, layout và ảnh Robot 2.0.3
trước khi ghi. Toàn app0 Robot 1.310.720 byte và NVS 20.480 byte đã đọc,
verify với flash và lưu manifest trong pre_mpu_fixture.2azJ84. Ảnh
robot-io-check-mpu-v1 dài 276.992 byte đã được ghi vào 0x10000 và verify
khớp digest. NVS tiếp tục verify khớp sau ghi, trước khi boot. Toàn bộ
mã thoát esptool và log là 0.

ESP32 còn ở bootloader. Chưa có đọc ACK, WHO_AM_I hoặc burst trên phần
cứng từ sketch này. Chưa khôi phục Robot và giữ Checkpoint B NO-GO.
[Log trạng thái](../../backups/stage_03B1_hw_test/firmware/pre_mpu_fixture.2azJ84/status.log) ·
[Verify](../../backups/stage_03B1_hw_test/firmware/pre_mpu_fixture.2azJ84/verify_diagnostic.log).

## Kết quả UART thực tế

Sketch boot thành công. Bus OK, MKE-M18 address probe trả 0, MPU Robot
0x69 ACK và WHO_AM_I trả 0x70 (MPU6500). Sketch dừng ở gate identity
MPU6050 nên không thu được burst trong phiên này. Bản Robot 2.0.4 đã
build và chưa nạp. [Bằng chứng và bản sửa](MPU6500_ROBOT_FIX.md).
