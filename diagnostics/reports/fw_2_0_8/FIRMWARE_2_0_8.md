# Firmware doan-drive-2.0.8 · PASS_OFFLINE · 2026-12-06

Build: `diagnostics/results/fw_2_0_8.20261206_153009/firmware/robot_drive.ino.bin` 297 856 byte, SHA256
`464e68fd0e2f714856e549979be22ef49c6c7a7f0636fcfb2d951e4c89bd88f5`. FQBN esp32:esp32:esp32s3, Core 2.0.17, -Os.
Backup trước sửa: `diagnostics/backups/fw_2_0_8.20261206_153009/` (SHA256SUMS). `drive_safety.h` không đổi.

## Thay đổi so với 2.0.7
1. **Hàng đợi 4 dòng lệnh** thay cho 1 dòng chờ. 2.0.7 bỏ dòng thứ hai hoàn tất trước khi loop() xử lý
   dòng đầu (SYNC 'P' cạnh 'V'), gây WATCHDOG khi vẫn đang gửi V (bench 15:18). Đối chứng:
   `counter_test_2_0_7.txt` — 2.0.7 "V accepted after P+V in one read: NO (dropped)". Byte dừng
   `^ ~ !` và ensureStop xóa hàng đợi; dòng > 50 ms trong hàng đợi bị bỏ qua (như cũ).
   Telemetry `drop`: số dòng bị bỏ vì hàng đợi đầy.
2. **Khôi phục bus I²C lúc khởi động**: SDA bị giữ thấp ⇒ tối đa 9 xung SCL rồi START/STOP.
   Telemetry `bus`: số xung đã dùng (0 = bus rảnh, -1 = SDA vẫn thấp).

## Kiểm thử offline (`diagnostics/results/fw_2_0_8.20261206_153009`)
- Runner 15/15 (thêm command_queue), deadline_matrix giống hệt 2.0.2 (thời gian STOP không đổi).
- command_queue_test 5 ca; serial_race 3 ca; bench tool 24/24; switch_firmware 20/20; wheel/IMU calib; SLAM launch; GUI smoke.
- Parser: chấp nhận `drop` (uint32) và `bus` (-1..9); khung 2.0.5–2.0.7 vẫn hợp lệ.

## Chưa xác minh
Phần cứng: chưa nạp. Cần thử trên giá lại (bench_motor_test chỉ chạy với 2.0.8). Hiệu quả khôi phục bus
với lỗi treo thật chưa chứng minh. `MOTION_APPROVED_FIRMWARE` vẫn rỗng. Chuyển động NO-GO.
