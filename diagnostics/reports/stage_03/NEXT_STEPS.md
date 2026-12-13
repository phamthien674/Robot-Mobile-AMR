# Cổng nghiệm thu còn lại và chuẩn bị Nhiệm vụ 04A

Hiện chỉ hoàn tất phần chuẩn bị offline. Trình tự bắt buộc còn lại trong
Nhiệm vụ 03 là **Checkpoint A → xác minh firmware và handshake với nguồn
công suất ngắt → Checkpoint B → các bài an toàn không chuyển động →
xác nhận riêng từng bài cần chuyển động**. Kết quả T01–T12 hiện BLOCKED.
Chỉ đến các việc dưới đây sau khi nghiệm thu an toàn liên quan đạt.

1. **Encoder Counts Calibration.** Quay tay riêng từng bánh trong trạng
   thái ngắt công suất, dùng đánh dấu vòng và ghi nhiều lượt tiến/lùi.
   Xác nhận mỗi counter đúng joint và dấu. Dùng giá trị CPR từng bên và
   độ lặp lại, giữ nguyên baseline đến lúc có bằng chứng.
2. **PWM Dead Zone Identification.** Thiết kế lượt bench tốc độ thấp với
   quyền Calibration riêng qua firmware, watchdog, ESTOP và giới hạn
   hiện có. Đo ngưỡng bắt đầu chuyển động từng phía/từng chiều trong bước
   được duyệt. Dùng log encoder đã xác minh và ghi điện áp đo bên ngoài
   nếu có. Nhiệm vụ 03 không chạy lượt này.
3. **Motor Feedforward bằng Least Squares.** Sau khi có các lượt bench
   an toàn, fit riêng từng bánh/từng chiều theo output PWM và vận tốc đo;
   tách tập hiệu chỉnh/kiểm chứng và giữ PI hiện tại cho đến khi đánh giá
   thay đổi. PI calibration và UMBmark là các bước sau, chưa thực hiện.

Nguồn tiếp nối: [schema CSV](CALIBRATION_DATA_SCHEMA.md),
[kế hoạch và kết quả an toàn](HARDWARE_SAFETY_RESULTS.md).

## Vị trí dừng Nhiệm vụ 03A

Đang chờ xác nhận an toàn trước khi mở/reset ESP32, chưa tới bước chốt
lệnh ghi. Gửi kết quả kiểm kê từ Ubuntu thật. Sau xác nhận ngắt công suất,
đọc thông tin flash/bảo mật và sao lưu app đang chạy. Chốt lệnh upload
riêng sau khi biết slot và có bản rollback, rồi mới probe 60 giây.
[FIRMWARE_DEPLOYMENT.md](FIRMWARE_DEPLOYMENT.md)

### Cập nhật sau khi sao lưu

Đã lưu và verify toàn bộ app0 tại `0x10000`. Đã xác minh điều kiện kỹ thuật
để trình lệnh ghi app-only. Còn thiếu phê duyệt cuối cho thao tác ghi; nguồn
công suất phải tiếp tục ngắt. Sau ghi và verify mới thử HELLO/SYNC thật.
[Bản sao đã kiểm chứng](../../backups/stage_03/firmware/app0.cPLdnG/verify.log)

### Trạng thái mới nhất của 03A

- Ghi/verify v2, HELLO/SYNC, telemetry 60 giây và reconnect cùng boot
  đều đạt khi công suất ngắt. [Bằng chứng reconnect](../../results/stage_03/reconnect_03a.I2sIMh/postcheck.log)
- Dừng tại Checkpoint B. Trước khi cấp công suất cần xác nhận giá thử,
  vùng quanh bánh, điện áp và phương tiện ngắt công suất độc lập.
- Nhận diện MPU chính/phụ trước khi đưa IMU vào EKF. Kiểm thử đầu ra
  MKE-M18, ESTOP, watchdog và các bài có chuyển động còn chờ.
