# Phân tích source Robot và IoT — 03B.1-HW-TEST

## Bước 0 và phạm vi

Ngày 2026-12-05, đọc dự án IoT tại `/mnt/c/Users/Admin/Downloads/iot` (Windows
`C:\Users\Admin\Downloads\iot`). Kiểm kê sketch, mã host, dashboard, cấu hình
flow, các launcher, dependency và ZIP. Các thư mục môi trường Python,
`node_modules` và cache chỉ là dependency cài sẵn. Không chạy mã IoT, không
giải tuần tự model joblib, không mở cổng, không đọc thêm flash và không thay
file của IoT. Các file Python đã parse bằng AST. Manifest source Robot,
manifest binary 2.0.2, manifest backup A2 và nội dung parser overlay khớp.
Bốn executable legacy trong overlay đã kiểm kê vẫn không có bit thực thi.
ROS runtime và mapping vật lý hiện hành chưa xác minh. Giữ kết quả regression
lịch sử vì mã vận hành Robot không thay đổi.
[Bằng chứng](../../results/stage_03B1_hw_test/iot_source.Swe2Z2/).

## Kiến trúc và xử lý dữ liệu IoT

- **ESP32-S3.** Sketch `ESP32_Robot_Left_IoT/ESP32_Robot_Left_IoT.ino` chạy
  bộ điều khiển xe HTTP qua Wi-Fi SoftAP, dùng encoder của cả hai bánh và
  driver MKE-M18. Chức năng quan trắc độc lập về dữ liệu chỉ đo rung động cơ
  trái. MPU6500 thu accel XYZ vào FIFO, MCU lấy một trục Z và quy đổi sang
  m/s². Mỗi cửa sổ gồm 400 mẫu ở 200 Hz danh định. Tick đọc FIFO có ngưỡng
  8 ms, lấy tối đa bốn mẫu mỗi lần, loại cửa sổ clipping hoặc thời gian
  vét FIFO ngoài 1.850–2.150 ms. Thời gian vét FIFO là xấp xỉ, không phải
  timestamp từng mẫu. Task HTTP đẩy raw JSON đến Python. JSON mang motor,
  axis, sampling_hz, amplitude_unit và samples. Sequence của cửa sổ và
  span chỉ xuất hiện trong log MCU, không nằm trong JSON. Không có MQTT,
  FFT hoặc ML trong sketch. Tham chiếu sketch dòng 31–200, 266–421, 423–504.
- **Python.** `Robot_IoT_Left/app.py` nhận cửa sổ 400 mẫu qua HTTP, kiểm
  trường/đơn vị và số hữu hạn, tính đặc trưng rồi xuất trạng thái, lịch sử,
  CSV đặc trưng và JSONL mẫu thô ở chế độ thật. Timestamp dùng UTC host
  khi ingest. Dashboard Python đọc `/api/state`, tải CSV và có cờ
  WAITING/ONLINE/STALE (8 giây). `app_diagnostic.py` có thêm log xác thực.
  `START_REAL.cmd` dùng `start_real.py` để cấu hình tiến trình host.
  `SETUP_PYTHON.cmd` và `requirements.txt` khai báo môi trường Python
  với NumPy, pandas, scikit-learn và joblib, không ghim bản package.
- **Thuật toán.** `simulate_motor.py:29` và `train_demo.py:26` loại DC,
  tính RMS, trị tuyệt đối đỉnh rồi lấy tần số chiếm ưu thế khác DC từ
  FFT thực có cửa sổ Hann. 400 mẫu ở 200 Hz cho độ phân giải bin 0,5 Hz.
  `train_demo.py` tạo 400 cửa sổ sine + nhiễu tổng hợp, chia stratified
  300/100 và huấn luyện Random Forest 100 cây. Model joblib chỉ được tải
  trong chế độ simulation và trả NORMAL/ABNORMAL cùng xác suất. Chế độ
  thật chỉ thu dữ liệu/đặc trưng, trả **UNVALIDATED**, không chẩn đoán động
  cơ thật và không có huấn luyện real trong cây mã đã đọc. Chỉ theo dõi
  bánh trái, không suy từ đó ra trạng thái bánh phải.
