# Firmware doan-drive-2.0.5: giới hạn tốc độ theo CPR đo và xung có hạn

Ngày 2026-12-06. Chỉ build và kiểm thử offline. **Chưa nạp.** Checkpoint B vẫn **NO-GO**.

## Thay đổi so với 2.0.4

| Mục | 2.0.4 | 2.0.5 | Mức |
|---|---|---|---|
| CPR trong giới hạn tốc độ / slew (`drive_safety.h`) | 450,6 / 494,8 (bánh phải thực ~0,274 m/s) | 451,75 / 450,95 = robot.yaml, đúng 0,25 m/s | P1 |
| Thời lượng xung MKE-M18 mỗi lệnh chạy (`kPulseMs`) | 80 ms | 40 ms, kèm `static_assert` ràng buộc với reserve | P0 |
| Tên firmware | doan-drive-2.0.4 | doan-drive-2.0.5 | — |

Không đổi: protocol v2, GPIO, địa chỉ I²C (0x40, 0x69), watchdog 200 ms, reserve 45 ms,
mốc nhận PWM (< 135 ms), PI 0,08/0,5, ramp, state machine, parser, telemetry.

## Lý do (P0)

Lệnh chạy MKE-M18 là `(duration_ms << 16) | speed`
([README MKE-M18](https://github.com/makereduvn/MKE-M18-BD62130-I2C-MOTOR-DRIVER-MODULE)).
PWM chỉ được ghi khi lệnh còn trẻ hơn 135 ms; nếu giao dịch xong trong 20 ms thì xung 40 ms kết thúc
chậm nhất ở 135 + 20 + 40 = 195 ms, **trước hạn 200 ms, bất kể vòng lặp vào muộn hay STOP phần mềm
gửi trễ**. Với xung 80 ms của 2.0.4, mốc này là 235 ms.

Ma trận 27 ca của 03B.1 **không đổi** (`deadline_comparison` trùng byte với CSV 2.0.2): 13 ca
lệnh STOP phần mềm vẫn hoàn tất sau 200 ms khi vòng lặp bị trễ. Các ca đó được ghi nguyên. Điểm mới
là thời điểm driver hết lệnh cấp điện không còn phụ thuộc vào lệnh STOP đó.

## Giả định chưa xác minh (phải đo trên phần cứng trước khi mở khóa)

1. MKE-M18 thật **tự ngừng cấp điện khi hết thời lượng**. README không mô tả hành vi khi hết hạn
   (phanh hay thả trôi) và không nêu timeout của watchdog module.
2. Mỗi giao dịch motor xong trong 20 ms (IDF có nhánh chờ dài hơn; xem WCET_AND_SCHEDULING_ANALYSIS).
3. Xung 40 ms = 2 chu kỳ PI: nếu vòng lặp trễ > 40 ms, động cơ có thể ngắt quãng (an toàn, chỉ giảm êm).
4. Dải speed của module là 0–255; PI giới hạn ±100 nên công suất tối đa ~39 %. Không đổi trong bản này.

## Kiểm thử offline

| Nhóm | Kết quả |
|---|---|
| Runner `run_main_imu_offline.sh` (thêm `power_bound`, 12 → 13) | 13/13 PASS_OFFLINE |
| `fw_2_0_5/power_bound_test.cpp` | Frame mang 40 ms; 3101 lần ghi PWM được nhận ở mọi mốc vào 0–205 ms và giao dịch 0,63–20 ms: xung kết thúc muộn nhất 194,5 ms; 27/27 ca muộn không có PWM; giới hạn 553,06 / 552,08 counts/s |
| Cùng test với nguồn 2.0.4 (backup) | FAIL như mong đợi (628 lần ghi kết thúc sau 200 ms) |
| Hiệu chuẩn bánh 12, IMU 9, quãng đường 5, IMU RViz 8, launch SLAM/Nav 4, launcher 7, GUI giám sát | PASS_OFFLINE |
| Build arduino-cli 1.6.0, `esp32:esp32:esp32s3`, Core 2.0.17, `-Os` (giống 2.0.4) | PASS, 288000 B; bootloader và bảng phân vùng trùng byte 2.0.4 |

Source `robot_drive.ino` SHA256 `03b8fd454298a4950f68563dd0037f21e4bfcb85b67bca05d56e7435ab5fd85f` · App `62f207283e4fa99f1880a2ef83bfb25eb00f06de69763477ddc4d77054822698`
· Bằng chứng: `diagnostics/results/fw_2_0_5.20261206_124441/`.

## Bridge và công cụ

`serial_protocol.FIRMWARE` = 2.0.5; 2.0.4 giữ trong `KNOWN_FIRMWARE_VERSIONS` để giám sát board hiện tại.
`MOTION_APPROVED_FIRMWARE` vẫn rỗng. Công cụ hiệu chuẩn chấp nhận 2.0.4 và 2.0.5.
`tools/switch_firmware.py robot` trỏ tới ảnh 2.0.5 (người dùng duyệt chuẩn bị nạp); 2.0.4 vẫn được nhận diện.

## Còn mở cho Checkpoint B

Đo hành vi hết xung và STOP của MKE-M18 trên giá (bánh treo), I²C WCET thật, ngắt công suất độc lập
phần cứng, encoder phải nhiễu (P2). Chuyển động: **NO-GO**.
