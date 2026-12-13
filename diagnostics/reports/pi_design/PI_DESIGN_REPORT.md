# Thiết kế PI vòng tốc độ bánh · 20261206_094938

**Trạng thái:** phân tích offline (PASS_OFFLINE). Không flash, không chạy động cơ. Giữ PI 0,08 / 0,5.

## Dữ liệu và mô hình
- Nguồn: `diagnostics/backups/legacy_bench_20261203/` (LEGACY_PROTOCOL_ONLY; firmware cũ có cùng PI, chu kỳ 20 ms, đầu ra ±100, chống bão hòa tích phân như `drive_safety.h`). Bánh chạy không tải trên bàn.
- 25 lượt vòng kín mỗi bánh (0,15–0,8 m/s, 4 hướng), fit mô phỏng vòng kín đầy đủ bằng bình phương tối thiểu.
- Mô hình: `v = sign(u)·max(|u|−d,0)`, `τ·dω/dt = K·v − ω`, đo bằng tốc độ trung bình chu kỳ trước.

| Bánh | K (count/s / đv) | τ (s) | Vùng chết d (đv) | Tốc độ tối đa u=100 | Sai số fit |
|---|---|---|---|---|---|
| Trái | 19,50 | 0,284 | 4,6 | 1861 count/s (~0,64 m/s) | 6,5 % |
| Phải | 19,32 | 0,243 | 4,2 | 1851 count/s (~0,64 m/s) | 5,8 % |

- PWM 255 vòng hở cho τ ≈ 0,03 s: khác dải 0–100 (τ ≈ 0,25 s). Nghi MKE-M18 giới hạn tốc độ tăng hoặc thang 255 khác; PI chỉ làm việc trong ±100 nên dùng mô hình vòng kín. UNKNOWN cần xác minh khi được chạy.
- Đường kính 65 mm, track 208 mm (người dùng đo); CPR 451,75 / 450,95.

## So sánh hệ số (bánh trái; bánh phải tương tự — xem `diagnostics/results/pi_design.20261206_094938/summary.txt`)
| kp / ki | Ms | PM | GM | Ramp 0,45 m/s² → 0,25 m/s: trễ max, ổn định, vọt lố | PWM dao động (std) | Có tải giả định τ×3, K×0,7 |
|---|---|---|---|---|---|---|
| **0,08 / 0,5 (hiện tại)** | 1,12 | 69° | 16,9 | 0,059 m/s · 0,62 s · 3,9 % | **1,35** | 1,94 s · 23 % |
| 0,08 / 0,8 | 1,21 | 56° | 15,7 | 0,052 · 0,86 s · 8,5 % | 1,44 | 2,0 s · 24 % |
| 0,10 / 1,0 | 1,22 | 56° | 12,6 | 0,043 · 0,80 s · 7,5 % | 1,76 | 2,0 s · 21 % |
| 0,243 / 1,01 (SIMC τc=θ) | 1,33 | 69° | 5,8 | 0,026 · 0,54 s · 2,0 % | 4,35 | 1,32 s · 9 % |
| 0,121 / 0,43 (SIMC τc=3θ) | 1,15 | 81° | 11,8 | 0,051 · 0,70 s · 0,8 % | 2,07 | 2,0 s · 13 % |

## Kết luận
1. Với động cơ đã nhận dạng (không tải), **0,08 / 0,5 là lựa chọn tốt nhất**: bền vững nhất (Ms 1,12, GM ~15–17), ổn định nhanh nhất theo ramp, dao động PWM thấp nhất (quan trọng vì encoder phải nhiễu). Không cần đổi firmware.
2. Khi xe chạy trên sàn, động cơ có thể chậm hơn. Nếu đo thật cho τ ≥ ~0,5 s thì cân nhắc SIMC kp ≈ 0,2, ki ≈ 0,9 (vọt lố ~10 % thay vì ~20 %), đổi lại PWM dao động ×3.
3. Đổi PI cần: sửa `drive_safety.h` (constexpr) + điều kiện `kp == .08 and ki == .5` trong `usb_bridge` + robot.yaml, flash, chạy lại regression an toàn. Cần duyệt riêng; chuyển động còn NO-GO.

## Việc cần làm khi Checkpoint B cho phép
Thử bước tốc độ trên sàn ở 0,1/0,2/0,25 m/s, ghi PWM và tốc độ (đã có trong telemetry v2), chạy lại script này với dữ liệu mới, xác minh vùng chết bằng quét PWM chậm, rồi UMBmark để có track hiệu dụng.

Tái lập: `python3 diagnostics/reports/pi_design/pi_identify.py --out <thư mục>` (~25 s). Bằng chứng: `diagnostics/results/pi_design.20261206_094938/`.