- **Node-RED tùy chọn.** Python POST đặc trưng qua `/motor-demo`. Flow
  kiểm motor, nguồn và các trường, đổi lịch sử theo phiên, hiển thị độ
  mới và đồ thị RMS/Peak/tần số. Dashboard FlowFuse 1.38.0 theo lockfile.
  Context của flow dùng theo dõi trạng thái, không phải lưu raw trên MCU.
- **Phát hiện riêng IoT.** Tại sketch dòng 347–357 có hai lời gọi POST
  trong cùng một nhánh, lời gọi thứ hai nằm sau `http.end()` dù comment
  nói không retry. Đây là sai lệch đã xác minh trong source, có thể làm
  log mã HTTP cuối khác kết quả lần gửi đầu. Cần kiểm chứng hành vi cụ thể
  với HTTPClient của build thật. Không khẳng định bản đang nạp có cùng
  chi tiết hoặc thực tế đã nhận mẫu trùng. Không sửa trong lượt này.

## Đối chiếu hai đồ án

| Tài nguyên | Robot 2.0.2 | IoT theo source |
| --- | --- | --- |
| Board và toolchain | `esp32:esp32:esp32s3`, Arduino Core 2.0.17, ESP-IDF 4.4.7, Wire 2.0.0, ESP32-S3, DIO 80 MHz, cấu hình 4 MB, default partition, USB CDC lúc boot off | Comment Arduino ESP32-S3 Dev Module, Arduino APIs + WiFi/WebServer/HTTPClient, Wire, FreeRTOS, MKE_I2C_MotorDriver. Core, FQBN đầy đủ, tùy chọn build và revision thư viện IoT UNKNOWN. App0 readback báo ESP-IDF v5.5.5, DIO/80 MHz/4 MB. |
| Bus và motor | I²C0 SDA GPIO8, SCL GPIO9, 100 kHz, MKE-M18 0x40, ghi IDF trực tiếp qua gate deadline, timeout danh nghĩa 20 ms | Cùng mapping, `Wire` 100 kHz và timeout cài 20 ms, MKE library với lệnh chạy có duration và `stopAll()`. Có GPIO10 INPUT_PULLUP cho nút ESTOP tùy chọn. Không có bằng chứng đã nối nút hay cắt công suất vật lý. |
| Encoder và PI | GPIO4/5 trái, 6/7 phải, ngắt CHANGE kênh A. CPR riêng 450,6/494,8 với dấu −1/+1. Chu kỳ control/encoder danh định 20 ms. | Cùng chân, CHANGE cả A/B mỗi bánh, quadrature x4 qua bảng trạng thái, đếm chuyển tiếp không hợp lệ. CPR 937,2 lý thuyết cho cả hai, dấu +1/+1. Snapshot/RPM/PI danh định 50 ms, lọc RPM bậc 1, feedforward cố định và PI anti-windup. Không chuyển CPR hoặc gain IoT vào Robot. |
| MPU | Đọc 0x68 cho định vị, register theo MPU6050, ±2 g và ±250 °/s, không cấu hình DLPF tường minh. Đọc theo nhịp firmware, ODR/định danh phần cứng chưa xác minh. | MPU6500 đòi WHO_AM_I 0x70 tại 0x68, AD0=GND theo thông tin người dùng. ±4 g, gyro cấu hình ±250 °/s nhưng FIFO chỉ accel, không xuất gyro. Accel DLPF 41 Hz, gyro DLPF config 3, 1 kHz / (1+4) = 200 Hz. Comment có thiết bị 0x69, sketch không định danh hay truy cập nó. |
| UART và networking | UART 115200, Robot v2, serial bridge; không có Wi-Fi/MQTT trong sketch. | UART log chữ 115200, thêm Wi-Fi SoftAP/server và HTTP client. Không thấy Robot v2 hoặc MQTT. Hai giao thức không tương thích điều khiển. |
| Lập lịch và RAM | Vòng Arduino cooperative, ISR encoder, không thêm task Wi-Fi do sketch; CPU/RAM và WCET khi chạy thật chưa đo. | ISR hai kênh/bánh, motor/I²C/HTTP server cùng vòng `loop`, tick theo `millis()`, không có ISR lấy mẫu MPU. Task `vib_http` priority 1, stack khai báo 8.192 byte, không pin core; queue 3 cửa sổ khoảng 4,8 KB payload và String reserve 6.500 byte; chưa đo heap peak/CPU. Task gửi HTTP không dùng Wire hay motor. |
| Safety | Watchdog 200 ms, reserve STOP 45 ms, gate PWM kiểm tra hạn/phiên, state machine DISARMED/ARMED/RUNNING/ESTOP/FAULT; mô phỏng STOP vẫn trễ 13/27. | Timeout lệnh cấp ứng dụng 550 ms, mỗi yêu cầu burst driver tối đa 200 ms theo code, encoder no-pulse 300 ms, pause đổi hướng, ESTOP latch. HTTP có đường nhận lệnh chuyển động không đi qua ARM/session/gate của Robot. Chưa chứng minh driver tự dừng theo duration khi mất bus hoặc thời gian ngắt điện. |
| Persistent storage | Source không mount SPIFFS, Core có init NVS và có điều kiện erase. | Source không gọi Preferences/EEPROM/FS/OTA và SPIFFS, không mount hay ghi SPIFFS, không cập nhật app1. Wi-Fi/Core có thể dùng NVS. CSV/JSONL/dataset/model/Node-RED nằm phía host. Layout build IoT chưa có metadata, layout trên board lấy từ A2. |

