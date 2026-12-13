# Hướng dẫn làm việc trong DoAn_Robot

Áp dụng từ thư mục gốc cho mọi nhiệm vụ trong workspace. Thực hiện **Bước 0**
trước khi sửa hoặc chạy các bước chính. Với nhiệm vụ chỉ liên quan tài liệu hoặc
kiểm thử offline, hoàn thành các kiểm tra phù hợp, ghi các mục phần cứng chưa
thể xác minh và tiếp tục công việc không phụ thuộc chúng. Mỗi nhiệm vụ mới phải
đánh giá lại điều kiện. Một kết quả PASS cũ không thay thế bằng chứng hiện tại.

- Baseline máy đọc: [SYSTEM_BASELINE.yaml](diagnostics/baseline/SYSTEM_BASELINE.yaml).
- Lịch sử và quy tắc cập nhật: [diagnostics/baseline/README.md](diagnostics/baseline/README.md).
- Kết quả preflight hiện hành: [SYSTEM_CONSISTENCY_CHECK.md](diagnostics/reports/preflight/SYSTEM_CONSISTENCY_CHECK.md).

## BƯỚC 0 — SYSTEM CONSISTENCY VERIFICATION, HARDWARE AUDIT AND CROSS-PROJECT COMPATIBILITY

### 0.1. Bối cảnh bắt buộc

ESP32-S3 được dùng cho cả Robot tự hành 2WD và IoT phát hiện bất thường
động cơ. Mã nguồn, firmware đã nạp, thư viện, wiring, GPIO, I²C, thuật toán
và tài nguyên có thể thay đổi giữa các nhiệm vụ. Mỗi lần phải đối chiếu
baseline, mã nguồn thật và trạng thái phần cứng quan sát an toàn trước khi
thực hiện nhiệm vụ. Baseline là hồ sơ đối chiếu. Không dùng nó để tự động
checkout, khôi phục, ghi đè thay đổi hợp lệ của người dùng hoặc bỏ qua mã IoT.

### 0.2. Workspace và thay đổi

Đọc code thực tế, tất cả sketch ESP32 và các file .ino/.cpp/.h, module điều
khiển, giao thức, robot.yaml, cấu hình ROS 2 và wiring có bằng chứng. Đối chiếu
báo cáo gần nhất, firmware source cũ, binary, checksum SHA256 và backup.
Tìm file mới, sửa, xóa và thư viện/thành phần mới. Nếu có Git, xem git status
và git diff. Nếu thiếu Git, dùng checksum, backup và so sánh nội dung. Kiểm tra
riêng repo lồng nếu có. Ghi UNKNOWN/BLOCKED khi mã IoT ở ngoài phạm vi truy cập.
Bảo toàn thay đổi có sẵn và chức năng IoT.

Source IoT chính thức: `/mnt/c/Users/Admin/Downloads/iot` trên WSL2
(`C:\Users\Admin\Downloads\iot` trên Windows). Đối chiếu source ở chế độ
chỉ đọc theo phạm vi nhiệm vụ. Xác minh artifact và readback riêng trước
khi gán source này cho firmware trên board. Không đưa thông tin xác thực
vào log hoặc báo cáo.

### 0.3. Firmware và tương thích

Ghi riêng bốn lớp: source hiện tại, binary đã biên dịch, firmware thực tế
đang chạy, cấu hình và executable ROS 2 đang được dùng. Đối chiếu version,
protocol, build ID, SHA256, FQBN/tùy chọn board, Arduino Core, ESP-IDF và thư
viện. Với binary rebuild khác hash, ghi rõ phạm vi khác biệt đã chứng minh.
Kiểm tra prefix ROS và nội dung executable thực, kể cả overlay cũ và lệnh
legacy có đường phát chuyển động. Nếu firmware không tương thích với bridge,
GUI hoặc cơ chế an toàn, khóa quyền điều khiển và báo cáo. Khi chưa xác minh
firmware hoặc checkpoint còn NO-GO, chỉ kiểm tra trong phạm vi an toàn đã
duyệt. Không flash tự động. Chỉ mở Serial có thể reset ESP32 sau khi người
dùng xác nhận nguồn công suất đã ngắt vật lý và đúng cổng ESP32 đang rảnh.
Không mở hoặc reset cổng LiDAR khi kiểm tra ESP32.

