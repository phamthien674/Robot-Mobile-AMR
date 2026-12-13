# 03B.1-VERIFY — Xác minh baseline và bản sửa watchdog

**PASS offline. Xác minh phần cứng BLOCKED. Checkpoint B vẫn NO-GO.**

Bước 0 đối chiếu SHA256 của source với snapshot gần nhất, manifest bảo toàn,
backup và hai artifact ứng dụng 03A/03B.1-FIX. So sánh executable của overlay
đã audit với source. Bốn executable legacy trong install mặc định vẫn
không có quyền thực thi. Giữ bằng chứng build ESP32-S3 và overlay Humble
đã PASS tại Bước 0 vì các file nguồn/đầu vào đang theo dõi và binary lưu
khớp checksum. Giai đoạn VERIFY chạy lại đúng nhóm test, không chạy launch.
[Bước 0](../preflight/SYSTEM_CONSISTENCY_CHECK.md) ·
[Toàn bộ log](../../diagnostics/results/stage_03/03b1_verify.EP5EBH)

| Điều kiện | Kết quả |
| --- | --- |
| Watchdog 200 ms, reserve STOP 45 ms theo source | Khớp baseline. |
| Tình huống P0 gốc | PASS offline. Khi mock vào vòng tại 195 ms, cả hai ghi khác 0 bị chặn. STOP được yêu cầu lúc 195/210 ms, so với 244/259 ms trước sửa. Bánh phải vẫn có thể nhận yêu cầu STOP sau mốc 200 ms trong điều kiện giả lập này. |
| I²C không ACK và bắt đầu ghi trước deadline nhưng kết thúc sau | F10 về FAULT/MOTOR_I2C, hai STOP báo lỗi, không ACK. F14 bắt đầu ghi bánh trái tại 120 ms, kết thúc 201 ms khi bus giả lập chậm, chặn ghi PWM bánh phải và FAULT/CONTROL_TIMING. Không suy ra thời gian driver mất công suất. |
| Suite | 28/28 regression, hai nhóm firmware mock, ca P0, 22/22 fault injection, 9/9 probe, 3/3 compatibility và PyQt6 offscreen đều PASS offline. |
| Runtime, timing vật lý và ngắt công suất độc lập | BLOCKED. Môi trường không thấy `/dev/serial/by-id/` và libusb lỗi -99. Chưa có xác nhận mới trước việc mở cổng có thể reset. Firmware hiện tại UNKNOWN. |

Vẫn cần xác nhận đúng ESP32/firmware, ngắt công suất độc lập và đo bằng chứng
I²C/driver trước khi xét Checkpoint B. Cần source IoT và wiring hai MPU
trước kiểm đồng thời. Không nạp, không mở cổng Serial, không cấp công suất,
không gửi ARM, ESTOP, PWM hay lệnh vận tốc trong lần VERIFY này.
[Trace deadline](../../diagnostics/results/stage_03/03b1_verify.EP5EBH/deadline.log) ·
[Trace F01–F22](../../diagnostics/results/stage_03/03b1_verify.EP5EBH/faults.log) ·
[Log USB](../../diagnostics/results/stage_03/03b1_verify.EP5EBH/usb_readonly.log)
