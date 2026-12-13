# WCET và scheduling

Nguồn kiểm tra là Arduino ESP32 Core 2.0.17 và Wire 2.0.0 đi kèm, API/nguồn
ESP-IDF 4.4.7, FreeRTOS 10.4.3, tài liệu MKE-M18 và source sketch.
Robot dùng frame MKE-M18 trực tiếp, không có thư viện vendor được link
riêng. Phiên bản firmware MKE-M18 và thư viện IoT đang chạy UNKNOWN.
SDK ghi Arduino running core 1, FreeRTOS tick 1000 Hz, chưa có trace
task/IRQ/priority từ board thật.
[ESP-IDF I²C source](https://github.com/espressif/esp-idf/blob/v4.4.7/components/driver/i2c.c) ·
[MKE-M18](https://github.com/makereduvn/MKE-M18-BD62130-I2C-MOTOR-DRIVER-MODULE)

| Thành phần | Nhịp hoặc cơ chế | Số đo/giới hạn hiện có | Hard upper bound và ảnh hưởng |
| --- | --- | --- | --- |
| Motion/watchdog | micros modulo, deadline 200 ms, reserve 45 ms; gọi đầu/cuối loop, quanh I/O, kiểm lại khi commit V | Model vào vòng đến 201 ms; detection/scheduling bên ngoài chưa đo | UNVERIFIED. Timeout không tự chạy khi task đang block. |
| Motor/STOP | Một transaction mỗi bánh, 100 kHz, 7 byte gồm địa chỉ và ACK | Khoảng 0,63 ms serialization tối thiểu; mock motor tới 81 ms, STOP tới 20 ms mỗi bánh; SDK nhận 20 tick | UNVERIFIED. Chờ lock và phase API khác nhau; PWM/STOP vật lý không suy ra từ return code. |
| Wire begin/end / mutex | Arduino Wire.cpp 398–516: beginTransmission lấy lock portMAX_DELAY; endTransmission(false) dàn repeated-start, requestFrom gọi i2cWriteReadNonStop; endTransmission(true) truyền timeout vào thân HAL | _timeOutMillis = 20. esp32-hal-i2c.c lấy bus lock riêng với portMAX_DELAY trước khi gọi IDF | UNVERIFIED. Mất quyền CPU, chờ Wire lock và HAL lock có thể ngoài ngân sách. Motor dùng i2c_master_write_to_device trực tiếp, vẫn chịu driver command mutex. |
| IDF I²C | i2c_master_cmd_begin lấy command mutex theo ticks_to_wait, dùng thời gian đã tiêu cho phép tính chờ event và reset FSM khi bus busy/timeout | V4.4.7 có floor I2C_CMD_ALIVE_INTERVAL_TICK = 1000 ms quy đổi tick, tức phép chờ queue có thể vượt 20 ms khi sự kiện không tới kịp | Code bác bỏ việc dùng 20 ms như trần tuyệt đối. Đây là phân tích nhánh source, không phải phép đo board hoặc giới hạn 1 giây. |
| MPU chính | Burst 14 data byte sau con trỏ, được bỏ qua nếu gate TX hoặc budget hạn chế | ~1,53 ms serialization tối thiểu ở 100 kHz; 60 ms giả lập F4; telemetry 2.0 từng 33 Hz DISARMED | ODR, mutex, read WCET và telemetry 2.0.2 UNKNOWN. STOP không thể ngắt một I/O đang block. |
| MPU phụ | Bus, rate và producer chưa có bằng chứng | Chỉ mô phỏng trì hoãn release loop | UNKNOWN; có thể tranh bus hoặc làm tăng jitter. |
| UART RX/TX và HELLO/SYNC | RX tối đa 96 byte/lượt, TX tối đa 64 byte khi FIFO có chỗ, UART 115200 8N1; HELLO thu hồi quyền cũ, SYNC không gia hạn | 64 byte ~5,56 ms trên dây, không phải CPU duration. HardwareSerial/HAL dùng mutex với portMAX_DELAY và uart_write_bytes đồng bộ | WCET UNKNOWN, TX-full và RX flood thử offline. JSON snprintf format số thực, parser và TX jitter cần đo riêng. |
| Encoder và PI | ISR cạnh A, snapshot trong critical section, danh định ≥20 ms; dt >80 ms FAULT | Encoder wrap, dấu và PI timing logic test offline. Tần số PI RUNNING thực UNKNOWN | Chờ spinlock, IRQ latency, PI/float/JSON và stack chưa đo. |
| IoT CPU/network/FFT/log | UNKNOWN firmware, task, queue và bus | D25–D28 mô phỏng tác động delay, không đo CPU hay Wi-Fi | Không có runtime mean/max/P95/P99 hoặc WCET kết hợp. |

T_stop_total = T_detection + T_scheduling + T_bus_wait + T_stop_left +
T_stop_right + T_overhead. Khi lấy 155 ms làm mốc reserve và giả định
mỗi API STOP mất tối đa 20 ms **bao gồm phần chờ driver và trả kết quả
tương ứng**, còn 5 ms cho toàn bộ chi phí khác chưa đưa vào hai API.
Nếu tách T_bus_wait/T_overhead ra riêng phải tránh tính hai lần.
Trong các điều kiện giả lập vào loop muộn, thời gian còn lại là
200 ms trừ thời điểm loop thực thi, không luôn là 45 ms. ACK chỉ là
kết quả bus, không xác nhận ngừng cấp điện hoặc bánh dừng.
[Ma trận và violation](DEADLINE_VERIFICATION.md)

## Phân chia scheduling

A Safety Supervisor và C Motor Output Gate phải dùng tick/giới hạn độc lập
với ROS và là cửa duy nhất để cấp lệnh motor. B Motor Control và D Encoder
Snapshot trao đổi snapshot/tick ngắn, không giữ lock khi I/O. E MPU chính
và F MPU phụ nên có lịch và buffers riêng, tránh blocking trong đường STOP.
G xử lý tín hiệu và I kết nối mạng dùng queue bounded, chịu drop có thống kê
và không giữ lock motor; H Telemetry gửi nonblocking ở độ ưu tiên thấp hơn
STOP. Hiện sketch có cooperative loop một owner và encoder ISR. Ít thay đổi
nhất là giữ owner, có admission kiểm deadline và trace runtime để định lượng
jitter, chờ bus, STOP và điều kiện không ACK. Nhiệm vụ này chỉ sửa khe commit V.

Chuyển FreeRTOS task/core có thể tách CPU nhưng không hủy giao dịch I²C in-flight.
Nếu phải tách task, yêu cầu quyền sở hữu thiết bị duy nhất, priority rõ ràng,
queue hữu hạn với generation/session/deadline và hủy intent hết hạn, đo latency
liên core và priority inversion trên mutex/ISR. Nếu bus dùng chung không đạt,
đề xuất tách bus MPU khỏi motor hoặc backend có giới hạn đã xác minh; không
đổi GPIO trong nhiệm vụ. Independent cutoff phải xử lý tình huống bus treo.
[Điều kiện ngắt công suất](INDEPENDENT_MOTOR_CUTOFF_REQUIREMENTS.md)
