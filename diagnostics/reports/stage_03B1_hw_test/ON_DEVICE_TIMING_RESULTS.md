# Kết quả timing trên thiết bị

**BLOCKED. 0 mẫu timing mới từ ESP32-S3.** Không tạo CSV/biểu đồ vì không
có dữ liệu thật mới. Bộ log phiên này là HOST_HARNESS kiểm file và khả năng
quan sát USB, không phải capture timing. Capture 03A và mô phỏng 5.972 mẫu
HW-PREP giữ nguyên vị trí và loại bằng chứng cũ. Không chạy lại mô phỏng
trong phiên này.

| Profile 120 giây | Trạng thái và blocker |
| --- | --- |
| H01 DISARMED tải cơ bản | BLOCKED, cần USB, A2 và xác minh firmware/session. |
| H02 MPU định vị | BLOCKED, cần H01, nhận diện MPU và trace đọc I²C. |
| H03 MPU IoT | BLOCKED, thiếu source/wiring và nhận diện MPU phụ. |
| H04 Hai MPU | BLOCKED, chưa xác nhận bus, địa chỉ và việc lấy mẫu đồng thời. |
| H05 IoT thật | BLOCKED, thiếu source và kiến trúc runtime. |
| H06 UART tải cách ly | BLOCKED, chưa có fixture đã xác minh và chưa mở Serial. |
| H07 PI cách ly motor output | BLOCKED, chưa có fixture/vết đo cho PI mà output không đến MKE-M18. |
| H08 Robot–IoT | BLOCKED, chưa xác minh hỗ trợ chạy đồng thời và quyền sở hữu bus. |

Tần số PI, watchdog check interval, I²C/UART latency, mean/median/stddev/
percentile/MaxGap của các workload mới, số vi phạm deadline on-device,
STOP failure và loop overrun đều UNKNOWN. Source không cung cấp đủ trace
nội bộ qua telemetry DISARMED để suy các trị số này. STOP timing offline
lịch sử vẫn FAIL trong 13/27 ca mô hình; không chuyển số này sang dữ liệu thật.
Kế hoạch đo nằm trong phần đo timing của HW-PREP và TIMING_INSTRUMENTATION.
Không có file ON_DEVICE_TIMING_TEST_PLAN.md riêng trong tài liệu hiện có.
[Kế hoạch đã xác minh offline](../stage_03B1_hw_prep/HARDWARE_READINESS.md) ·
[Instrumentation đã thiết kế](../stage_03B1_verify/TIMING_INSTRUMENTATION.md)
