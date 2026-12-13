# Robot–IoT compatibility

Bước 0 đọc AGENTS.md và baseline revision 2, kiểm kê sketch/ROS/GUI,
đối chiếu checksum source, hai binary trước, backup, trạng thái
repo con LiDAR và ROS overlay. Workspace gốc không có Git. Trước
khi sửa, inventory source theo dõi khớp checklist trước, không có
file thêm/xóa trong tập đó. File sửa của driver LiDAR trong repo con
khớp manifest bảo toàn. Code tìm thấy gồm `robot_drive.ino`,
`drive_safety.h`, sketch đọc chẩn đoán `robot_io_check.ino`,
ROS bridge, sample_clock, drive_math, GUI và công cụ calibration
chỉ nhận telemetry trong source v2. Mã IoT **UNKNOWN** sau khi tìm
sketch/module trong workspace, Arduino và các thư mục Windows được
truy cập. Vị trí source và hình thức triển khai thật vẫn chưa rõ.
[Preflight](../preflight/SYSTEM_CONSISTENCY_CHECK.md) ·
[Log inventory](../../results/stage_03B1_verify/run.YFwjYR)

| Tài nguyên | Robot khai báo | Tình trạng IoT và rủi ro |
| --- | --- | --- |
| GPIO encoder | A/B trái 4/5, phải 6/7; ISR cạnh A, đọc B; CPR 450,6/494,8, dấu −1/+1 | Pin IoT, thời gian mask IRQ và tải cạnh thực UNKNOWN. Dùng chung pin hoặc che ngắt lâu có thể gây mất đếm. |
| I²C0 | SDA 8, SCL 9, 100 kHz; MKE-M18 0x40, đọc MPU tại 0x68 | MPU phụ AD0 nối GND theo mô tả trước. Nếu cùng bus và cùng 0x68, ACK và WHO_AM_I không phân định module; cấu hình có thể tác động cả hai. |
| MCU, FreeRTOS | Thuật toán PI/watchdog ở Arduino loop. Cấu hình core chạy Arduino 1, FreeRTOS 1 kHz từ SDK. Motor gửi frame I²C, không có PWM trực tiếp từ tác vụ IoT. | Task/priority, affinity, stack, heap, CPU, callback, Wi-Fi/MQTT/reconnect, logging và FFT/ML UNKNOWN. Loop Robot không triển khai các tác vụ IoT này. |
| UART/ROS | USB–UART 115200 8N1, v2, ACK/status/telemetry qua bridge, wheel/odometry và state machine | Không ghép các writer vào cùng UART nếu framing và ownership chưa xác minh. IOC có thể làm đầy FIFO/RX, gây mất liên kết hoặc trì hoãn supervision. |
| Sampling | Encoder snapshot theo tick, PI danh định 20 ms khi RUNNING. MPU định vị lấy burst, dải cấu hình ±2 g, ±250 °/s, chưa xác minh ODR/DLPF, timestamp MCU trước burst. `main_imu_verified=false`. | Không thay raw vibration bằng dữ liệu Madgwick. Lượt đọc MPU Robot có thể bị bỏ bớt sát deadline; cần clock riêng hoặc backlog được kiểm soát cho dữ liệu IoT. |
| LiDAR/power | USB LiDAR riêng, Camsense X2M, /scan, frame laser_scan_frame. Robot/IoT chia sẻ nguồn và GND theo wiring cần đối chiếu. | Không mở LiDAR, GPIO, pull-up, mức logic, nguồn thực và nguy cơ cấp ngược qua USB chưa đo. |

```text
Mini PC ── UART ── ESP32 Robot loop ── I²C0 ── MKE-M18 0x40
                         │                 └─ MPU 0x68 theo code
                         └─ ISR encoder 4/5, 6/7
IoT firmware / CPU / I²C / MPU phụ: kết nối và quyền sở hữu UNKNOWN
```

Tác vụ Pi và supervisor không nên chờ Wi-Fi/reconnect hoặc logging. Dữ liệu
Robot và IoT chỉ được hợp nhất khi xác nhận bus/pin, nguồn phát lệnh và tải
đồng thời. Nếu MPU trùng địa chỉ đã xác nhận, cân nhắc AD0 khác hoặc bus riêng
sau khi người dùng duyệt, không chỉnh trong nhiệm vụ này. Nếu firmware luân
phiên, cần bảo toàn image app, partition/OTA và cách khôi phục cả hai dự án.
[Audit phần cứng](../preflight/SYSTEM_CONSISTENCY_CHECK.md) ·
[Phân tích lịch](WCET_AND_SCHEDULING_ANALYSIS.md)

Phát hiện offline mới là khe preemption trước commit V của 2.0.1. Chỉ sửa
sketch motor và chính sách allowlist của parser bridge. Source mới 2.0.2
giữ v2; 2.0 và 2.0.1 đọc được telemetry nhưng bị khóa ARM/V trong overlay mới.
Firmwares khác bị từ chối handshake. Default install legacy vẫn bị cô lập,
overlay build mới tách riêng. Firmware thật **UNKNOWN**; lần quan sát thật
gần nhất là 2.0 ở 03A. Tải D06–D07 và D25–D28 là synthetic, tương thích
Robot–IoT thật **UNKNOWN**, chưa có ca tải kết hợp phần cứng.
[Deadline](DEADLINE_VERIFICATION.md) · [Triển khai](FIRMWARE_VALIDATION_PLAN.md)
