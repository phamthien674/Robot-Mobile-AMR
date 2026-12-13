# Sửa nhận dạng MPU Robot tại 0x69

## Nguyên nhân xác minh được

Terminal người dùng boot được `robot-io-check-mpu-v1`. Thiết bị ở
`0x69` ACK lặp lại, đọc được một byte từ `WHO_AM_I` và trả `0x70`,
mã nhận dạng của MPU6500. Robot 2.0.3 chỉ chấp nhận `0x68` của
MPU6050 nên dừng cấu hình và gửi `imu:null`. Sketch chẩn đoán cũ
cũng dừng tại identity khác MPU6050, vì vậy log chưa có dữ liệu burst.
ACK và identity không xác nhận hướng lắp, bias hoặc mẫu IMU hợp lệ.

[Log người dùng](../../results/stage_03B1_hw_test/mpu6500_fix.seFVA2/operator_sample.txt) ·
[MPU6500 register map](https://www.ic-components.se/files/5b/MPU-6500.pdf) ·
[MPU6500 datasheet](https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/mpu-6500-datasheet2.pdf).

## Bản sửa Robot 2.0.4

- Vẫn truy cập duy nhất địa chỉ Robot `0x69`. Chấp nhận MPU6500
  `WHO_AM_I=0x70` và MPU6050 `WHO_AM_I=0x68` đã hỗ trợ trước đó.
  ID khác bị từ chối trước khi ghi thanh ghi. Địa chỉ MPU IoT `0x68`
  và mã nguồn IoT giữ nguyên.
- Dùng cùng thanh ghi dải đo, burst gia tốc/gyro 14 byte và đơn vị
  ±2 g, ±250 °/s đã kiểm theo tài liệu. Giữ v2, baudrate, GPIO, I²C
  timeout, watchdog, 45 ms reserve, PI và calibration. Chưa đổi DLPF
  hoặc thêm đường ghi actuator. Bridge nhận cả Robot 2.0.3 và 2.0.4
  ở chế độ giám sát. Allowlist ARM/V vẫn rỗng.
- 11/11 ca firmware mock MPU đạt, gồm MPU6500 hiện diện một mình,
  đồng thời MPU6500 IoT mô phỏng ở 0x68, đổi đơn vị và từ chối ID lạ.
  28 hồi quy, 22 fault injection, firmware harness, bridge, probe và GUI
  offline đạt. Ma trận giữ 13/27 vi phạm hạn hoàn thành STOP.
- Build ESP32-S3 với Arduino Core 2.0.17, FQBN `esp32:esp32:esp32s3`,
  DIO 80 MHz, 4 MB. Ảnh dài 288.000 byte, SHA256
  `9b06fc0718afca8d9cca9d5ad336ef861f0962ae9063c4ec6c3d2f7086b5af9d`.
  ELF ID `305ed421b1670243472b4ee047d289f69095ab29e196475c98df38cb5ed2b159`.
  Bảng partition compile khớp bản sao thực địa trước khi nạp chẩn đoán.

## Trạng thái triển khai

**Chưa nạp Robot 2.0.4.** Lần xác minh gần nhất ESP32 chạy sketch
chẩn đoán. Bản khôi phục Robot 2.0.3 và NVS ở `pre_mpu_fixture.2azJ84`
đã verify. Cần phê duyệt riêng cho ảnh 2.0.4, giữ nguồn công suất ngắt
và đóng miniterm. Trước khi ghi, xác minh lại đúng chip và cổng, metadata
boot app0, nội dung chẩn đoán thực tế, bản sao Robot và tình trạng NVS.
Chỉ ghi app0 rồi verify (sector dự kiến `[0x10000,0x57000)`), boot và
kiểm probe v2/DISARMED có mẫu IMU. Đối chiếu gia tốc, gyro và hướng trục
trước khi dùng trong EKF. Giữ `main_imu_verified=false` và Checkpoint B
NO-GO. Không dùng file bootloader hoặc partition của build để triển khai.
[Binary](../../results/stage_03B1_hw_test/mpu6500_fix.seFVA2/firmware/robot_drive.ino.bin) ·
[Kết quả mock](../../results/stage_03B1_hw_test/mpu6500_fix.seFVA2/main_imu_mock.log).

## Phê duyệt app0 Robot 2.0.4

Người dùng xác nhận nguồn công suất đã ngắt và đồng ý ghi đúng binary
2.0.4 vào app0. Phiên agent chưa truy cập được USB. Script
[flash_robot_2_0_4.sh](flash_robot_2_0_4.sh) dành cho terminal Ubuntu thật.
Nó kiểm tra MAC, bảo mật, layout, bản sao và ảnh/nội dung NVS hiện hành,
rồi ghi và verify riêng app0, verify NVS và giữ ROM bootloader.
[Kiểm thử mock triển khai](../../results/stage_03B1_hw_test/mpu6500_fix.seFVA2/flash_script_mock.log).

## Nghiệm thu đọc MPU trên thiết bị

Robot 2.0.4 đã ghi 288.000 byte vào app0 0x10000; tất cả lệnh
esptool trả 0. Verify ảnh và NVS đều khớp trước boot. Sau reset,
probe người dùng cung cấp xác nhận protocol v2, firmware 2.0.4,
165/165 mẫu DISARMED có IMU và 0 mẫu imu:null, khoảng 33,03 Hz.
Một frame bị loại, sequence gap 1; không có timestamp lỗi, mẫu trùng
hay sai thứ tự. MaxGap theo tick 60,057 ms; host 54,277 ms.

PASS_HARDWARE cho nạp và đọc IMU trong phép thử 5 giây. Chưa có dữ
liệu thô để đánh giá bias, thang đo, hướng trục hoặc độ ổn định dài
hạn. Giữ main_imu_verified=false. Checkpoint B NO-GO.
[Verify flash và NVS](../../results/stage_03B1_hw_test/flash_2_0_4.FdGXv9/verify_robot.log) ·
[Probe người dùng](../../results/stage_03B1_hw_test/flash_2_0_4.FdGXv9/operator_probe_summary.json).

### Xác minh đường IMU ROS 2

Launch 19:46 có log `First IMU message received`. Người dùng đọc được
cả /imu/data_raw và /imu/data với frame imu_link. Mẫu raw có độ lớn gia
tốc 9,794 m/s² và gyro 0,0365 rad/s. Quaternion Madgwick có norm bằng 1.
Hai mẫu khác timestamp, không dùng để suy ra bias hoặc đánh giá lọc từng
mẫu. Cấu hình không có từ kế, yaw tương đối. Giữ EKF chỉ dùng encoder.
[Mẫu ROS](../../results/stage_03B1_hw_test/flash_2_0_4.FdGXv9/operator_ros_imu_samples.json).
