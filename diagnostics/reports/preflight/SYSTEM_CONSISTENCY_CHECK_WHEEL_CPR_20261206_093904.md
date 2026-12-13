# System consistency check · WHEEL-CPR-CALIB · 20261206_093904

**Nhiệm vụ:** chuẩn hóa và hiệu chuẩn encoder bánh (Encoder Calibration, bước 1). Không chuyển động động cơ.

## Bước 0
- Firmware chạy: `doan-drive-2.0.4` (HELLO qua bridge, DISARMED, PWM [0,0]); 33 Hz telemetry.
- Nguồn công suất động cơ ngắt; bánh quay tay. Encoder vẫn đếm khi ngắt công suất (PASS_HARDWARE).
- Công cụ `tools/wheel_calibration.py`: chỉ subscribe, không publisher/serial. Test 12/12 PASS_OFFLINE.

## Kết quả đo (PASS_HARDWARE, quay tay)
| Bánh | Lượt × vòng | Đếm/vòng | SD/lượt | Cũ |
|---|---|---|---|---|
| Trái | 4 × 10 | 451,75 | 1 đếm | 450,6 |
| Phải | 16 × 10 | 450,95 (SE 0,73) | 29 đếm | 494,8 |

Dấu đo được −1/+1 khớp robot.yaml và firmware. Không có crosstalk. Đứng yên 10 s không nhảy số.

## Thay đổi (người dùng duyệt: "Mỗi bánh một giá trị đo")
- `src/robot_bringup/config/robot.yaml`: left_counts 451.75, right_counts 450.95. Sao lưu: `diagnostics/backups/wheel_cpr.20261206_093904/`.
- Chỉ ảnh hưởng host (bridge odometry/joint states, lệnh m/s→count/s). Firmware không đổi.

## Sai lệch còn mở
- **P1** `firmware/robot_drive/drive_safety.h` ghi cứng CPR 450,6/494,8 trong giới hạn tốc độ/slew: bánh phải cho phép ~0,274 m/s thay vì 0,25 m/s. Sửa cần duyệt + flash + regression an toàn.
- **P2** Encoder phải nhiễu khi quay (SD 29 vs 1 đếm/10 vòng). Người dùng đã cắm lại giắc (SD giảm 31→15). Hướng xử lý: kiểm phần cứng; cân nhắc PCNT + glitch filter (đổi firmware, cần duyệt).
- Đường kính 65 mm chưa đo rollout; track vẫn CAD; PI 0,08/0,5 được tune với CPR cũ.

## Regression (PASS_OFFLINE)
Runner 12/12; wheel_calib 12/12; slam_nav launch 4/4; launcher 7/7; GUI monitor smoke PASS. Bằng chứng: `diagnostics/results/wheel_cpr.20261206_093904/`.

## GO/NO-GO
- GO: odometry dùng CPR mới sau khi build lại overlay giám sát.
- **NO-GO chuyển động** (Checkpoint B không đổi; thêm P1 giới hạn firmware ở trên).
