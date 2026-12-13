# Timing instrumentation

## Đã triển khai offline

Harness mới nhận mốc vào loop và thời gian STOP riêng, giữ nguyên các test
trước. Capture CSV chứa entry_us, độ dài mỗi giao dịch giả lập, start/end
trái/phải và cờ FAIL_DEADLINE nếu hoàn tất sau 200 ms. Trace bổ sung ghi opcode,
start/end và mã lỗi, state sau đường kiểm tra, ca V commit và synthetic
workload. Python kiểm đúng số hàng, các mốc, công thức kết thúc và số 13 ca
violation, đồng thời so ma trận 2.0.1/2.0.2. Việc ghi thực hiện phía host trong
harness, sau event; không thêm timestamp hay ký tự vào UART firmware.
Sửa commit V tái dùng tick đọc một lần; chi phí nhánh kiểm dự phòng và tổng
WCET ESP32 chưa đo. Build size có trong hồ sơ firmware.
[Harness](deadline_matrix.cpp) · [Test instrumentation](test_verify_evidence.py) ·
[CSV](../../results/stage_03B1_verify/run.YFwjYR/deadline_matrix_2.0.2.csv)

## Phép đo tối thiểu 120 giây mỗi điều kiện ở phiên được duyệt

| Chế độ | Điều kiện và đại lượng đủ cơ sở |
| --- | --- |
| A DISARMED, không tải IoT | ESP32 đúng firmware, motor power ngắt; đo loop/encoder, I²C burst MPU chính, UART processing, rate/drop telemetry, jitter, free heap. DISARMED không đo PI RUNNING. |
| B DISARMED, có tải IoT | Chỉ khi firmware tích hợp và wiring hai MPU đã xác minh. Ghi nghiệp vụ IoT, read rate từng bus, stats heap/stack và CPU theo task/core; đối chiếu với A. |
| C Diagnostic output bị vô hiệu hóa | Dùng build đo tách riêng, stub actuator hoặc fixture cách ly/confirm chặn mọi ghi motor thật, vẫn ngắt công suất. Ghi loop PI và watchdog trong model chạy, STOP start/end ra stub và deadline; logic analyzer tùy cấu hình đo bus an toàn. |
| D Workload kết hợp | Chỉ sau khi biết IoT thực chạy song song. Truyền tải xác định, bao gồm logging/FFT/network reconnect hợp lệ, so với A–C, thu data loss/queue drop và deadline misses. |

Chọn môi trường an toàn, không chập I²C, rút dây có điện, giữ bánh quay
hoặc bỏ qua watchdog/ESTOP. Tăng tải chỉ bằng harness hoặc fixture cách ly
đã được duyệt; không gửi ARM hoặc PWM khác 0 vào driver thật trong nhiệm vụ.
Phần cứng BLOCKED vì không có cổng trong phiên và nhiệm vụ cấm mở Serial.

Thiết kế diagnostic kế tiếp dùng tick monotonic và trace cố định kích thước
ở RAM. Marker trước/sau watchdog, PI, encoder snapshot, read MPU, lock
acquire, write motor và UART. Chụp vòng lặp period/execution/overrun,
watchdog check interval/detection latency, reference age/remaining budget,
duration từng motor/MPU và thời gian chờ mutex nếu hook lớp driver,
STOP start/end/mã return từng bánh, missed deadline, timeout và STOP failure.
Phần IoT bổ sung task runtime/queue drop nếu source có; min free heap,
stack high-water mark và CPU utilization khi phiên bản đo hỗ trợ.
Không đo được mutex từ timestamp bao quanh toàn bộ API. Ghi “UNKNOWN”
nếu thiếu hook. Giới hạn tốc độ dump và dung lượng UART từ số byte thực
tế; ưu tiên đọc sau phép đo hoặc khung chẩn đoán thưa, cập nhật counter
drop thay vì block khi đầy. Đo riêng overhead bật/tắt instrumentation
và ghi min/mean/median/P95/P99/max/MaxGap cho từng chế độ, tách clock MCU
và host; các percentile không phải WCET. Đồng bộ trace logic analyzer
trước khi đối chiếu ACK, công suất và dừng cơ học.