Nguồn Robot: `firmware/robot_drive/robot_drive.ino` và `drive_safety.h`;
`src/robot_bringup/launch/robot.launch.py:201` đặt `main_imu_verified=false`.
Nguồn MPU: [MPU-6500 Register Map](https://www.dessy.ru/include/images/ware/pdf/m/MPU-6500-Register-Map.pdf#page=15).

## Xung đột và lựa chọn kiến trúc

Cả hai sketch hiện nhắm 0x68 trên GPIO8/9. Nếu đúng hai MPU đều ở 0x68
trên cùng bus vật lý, có xung đột địa chỉ; nếu MPU6500 là thiết bị duy
nhất tại 0x68, Robot có thể đọc nhầm dữ liệu rung làm IMU định vị. Comment
0x69 không chứng minh model, AD0 hoặc đường dây thật của MPU chính. Cần
xác minh model, AD0, bus, điện áp, pull-up và GND theo sơ đồ thực tế.
Giữ `main_imu_verified=false`. Nếu cùng bus, chỉ chọn địa chỉ khác hoặc
bus riêng sau khi đối chiếu phần cứng và được duyệt.

Nếu tích hợp trên cùng MCU, hai đường điều khiển MKE-M18 0x40, hai cách đếm
encoder, GPIO10, chia sẻ bus và tải Wi-Fi cần được giải quyết. Chỉ một
đường được sở hữu đầu ra motor và phải đi qua safety gate Robot. Vòng IoT
có tới bốn lượt đọc register/FIFO mỗi tick, mỗi lượt có pha ghi địa chỉ
register và đọc, cùng với HTTP server trong loop và log UART giữa các task.
Timeout cài 20 ms không chứng minh WCET. Contention có thể trì hoãn STOP,
trong chiều ngược lại việc ưu tiên STOP có thể gây FIFO backlog và mất
cửa sổ. Cần đo jitter/CPU/heap và lịch I²C dưới tải trước khi tích hợp.

Triển khai ngắn hạn bằng hai firmware luân phiên sau khi bảo toàn dữ
liệu; lúc Robot boot, dịch vụ IoT trên ESP32 tạm ngừng và host sẽ stale.
Nếu có board riêng, có thể tách workload và NVS; vẫn cần chốt quyền điều
khiển và tránh hai controller trên cùng bus motor. Hợp nhất chưa triển
khai và rủi ro scheduling cao hơn luân phiên.

## Nhận dạng app0

**PROBABLE_SOURCE_MATCH** ở lớp source, **UNKNOWN_IMAGE** ở lớp binary
exact. Công cụ `identify_app_readback.py` trả UNKNOWN_IMAGE (exit 1),
đúng vì không khớp các binary Robot. Mười marker không nhạy cảm của
sketch, gồm riêng log MPU 0x68/200 Hz, lỗi FIFO, địa chỉ tương đối của
task name, queue drop và báo cáo encoder, có mặt trong phần ảnh A2.
Cả mười cũng có cùng offset trong bản pre-03A. Chúng củng cố rằng hai ảnh
thuộc cùng họ source, trong khi SHA256 toàn slot khác nhau. Không thấy
binary/ELF hoặc recipe build ESP32 trong cây source và ZIP được cung cấp;
ZIP chứa phần host. Vì vậy chưa xác nhận build exact hoặc runtime.

| Dấu nhận dạng | Giá trị |
| --- | --- |
| Metadata / slot | app0 `0x10000`, 1.310.720 byte, đã verify với board ở A2 |
| SHA256 toàn slot | `19baae5d34f486b41924af5dc642cdeb0041ec2620d52b0d0571acb560f02b87` |
| SHA256 phần ảnh đến hết digest | `437be492af9ade703a3061baec8cf4404f20c9f11540666b36c6b8cb4e4df0ed` (957.904 byte) |
| Descriptor | `arduino-lib-builder`, `6671d0b`, ESP-IDF v5.5.5, ELF SHA256 `0373072b4b20a668b0480c74b13b43f2ca9691b3d098446ecb857267a58b754e` |

Muốn xác minh exact, cần file `.ino.bin` và nếu có `.elf` cùng thông số
build đã dùng khi nạp, sau đó so phần ảnh cùng độ dài và descriptor/ELF
hash. Không dùng hash toàn slot để so trực tiếp binary ảnh ngắn hơn.
[Marker và inventory](../../results/stage_03B1_hw_test/iot_source.Swe2Z2/iot_source_evidence.json) ·
[Registry](../../firmware_registry/FIRMWARE_REGISTRY.md).

## Recovery và quyết định

- Backup app0 `a2.Ylg7fL/old_app.bin` đã verify với board, cùng boot region,
  partition table và otadata. Kế hoạch phục hồi app0 là khả thi theo
  layout A2, chưa thực hành rollback. Không dùng ảnh trước 03A để phục hồi
  app hiện tại.
- Cần phê duyệt riêng để sao lưu **chỉ NVS** tại `0x9000`, dài `0x5000`
  (20 KiB), trước khi đổi app. Wi-Fi/Core IoT có thể dùng NVS và Core 2.0.17
  của Robot có nhánh erase NVS khi init trả lỗi cụ thể. Giữ dump riêng tư
  và xác minh digest. SPIFFS/app1/coredump nằm ngoài app-only. Source cung
  cấp không chứng minh IoT sử dụng các vùng này; không cần mở rộng phạm vi
  đọc mặc định cho bước app-only. Nếu có build IoT khác dùng vùng đó,
  đánh giá lại. Dữ liệu host cần giữ riêng và không bị lệnh ghi app0 tác
  động. Full-system recovery chưa được xác minh.
- Robot `doan-drive-2.0.2` v2, 287.952 byte, SHA256
  `d216d141632074cae0d016ecee7f71808dcb21e98e86bc09db17b3082026d189`
  khớp artifact và vừa app0 theo A2. **NOT READY** vì còn NVS, chưa xác
  nhận lại thiết bị/layout và tình trạng nguồn ngay trước thao tác, chưa
  phê duyệt binary để ghi. Kế hoạch tương lai là chỉ ghi app0, verify rồi
  boot riêng khi công suất vẫn ngắt. Giữ Checkpoint B **NO-GO** vì STOP
  timing và ngắt công suất độc lập chưa được nghiệm thu.
  [Phạm vi recovery](FIRMWARE_READBACK_AND_RECOVERY.md) ·
  [Kế hoạch app-only](FIRMWARE_DEPLOYMENT_RESULTS.md).

## Cập nhật cấu hình mục tiêu MPU

Bảng so sánh trước đó ghi source Robot 2.0.2 dùng 0x68. Robot 2.0.3 đã
chuyển sang 0x69 và chỉ chấp nhận WHO_AM_I MPU6050 ở địa chỉ mới. Source
IoT vẫn dùng 0x68. Phân địa chỉ giải quyết trùng địa chỉ theo thiết kế
khi AD0 đúng; quyền điều khiển motor và contention trên bus dùng chung
vẫn cần xử lý riêng nếu tích hợp. Vị trí, AD0 và nguồn cảm biến còn
BLOCKED_HARDWARE. [Resource Map](HARDWARE_RESOURCE_MAP.md).
