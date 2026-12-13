# Nhiệm vụ 01 — Giao thức ESP32-S3 và ROS 2

Đối chiếu giữa `firmware/robot_drive/robot_drive.ino` và
`src/robot_bringup/scripts/usb_bridge`. Tên sketch và mã nguồn chỉ xác nhận
tính tương thích tĩnh. Kiểm tra phiên bản firmware đang nạp bị BLOCKED.

## USB Serial và I²C

| Chiều | Framing và nội dung | Nhịp, đơn vị và nguồn |
|---|---|---|
| ESP32 → bridge | ASCII JSON, một object mỗi dòng kết thúc LF. Các khóa bắt buộc là `us`, `left`, `right`, `imu`. `imu` bằng null nếu lỗi I²C. Các dòng text trạng thái/bench không phải telemetry. | ESP32 gọi `reportTelemetry()` mỗi ≥20 ms, khoảng 50 Hz danh định, có thể bỏ lượt khi không có chỗ ghi Serial. ESP32 `Serial.begin(115200)`; pySerial dùng mặc định 8N1 khi là UART. Chưa xác minh cấu hình USB CDC/UART của board đang nạp. |
| Bridge → ESP32, PI | `v<left>,<right>,<left_sign>,<right_sign>,<kp>,<ki>\n`. Mục tiêu từng bánh tính theo count/s có dấu trong hệ tiến của robot. Hai dấu encoder nhận ±1. | Bridge gửi tối đa theo chu kỳ danh định 20 ms khi đang chuyển động. ESP32 tính PI ở khoảng ≥20 ms, thời gian dùng `millis()`. Lỗi parse, dấu/gain sai hoặc mục tiêu cả hai bằng 0 gọi stop. |
| Bridge/GUI cũ → ESP32, lệnh đơn | `s` dừng. `F` tiến trực tiếp 255. Các byte `f,b,l,r` từ đường serial cũ gửi xung ở 64 nếu firmware chưa ở PI hoặc bench. Bridge đổi `f` của GUI thành `F`, và đổi `b,l,r` sang PI khi được cấu hình. | Xung MKE-M18 có thời lượng lập trình 300 ms. GUI làm mới lệnh tay khoảng 95–100 ms. Bridge không dùng sườn ramp cho `F`. |
| Công cụ bench ↔ ESP32 | `?` → `DOAN_BENCH_1`. `t<L>,<R>,<duration_ms>\n` dùng PWM có dấu. `h` giữ heartbeat, `s` dừng. Phản hồi `BENCH_STARTED`, `BENCH_DONE`, `BENCH_TIMEOUT`, `BENCH_REJECTED` hoặc `BENCH_I2C_ERROR`. | Host bench gửi heartbeat khoảng 50 ms, firmware timeout 200 ms và cập nhật PWM khoảng 50 ms. Firmware nhận 100–10000 ms, PWM tuyệt đối ≤255. `tune_speed` dùng handshake rồi gửi `v`, không dùng lệnh `t`. |
| ESP32 → MKE-M18 | Bus I²C 100 kHz, GPIO 8 SDA và 9 SCL, timeout 20 ms cho Wire trong sketch chính, địa chỉ `0x40`. Gói gồm vùng `0x05`, mã 106–111, payload uint32 big endian. | Pulse payload chứa thời lượng ở 16 bit cao và PWM ở phần thấp. Stop gửi mã 110 và 111, payload 0. Chỉ xác minh cách sketch gửi, chưa xác minh phản ứng điện/cơ hoặc timeout của MKE-M18. |
| ESP32 ← MPU chính theo sketch | I²C `0x68`; cấu hình ±2 g, ±250 °/s, đọc 14 byte từ thanh ghi `0x3B`. Không gửi nhiệt độ. | Thứ tự `[ax,ay,az,gx,gy,gz]`; gia tốc g và gyro °/s. ROS đổi sang m/s² và rad/s. |

Mốc mã: `robot_drive.ino:4–16,34–104,148–244,246–339`;
`usb_bridge:96–166,168–246`; `bench_wheels:47–88,129–144`;
`tune_speed:44–92`. Không thấy CRC, số thứ tự gói, mã phiên boot, xác nhận
lệnh PI hoặc handshake tương thích trong bridge vận hành. Handshake bench
chỉ xác nhận capability của bench, không định danh bản build.

## Encoder và IMU

- Hai bộ đếm ký hiệu `volatile int32_t`, trái GPIO 4/5 và phải 6/7, lấy
  cả hai cạnh A và đọc mức B để tính chiều. Snapshot giữ lock và đọc
  đồng thời trái/phải. Đây là counter tích lũy kể từ lúc boot, không phải
  delta trên wire. Firmware không gửi RPM hoặc m/s; PI tính count/s từ delta,
  còn bridge/GUI tính RPM hoặc m/s khi có CPR. Xem `robot_drive.ino:15–32,45–53,223–241`.
- Bridge lấy delta có dấu modulo 2³². Firmware lấy hiệu uint32 ở nhánh PI,
  nhưng phép tăng/giảm ngay trong ISR vẫn trên biến có dấu. Signed overflow
  tại biên cần được xử lý tường minh trong lần sửa sau. Wrap Python đã test
  offline. Release Arduino và số lượng xung trên phần cứng hiện tại chưa đo.
