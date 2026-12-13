# System consistency check · PI-DESIGN-TRACK · 20261206_094938

- Firmware chạy: doan-drive-2.0.4 (không đổi). Không flash, không chạy động cơ, không mở cổng.
- Thay đổi: `robot.yaml` track 0.208613076 → 0.208 (người dùng đo); đường kính 65 mm giữ nguyên (người dùng xác nhận). Sao lưu `diagnostics/backups/wheel_track.20261206_094938/`.
- PI: phân tích offline `diagnostics/reports/pi_design/PI_DESIGN_REPORT.md` → giữ 0,08/0,5. Không sửa firmware/bridge.
- Regression PASS_OFFLINE: runner 12/12, wheel_calib, slam_nav launch, GUI monitor smoke. Bằng chứng `diagnostics/results/pi_design.20261206_094938/`.
- Sai lệch còn mở: P1 drive_safety.h ghi cứng CPR cũ (giới hạn bánh phải ~0,274 m/s); P2 encoder phải nhiễu; UNKNOWN động học MKE-M18 ở PWM 255 vs ≤100; plant trên sàn chưa đo; UMBmark chưa làm.
- **NO-GO chuyển động** (Checkpoint B không đổi).
