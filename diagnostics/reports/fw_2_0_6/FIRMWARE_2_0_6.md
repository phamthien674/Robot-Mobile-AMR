# Firmware Robot doan-drive-2.0.6 (PWM scale fix + CONTROL_TIMING diagnostics)

Ngày 2026-12-06. Ưu tiên P1 (firmware/timing) + P2 (đầu ra động cơ). Chuyển động vẫn **NO-GO**.

## Vì sao

Bench run 14:44 (`diagnostics/results/bench_motor.20261206_144444`), giắc pin động cơ cắm, đèn MKE-M18 sáng:
PI tăng PWM 3→28 trong ~280 ms, driver ACK khớp, encoder **không đổi**, động cơ **im lặng hoàn toàn**
(người dùng), rồi FAULT/CONTROL_TIMING.

README MKE-M18 (https://github.com/makereduvn/MKE-M18-BD62130-I2C-MOTOR-DRIVER-MODULE): speed **0–255**,
payload timed = (duration_ms << 16) | speed. Firmware 2.0.0–2.0.5 gửi PWM % (0–100) nguyên giá trị vào
trường 0–255 ⇒ PWM 28 % thực tế 28/255 ≈ 11 % (~1,3 V ở 12 V); PWM 100 % chỉ 39 %. IoT dùng thư viện
MKE với khởi động 70/255.

## Thay đổi (chỉ `robot_drive.ino`; `drive_safety.h` không đổi)

- `driverSpeed(pct) = clamp(pct,0,100)·255/100` chỉ ở khung gửi MKE-M18. PI, telemetry `pwm`,
  `motor_ack_pwm`, giới hạn tốc độ 0,25 m/s, watchdog 200 ms, xung 40 ms, ngân sách STOP giữ nguyên.
- Telemetry thêm `ct` (nguyên nhân CONTROL_TIMING: 1 ghi I²C động cơ > 20 ms, 2 đọc IMU > 20 ms khi chạy,
  3 backlog Serial > 96 B, 4 chu kỳ điều khiển > 80 ms), `i2c_max_us`, `imu_max_us` (reset khi ARM).
  Parser host chấp nhận khung 2.0.5 (không có trường) và từ chối giá trị sai.

**Hệ quả:** cùng giá trị PI, điện áp ra lớn hơn 2,55 lần. Hệ số PI (kp 0,08, ki 0,5) và stall
`stallPwm` 25 % vẫn là tạm thời; cần PWM Dead Zone Identification / System Identification trên giá.

## Kiểm thử (PASS_OFFLINE)

| Hạng mục | Kết quả |
|---|---|
| Build arduino-cli, esp32:esp32:esp32s3, Core 2.0.17, -Os | PASS, 288192 B, SHA256 `007ec98884b141776ed18d28b653357a4ccbc19bdf795ffad38b3f9b9d975c70`; bootloader + partitions trùng byte 2.0.5 |
| Runner offline (mock, fault injection 22, deadline matrix, power bound + scale) | 13/13 |
| power_bound: 100 % = 255, 28 % = 71, PWM 60 % ⇒ 153; 3101 lần ghi, xung kết thúc ≤ 194,5 ms | PASS |
| bench tool 19/19, switch_firmware 20/20, wheel/imu calib, probe, SLAM/Nav, RViz, GUI smoke, launcher 7/7 | PASS |

Source SHA256 `bc959afb6b67df40b03e8a2d2c64e87d941c003bd39d40b62392f0dd4fb3eb08`. Bằng chứng: `diagnostics/results/fw_2_0_6.20261206_145114/`. Sao lưu: `diagnostics/backups/fw_2_0_6.20261206_145114/`.
Chưa nạp. `MOTION_APPROVED_FIRMWARE` vẫn rỗng.