### 0.4. Phần cứng và wiring

Đối chiếu wiring theo phiên bản thật và tài liệu kỹ thuật phù hợp cho ESP32-S3,
Mini PC, MKE-M18, hai GA25-370 encoder 280 RPM, hai MPU, Camsense X2, board mở
rộng, nguồn logic/công suất và ngắt công suất độc lập. Kiểm tra GPIO, mức logic,
điện áp nguồn, GND chung, pull-up, bus và địa chỉ I²C, UART, timer, PWM,
interrupt encoder và tần số lấy mẫu. Tách thông số khai báo trong code hoặc
datasheet khỏi giá trị đã đo. Nếu có xung đột, đề xuất phương án tối thiểu,
xác nhận trước khi đổi dây. Không tự đổi GPIO, địa chỉ bus hoặc nguồn.

### 0.5. Hai MPU và luồng dữ liệu

MPU chính dùng angular velocity và linear acceleration cho định vị, Madgwick,
Odometry và EKF sau khi định danh và hiệu chuẩn. MPU phụ đọc rung động phục vụ
phân tích tín hiệu và phát hiện bất thường IoT. Xác minh riêng từng MPU về bus,
địa chỉ, AD0, sampling/ODR, dải accelerometer/gyroscope, DLPF, đơn vị, timestamp,
hướng trục, calibration và khả năng lấy mẫu đồng thời. Không dùng nguồn chưa
xác minh trong EKF. Không thay dữ liệu rung raw bằng mẫu đã lọc của Robot nếu
IoT cần raw. Không thay tần số lấy mẫu hoặc bộ lọc khi chưa đánh giá và xác
nhận ảnh hưởng lên cả hai dự án.

Mapping mục tiêu 03B.1-HW-TEST: I²C SDA GPIO8, SCL GPIO9, 100 kHz.
MKE-M18 0x40, MPU6500 IoT 0x68 (AD0 LOW), MPU6050 Robot 0x69
(AD0 HIGH). Cấu hình này chưa được xác minh trên dây thực tế. Robot không
fallback về 0x68. Giữ main_imu_verified=false đến khi xác minh module,
vị trí và hướng trục. Xem [Hardware Resource Map](diagnostics/reports/stage_03B1_hw_test/HARDWARE_RESOURCE_MAP.md).


### 0.6. Xung đột tài nguyên Robot và IoT

Kiểm kê các chức năng chạy thật và đồng thời. Xem FreeRTOS task, priority,
CPU core, stack/heap, CPU utilization, timer, ISR, I²C mutex, UART buffer,
Wi-Fi, reconnect mạng, MQTT/giao thức khác, logging, xử lý tín hiệu và ML
nếu tồn tại. Đánh giá cả hai chiều. IoT có thể làm trễ PI, watchdog hoặc STOP,
block I²C, mất encoder, đổi sampling, tăng jitter, đầy buffer, reset watchdog
hoặc mất ROS. Robot có thể làm giảm tính liên tục hoặc chất lượng mẫu rung.
Ưu tiên an toàn motor trên I/O, tính toán và mạng. Chạy ổn riêng lẻ không
chứng minh hai dự án tương thích khi dùng chung MCU.

### 0.7. Thuật toán và calibration

Xác minh Differential Drive Kinematics, encoder, PI, ramp, Safety State
Machine, Deadline-Aware Motor Control, watchdog, ESTOP, phát hiện stall,
session/freshness, USB Bridge, parser, Wheel Odometry, Joint States, IMU,
EKF và TF. Ghi dự kiến/chưa triển khai rõ ràng. Giữ hướng hiệu chuẩn Encoder
Calibration, Motor System Identification, PWM Dead Zone Identification,
Least Squares, Motor Feedforward, PI Calibration và UMBmark Kinematic
Calibration. Không thay bằng cân bằng PWM đơn giản và không sửa tham số
chính thức khi chưa có dữ liệu và phê duyệt.

