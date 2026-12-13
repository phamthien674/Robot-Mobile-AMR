# Firmware Robot doan-drive-2.0.7 (serial backlog race fix)

Ngày 2026-12-06. P1 (timing). Chuyển động vẫn **NO-GO**.

## Bằng chứng phần cứng dẫn tới bản này

Bench 15:01 với 2.0.6 (`diagnostics/results/bench_motor.20261206_150100`), xe kê, pin cắm:
- Bánh **quay tiến**, encoder khớp; PI giữ 150–200 counts/s (mục tiêu 177) ở PWM 11–18 %.
- I²C động cơ dài nhất 747 µs, đọc IMU 1698 µs (giới hạn 20 ms).
- Sau ~0,55 s: FAULT/CONTROL_TIMING, `ct=3` (backlog Serial). PWM/ACK = 0 ở mẫu kế tiếp, ESTOP.

## Nguyên nhân và sửa

`readCommands()` đọc tối đa 96 byte cho tới khi `Serial.available()` = 0, rồi kiểm tra lại
`Serial.available()` để phát hiện backlog. Ở 115200 baud một byte tới mỗi ~87 µs, nên byte kế tiếp của
dòng `V` đang truyền có thể tới ngay giữa hai lần kiểm tra ⇒ báo nhầm backlog. 2.0.7 chỉ báo khi đã đọc
đủ 96 byte trong một lần gọi **và** vẫn còn dữ liệu (backlog thật). Không đổi gì khác.

## Kiểm thử (PASS_OFFLINE)

- Test mới `serial_race_test.cpp` (mô hình UART: byte tới ngay sau khi bộ đệm trống): FAIL trên 2.0.6,
  PASS trên 2.0.7; 97 byte dồn vẫn FAULT ct=3; đúng 96 byte không lỗi. Kịch bản chèn lỗi 12 (240 byte) vẫn FAULT.
- Runner 14/14 (thêm serial_race), bench tool 19/19, switch_firmware 20/20, calib, probe, SLAM/Nav, GUI.
- Build 288192 B, SHA256 `1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569`, bootloader/partitions trùng 2.0.5. Source `8f183be512f57141bf6c1195839ed2368a8d8533621d250660dd5a1ee8688142`.

Bằng chứng `diagnostics/results/fw_2_0_7.20261206_150312/`. Sao lưu `diagnostics/backups/fw_2_0_7.20261206_150312/`. Chưa nạp; `MOTION_APPROVED_FIRMWARE` rỗng.