- Hiệu chuẩn hiện tại là trái **450,6** và phải **494,8 count/vòng**, delta
  **44,2 count/vòng** (khoảng 9,8% so với trái). Có thể do encoder/tỉ số truyền,
  cách đếm hoặc cách xác định đủ 10 vòng. Bench tốc độ và RPM đều dùng chính
  hai CPR này, nên sai số nhỏ trong CSV không xác nhận độc lập CPR. Giữ từng
  giá trị và dấu hiện tại. Bánh thật quy đổi bằng 65 mm; CAD 68 mm chỉ tham chiếu.
- MPU phụ IoT có AD0 nối GND theo thông tin phần cứng; nếu là MPU6050 cùng loại
  thì trùng `0x68` khi ở chung bus với MPU theo sketch. Mã hiện chỉ có một
  địa chỉ và không có định danh nguồn/kiểm tra WHO_AM_I trong sketch vận hành.
  Sketch I/O có đọc WHO_AM_I nhưng vẫn chỉ dò một địa chỉ
  (`robot_io_check.ino:10–12,35–42,56–75`). Xác nhận sơ đồ bus và mẫu thử
  từng cảm biến trước khi cấp dữ liệu cho EKF. Giữ gyro bias/variance `null`.
- Bộ lọc Madgwick nhận `/imu/data_raw`. EKF profile mặc định chỉ nhận
  gyro khi có bias và TF phù hợp. `/imu/data_raw` dùng `imu_link`, orientation
  covariance đầu tiên `-1`. Biến đổi trục vật lý và covariance chưa được đo.

## Timestamp, dt, reset và dữ liệu cũ

| Mốc thời gian | Mục đích và xử lý |
|---|---|
| Tick firmware `micros()` uint32 | Snapshot encoder ngay trước khi ghi tick, rồi giao dịch I²C, nên IMU và encoder có chung stamp đại diện nhưng không cùng thời điểm lấy mẫu chính xác. Wrap khoảng 71 phút 35 giây. |
| `SampleClock.stamp_batch` | `sample_clock.py:12–59` tạo timestamp ROS từ tick phần cứng và thời điểm ROS nhận batch, bỏ tick trùng, hiệu modulo, tách epoch khi delta >250 ms; reset khi ROS chạy lùi hoặc stamp dự đoán trễ >250 ms. Khi bridge nhận reset, xóa baseline encoder trước tích phân, không phát bước nhảy quãng đường từ baseline cũ. Mất kết nối cũng reset bộ dựng stamp. |
| ROS Clock | Bridge dùng `get_clock().now()`, rồi đóng gói stamp cùng clock type cho IMU/Odometry/JointState (`usb_bridge:204–210`). Reset tiến/lùi vẫn có thể tạo gián đoạn cho EKF/TF; test +2,760 s xác nhận re-anchor mà spacing trong batch vẫn 20 ms. Không sửa NTP để né lỗi. |
| Thời gian điều khiển | Host dùng monotonic cho hết hạn lệnh 200 ms, telemetry 300 ms, lease 250 ms, retry 1 s và ramp. Tuy vậy `create_timer(0.01, …)` mặc định lên lịch theo clock của node trong rclpy Humble, là phụ thuộc cần tách ở lần sửa tới. |
| Odometry / JointState | Odometry và caster dùng delta ESP32 và loại dt ngoài 5–250 ms; odometry còn loại bước encoder lớn hơn CPR. Góc hai bánh có guard CPR nhưng không dùng cùng ngưỡng dt. Pose và góc tích lũy giữ khi reconnect; baseline được làm mới. |

Sau khi mở serial, bridge gửi `s`. Khi lỗi đọc/ghi, bridge đóng port, hủy target,
xóa parser buffer và lùi lịch thử 1 s. Nó không xóa lease, không liên kết lệnh
với session, cũng không có bằng chứng về tuổi mẫu từ thời điểm capture độc lập.
Test giả lập một batch đến chậm sau giai đoạn gián đoạn xác nhận bridge có thể
re-anchor stamp và đặt lại `last_sample` theo thời điểm nhận. Đây là thiếu guard
đối với dữ liệu đệm cũ, không phải bằng chứng rằng bản tin thật đã bị trễ 3 giây.
Không có căn cứ xác nhận firmware đang chạy chỉ từ thư mục nguồn hay ngày sửa file.

## Tương thích theo phiên bản firmware

| Firmware | Kết luận |
|---|---|
| `firmware/robot_drive/robot_drive.ino` | STATIC_VERIFIED tương thích giao thức host trong workspace. Có PI, telemetry JSON, watchdog và bench. |
| `firmware/robot_io_check/robot_io_check.ino` | STATIC_VERIFIED không tương thích bridge điều khiển. Mỗi 500 ms in text ACK/WHO_AM_I/counter, không có `us` hoặc điều khiển motor. |
| Firmware hiện trên ESP32-S3 | BLOCKED. USB không khả dụng trong sandbox; không mở/reset port để tìm phiên bản. |
| Wi-Fi/Hotspot và chuỗi dữ liệu MPU IoT | MISSING trong đường vận hành đã đọc; không kết luận về code hoặc thiết bị nằm ngoài workspace. |