### 0.8. Cổng an toàn

Đọc checkpoint hiện hành và thử lại phần bị ảnh hưởng nếu firmware, thư viện,
scheduling hoặc wiring thay đổi. Kiểm tra watchdog 200 ms, chặn PWM khác 0 sau
deadline, ngân sách STOP, ESTOP lock, không tự ARM, không tái dùng lệnh/lease
cũ, I²C timeout, driver ACK, STOP failure và ngắt công suất độc lập.
Phân biệt PWM yêu cầu, PWM được ACK, thời điểm driver ngừng cấp điện và bánh
dừng. P0 còn mở hoặc chưa chứng minh giới hạn an toàn thì giữ NO-GO cho
chuyển động. Không tăng watchdog hay bỏ kiểm tra deadline để tương thích IoT
hoặc làm test qua. Không flash, cấp công suất, ARM hay thử chuyển động khi
thiếu checkpoint và xác nhận riêng tương ứng.

### 0.9. Xử lý sai lệch

Phân loại P0 (an toàn, chuyển động, watchdog, ESTOP), P1 (giao thức, tài
nguyên, timing, firmware), P2 (encoder, IMU, PI, calibration, độ chính xác)
và P3 (GUI, logging, tối ưu, mở rộng). Xác định nguyên nhân và tác động
hai dự án, sao lưu kèm checksum, sửa tối thiểu trong phạm vi đã duyệt, chạy
regression rồi kiểm tra phần khác vẫn được bảo toàn. Không sửa quy mô lớn
ngoài nhiệm vụ. Nếu cần sửa phần cứng, flash, đổi cấu trúc IoT hoặc calibration
chính thức, dừng ở phần phụ thuộc và xin xác nhận trước thao tác.

### 0.10. Regression

Chạy nhóm kiểm thử liên quan đến thay đổi. Nếu firmware điều khiển hoặc tài
nguyên dùng chung thay đổi, chạy đầy đủ nhóm an toàn bị ảnh hưởng. Kiểm tra
firmware build, tương thích protocol, parser, watchdog, deadline, encoder, state
machine, reconnect, I²C fault handling, ROS 2 build và IoT nếu code khả dụng.
Không xóa test hay nới assertion để đạt. Phân biệt PASS offline, PASS phần cứng,
FAIL, UNKNOWN và BLOCKED. Không biến log mô phỏng thành bằng chứng phần cứng.

### 0.11. Báo cáo và baseline

Cập nhật `diagnostics/reports/preflight/SYSTEM_CONSISTENCY_CHECK.md` và lưu
bản theo thời điểm hoặc mã nhiệm vụ để truy vết. Ghi nhiệm vụ chuẩn bị,
version/build ID/checksum, thay đổi file, phần cứng, GPIO/I²C, thuật toán,
xung đột hai dự án, regression, sai lệch, phần đã sửa, phần chưa xác minh
và GO/NO-GO. Lưu log kèm đường dẫn bằng chứng. Chỉ cập nhật baseline khi
có bằng chứng xác minh, ghi thêm lịch sử và snapshot. Khi chưa có bằng chứng
mới, giữ quan sát gần nhất với ngày/nguồn và đặt trạng thái hiện tại UNKNOWN
hoặc BLOCKED đúng phạm vi. Không phục hồi source từ baseline.

### 0.12. Chuyển nhiệm vụ chính

Chỉ chuyển sang bước phụ thuộc khi đã xác minh điều kiện tiên quyết, không
còn sai lệch nghiêm trọng liên quan, firmware/phần mềm tương thích, các thay
đổi Robot–IoT đã được kiểm soát và không còn P0 cản trở chuyển động. Ghi
rõ mọi giới hạn còn thiếu. Nếu điều kiện chưa đạt, thực hiện phần an toàn,
độc lập hoặc dừng đúng checkpoint. Sau Bước 0, tiếp tục nhiệm vụ chính
được yêu cầu trong phạm vi còn GO.
