# Firmware doan-drive-2.0.9 · PASS_OFFLINE · 2026-12-07

Build: `diagnostics/results/fw_2_0_9.20261207_002830/firmware/robot_drive.ino.bin` 297 840 byte, SHA256
`e3754b63d2e7df4ec60f5f7901d31f68c7b055309f5775e92148e8d67e2f6f9e`. FQBN esp32:esp32:esp32s3, Core 2.0.17,
arduino-cli 1.6.0. Bootloader và partitions trùng byte 2.0.8. Backup trước sửa: `diagnostics/backups/fw_2_0_9.20261207_002741/`.
Rebuild source 2.0.8 cùng máy cho cùng kích thước nhưng khác SHA256 (3811d6ed…) so với image đã đăng ký.

## Lý do
Thử trên sàn có mini PC (2026-12-07): FAULT RIGHT_ENCODER_OR_STALL khi PWM mới ~40 % (PI còn đang tăng),
PWM cả phiên median 31–37 %, max 64–68 %. Giới hạn 0,25 m/s và 0,45 m/s² làm tiến/lùi/quay chậm.
Chủ dự án yêu cầu cho động cơ chạy hết công suất.

## Thay đổi (chỉ `drive_safety.h` Limits + tên firmware)
| | 2.0.8 | 2.0.9 |
|---|---|---|
| Tốc độ tối đa mỗi bánh | 0,25 m/s | 0,60 m/s |
| Gia tốc (slew) | 0,45 m/s² | 1,0 m/s² |
| Stall: PWM tối thiểu | 25 % | 90 % |
| Stall: thời gian | 0,3 s | 1,0 s |

PI (kp 0,08, ki 0,5, kẹp ±100 %), watchdog 200 ms, tuổi lệnh 150 ms, ESTOP, timed pulse 40 ms không đổi.

Host: `serial_protocol.FIRMWARE` = 2.0.9, chỉ 2.0.9 được lái (2.0.8 còn trong danh sách known, chỉ giám sát).
Bridge: kẹp vx [-0,40; 0,50] m/s, wz ±3 rad/s, bánh 0,58 m/s / 1300 counts/s, gia tốc 1,0 m/s² và 4 rad/s².
Lái tay: tiến 0,50, lùi 0,35 m/s, quay ±2,5 rad/s.

## Kiểm thử offline (`diagnostics/results/fw_2_0_9.20261207_002830/offline`)
13/15 giống baseline trước sửa; deadline_matrix trùng 2.0.2. Hai mục fail có sẵn từ khi duyệt 2.0.8 cho chuyển
động (main_imu_python, verify_evidence đòi allowlist rỗng). Test cập nhật theo giới hạn mới: power_bound
(0,60/1,0, stall 90 %/1 s), firmware_mock (V vượt cap = 1400; mô phỏng stall 4 s), test_regression (kẹp
0,5/3,0), test_switch_firmware (nhãn robot-2.0.9) 20/20.

## Chưa xác minh
Chưa nạp. Cần thử trên giá rồi trên sàn: chiều quay, dừng, watchdog, ESTOP, và stall với bánh bị giữ.

## Sửa sau thử lần đầu (2026-12-07)
Đi thẳng/lùi bị DISARM ~0,4 s sau khi chạy, quay thì không. Nguyên nhân: `serial_protocol.parse` còn giới hạn
`target` ≤ 650 counts/s (2.0.8). Tiến/lùi 2.0.9 đặt ~1100 counts/s nên mọi mẫu bị loại, link coi như mất
sau ~80 ms và bridge DISARM; quay chỉ ~575 counts/s. Nâng giới hạn lên 1400 (cap 2.0.9 ≈ 1327). Firmware không đổi.
