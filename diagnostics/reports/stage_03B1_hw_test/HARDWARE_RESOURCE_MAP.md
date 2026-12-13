# Hardware Resource Map — mục tiêu Robot 2.0.3

| Tài nguyên | Giá trị theo thiết kế | Bằng chứng và giới hạn |
| --- | --- | --- |
| I²C | SDA GPIO8, SCL GPIO9, 100 kHz | Hai source dùng mapping này. Dây, pull-up, GND và điện áp thực tế chưa xác minh sau thay đổi. |
| MKE-M18 | Địa chỉ 7 bit `0x40` | Giữ địa chỉ firmware và timeout danh nghĩa 20 ms. ACK và ngắt công suất thực tế chưa xác minh. |
| MPU6500 IoT | Địa chỉ 7 bit `0x68`, AD0 LOW, WHO_AM_I dự kiến `0x70` | Giá trị theo source IoT. Firmware Robot 2.0.3 không giao dịch với địa chỉ này. |
| MPU6050 Robot | Địa chỉ 7 bit `0x69`, AD0 HIGH, WHO_AM_I dự kiến `0x68` | Theo lựa chọn người dùng và bản build Robot. AD0, đúng module, vị trí và hướng trục chưa được xác minh. |
| Encoder Robot | Trái GPIO4/5, phải GPIO6/7, ISR CHANGE ở kênh A | Giữ nguyên. IoT vẫn dùng riêng giải mã x4. |
| UART Robot | 115200, protocol v2 | Wire format giữ nguyên. Bridge chỉ monitor ở checkpoint hiện tại. |

Địa chỉ bus 7 bit của MPU6050 phụ thuộc AD0. Thanh ghi WHO_AM_I vẫn
đọc `0x68` khi thiết bị ở `0x69`.
[MPU-6000/MPU-6050 Register Map, WHO_AM_I](https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Register-Map.pdf#page=45).

## Trình tự xác minh khi có phê duyệt phần cứng

1. Xác nhận riêng AD0 HIGH của MPU Robot, AD0 LOW của MPU IoT, GND chung,
   mức logic nguồn và SDA/SCL phù hợp, công suất motor đã ngắt vật lý.
   Kiểm tra mỗi bus chỉ có một thiết bị điều khiển việc truyền I²C trong
   lúc đo (cách ly ESP32 khi dùng bộ kiểm tra ngoài).
2. Dùng bộ kiểm tra I²C ngoài đã xác minh có mức logic phù hợp. Một lượt
   chỉ kiểm tra ACK tại `0x40`, `0x68`, `0x69`, với timeout hữu hạn và
   dừng khi bus lỗi lặp lại. Ở `0x40` chỉ kiểm địa chỉ nếu driver có
   nguồn logic phù hợp. Ở hai MPU, đọc thanh ghi WHO_AM_I `0x75` bằng
   giao dịch ghi địa chỉ thanh ghi rồi đọc một byte. Giữ thao tác cấu
   hình MPU/driver ngoài phép kiểm này. Không nạp sketch scanner lên
   thiết bị đang giữ app0 IoT.
3. Đối chiếu nhãn, vị trí gắn và đường AD0 từng module. Sau khi triển
   khai app Robot theo Checkpoint FLASH, giữ công suất ngắt và quan sát
   telemetry v2, trạng thái DISARMED và accel/gyro của MPU Robot khi thay
   đổi tư thế thiết bị bằng tay trong điều kiện an toàn. Đối chiếu trọng
   lực, dấu trục và đáp ứng gyro với hướng lắp; lấy mẫu đủ dài để kiểm
   số khung lỗi, timeout, mẫu null và ổn định bus. Khi cần cô lập module,
   thay kết nối lúc hệ thống đã được ngắt nguồn đúng cách. ACK và WHO_AM_I
   chỉ xác minh đường truyền và loại chip. Giữ `main_imu_verified=false`
   đến khi có bằng chứng nhận dạng, vị trí và trục.

[Hồ sơ thay đổi](MAIN_IMU_ADDRESS_CHANGE.md) · [Recovery](FIRMWARE_READBACK_AND_RECOVERY.md).

## Kết quả chẩn đoán trực tiếp tại 0x69

Cảm biến Robot tại 0x69 ACK và đọc WHO_AM_I=0x70 lặp lại, phù hợp
MPU6500. Bảng phía trên mô tả cấu hình 2.0.3 trước lần xác minh này.
2.0.4 giữ địa chỉ Robot 0x69 và hỗ trợ ID 0x70. ID 0x68 của MPU6050 vẫn
được hỗ trợ tại 0x69. Không gửi giao dịch tới địa chỉ IoT 0x68.
Nguồn, hướng trục và dữ liệu accel/gyro trên phần cứng vẫn chưa được
nghiệm thu. [Bản sửa](MPU6500_ROBOT_FIX.md).
