# Bước 0 — System Consistency Check

**Nhiệm vụ chuẩn bị**: Kiểm tra lại nền tảng sau 03B.1-FIX và điều kiện
chuyển sang nhiệm vụ phần cứng tiếp theo. Phiên này chưa có nội dung Bước 1
mới. **GO cho audit và build offline. NO-GO cho chuyển động, flash và hợp
nhất firmware Robot/IoT.** Firmware đang chạy hiện tại, đấu nối và tác vụ
IoT chưa xác minh. Duy trì điều kiện ngắt nguồn công suất tại Checkpoint B.
[Kết luận checkpoint trước](../stage_03/CHECKPOINT_B_RESULTS.md) ·
[Thời điểm kiểm tra](../../results/preflight/step0_20261205_144613/time.txt)

## Workspace, firmware và cấu hình ROS 2

| Lớp bằng chứng | Xác minh |
| --- | --- |
| Mã nguồn đang có | `firmware/robot_drive/robot_drive.ino` khai báo `doan-drive-2.0.1`, protocol v2. Chỉ tìm thấy thêm sketch sản xuất `robot_io_check` để đọc encoder, thử ACK `0x40` và đọc WHO_AM_I của một địa chỉ MPU. Sketch chẩn đoán không phát PWM hay protocol v2, không định danh được MPU vật lý, không chạy trong audit. C++/headers còn lại trong danh mục là harness, mock, thư viện ROS/LiDAR hay backup. |
| Binary lưu từ 03B.1-FIX | 287.936 byte, SHA256 `d367801793c4b4e3a5dfab1bf4401ece2df94bdf9762f846b09de5defcecc8c6`. Build ID ứng dụng `doan-drive-2.0.1`, ELF hash nhúng `4455a703b8d610d91e71919213d5801e004656fe221dc81900e43cf89bf5b1e8`. Manifest khớp. |
| Binary rebuild của Bước 0 | 287.936 byte, SHA256 `24b38545f3f8c262dbd9948f7e6c2053511a0627c92994e6cc287bdb9e74c54d`. Options byte-identical với build lưu. Các segment/chỉ thị giống nhau trừ 32 byte trường ELF SHA256 trong app descriptor và checksum/hash footer theo nó. Esptool kiểm checksum và validation hash hai ảnh đều hợp lệ. Binary rebuild chỉ dùng làm bằng chứng build offline. |
| Firmware thật | Lần quan sát có bằng chứng gần nhất là 03A, app0 `0x10000` đã verify và HELLO cho `doan-drive-2.0` / v2. SHA256 ảnh 03A `4aee5db6bb4e0e5af4a5e862b0f85e84dadb674b2d1f6b61be5a319b5dcc8e9d`. Runtime hiện tại **UNKNOWN**. Thiếu node USB, `lsusb` lỗi libusb -99. Không mở cổng hoặc phát HELLO. |
| ROS 2 | Ubuntu 22.04.5 WSL2, ROS Humble, Python 3.10.12. So sánh `install/` với source và overlay 03B.1-FIX. Thư mục mặc định có executable cũ và thiếu `serial_protocol.py`. Overlay tách biệt trước đó và bản build audit có script v2 khớp source. Không quan sát được phiên ROS 2 của robot thật từ môi trường này. Không khởi chạy launch hay truy cập thiết bị. |

Arduino CLI 1.6.0, FQBN `esp32:esp32:esp32s3`, ESP32 Arduino Core và
Wire 2.0.17, ESP-IDF 4.4.7, FreeRTOS 10.4.3. Board build dùng flash
DIO/80 MHz/4 MB, partition default, USB CDC on boot tắt (HardwareSerial).
Flash vật lý 16 MB là bằng chứng ROM 03A. Sketch Robot dùng Arduino,
Wire, API I²C ESP-IDF và `esp_system`, tự đóng gói frame MKE-M18.
Không tìm thấy thư viện MKE-M18 cài riêng trong thư mục Arduino khai báo.
Thư viện/FQBN của firmware IoT **UNKNOWN**.
[Build options](../../results/stage_03/03b1_fix/firmware/build.options.json) ·
[Toolchain](../../results/preflight/step0_20261205_144613/toolchain.log) ·
[So sánh binary](../../results/preflight/step0_20261205_144613/fw_binary_delta.log) ·
[Image info](../../results/preflight/step0_20261205_144613/fw_image_info.log) ·
[Capture cũ](../../results/stage_03/telemetry_03a.ZUAocX/probe.jsonl)

Workspace gốc không có Git. Repository con LiDAR có thay đổi
`src/hclidar_driver_ros2_node.cpp` từ trước, khớp manifest bảo toàn.
Đối chiếu manifest Stage02, backup 03B.1-FIX, binary 03A và 03B.1-FIX
đều đạt. So sánh source với backup cho thấy các thay đổi deadline và
giao thức đã ghi trong 03B.1-FIX. Xem danh mục SHA256 thời điểm audit
để theo dõi mới/sửa/xóa ở các lần sau. Với file ngoài manifest cũ
và lịch sử không có Git, không thể xác nhận mọi thay đổi trước audit.
[Trạng thái repo và USB](../../results/preflight/step0_20261205_144613/environment.log) ·
[Manifest](../../results/preflight/step0_20261205_144613/workspace.sha256) ·
[Đối chiếu backup](../../results/preflight/step0_20261205_144613/delta_from_backup.diff)

## P0 đã cô lập trong install mặc định

Executable cũ `usb_bridge` có đường gửi `F` không qua ARM v2,
`robot_control.py` ghi trực tiếp byte hướng, `bench_wheels` gửi
lệnh `t...` PWM và `tune_speed` gửi `v...` dạng cũ. Với firmware
hiện tại chưa xác minh, không dựa vào việc thiết bị sẽ từ chối.
Đã sao lưu bốn file cài đặt, kiểm SHA256, rồi bỏ quyền thực thi của
chúng trong `install/robot_bringup/lib/robot_bringup/`. Nội dung
không đổi, ROS 2 không còn liệt kê bốn lệnh cũ. Đây là thay đổi
trên file generated, không đổi source; lần build ghi đè install
có thể thay đổi trạng thái này nên phải kiểm lại prefix và protocol
trước khi launch. Bản `measure_gyro` cũ chỉ đọc ROS nhưng chưa kiểm
nguồn IMU như bản v2 hiện tại, không dùng để xác nhận bias. Source
bridge mới giữ telemetry của 2.0 ở chế độ chỉ giám sát, chặn ARM/V
cho bản cũ và khóa phiên không tương thích. Không mở quyền chuyển động.
[Quyền file và checksum](../../results/preflight/step0_20261205_144613/legacy_disable.log) ·
[Lệnh mặc định sau cô lập](../../results/preflight/step0_20261205_144613/default_executables.log) ·
[Backup](../../backups/preflight/step0_20261205_144613/SHA256SUMS)

## Phần cứng và hai MPU

| Hạng mục | Dữ liệu đối chiếu | Trạng thái |
| --- | --- | --- |
| ESP32-S3, Mini PC, UART | ESP32 xử lý GPIO/ISR, PI, PWM qua I²C và watchdog; Mini PC chạy ROS, GUI và nhận LiDAR. UART logic 3,3 V theo ESP32-S3, sketch dùng 115200 8N1; 03A từng xác nhận qua USB–UART. | Model board mở rộng, pin UART ra đầu nối thực, mức tín hiệu encoder và nguồn logic hiện tại UNKNOWN. |
| MKE-M18, công suất | Sketch I²C0 SDA GPIO8/SCL GPIO9, 100 kHz, địa chỉ `0x40`. Nhà sản xuất công bố logic module 5 V, motor 8–13 V và ngõ I²C hỗ trợ master 3,3 V. Module tạo PWM/cầu H, không lấy xung PWM trực tiếp từ GPIO ESP32. | Điện áp thực đo, GND chung, pull-up tương đương và rail kéo lên, ACK, output, đặc tính brake, cơ chế ngắt công suất độc lập BLOCKED. Không mặc định 5 V an toàn tại chân ESP32. |
| Encoder và động cơ | Hai GA25-370 có encoder, 280 RPM danh định theo hồ sơ cơ khí. Trái A/B GPIO4/5, phải GPIO6/7; ISR cạnh CHANGE trên A, đọc B để xác định chiều, input pull-up nội, counter modulo, snapshot PI danh định 20 ms. | Mã linh kiện, điện áp động cơ/encoder, điện áp mức cao và ánh xạ thực tế UNKNOWN. |
| MPU định vị | Code đọc `0x68` cùng I²C0. Ghi `0x6B/0x1B/0x1C=0` để wake, đặt ±2 g và ±250 °/s. Đọc burst 14 byte, đổi g và °/s; bridge đổi sang m/s² và rad/s. `us` là tick MCU chụp trước burst. Sketch không cấu hình trực tiếp `SMPLRT_DIV` hay `DLPF_CFG`. 33 Hz là nhịp từng đo ở probe 2.0, không xác nhận ODR hay nhịp 2.0.1. | Vị trí, hướng trục thực, AD0, bus và nhận diện chủ thể UNKNOWN. Gyro bias/variance null. Giữ `main_imu_verified=false`. |
| MPU rung IoT | Vai trò yêu cầu raw/đơn vị theo thuật toán IoT. Theo thông tin người dùng trước, AD0 nối GND. Với MPU6050, AD0 thấp/cao chọn `0x68/0x69`. WHO_AM_I nhận diện loại, không phân biệt hai module cùng loại. | Không xác minh AD0/bus đang nối, ODR, ±g/±°/s, DLPF, timestamp, orientation, calibration và khả năng đọc đồng thời. |
| LiDAR Camsense X2 | Driver riêng USB, ROS launch `X2M` 115200, `/scan` và `laser_scan_frame`. | Không mở Serial LiDAR trong audit, chức năng hiện tại UNKNOWN. |

Nếu cả hai MPU cùng `0x68` trên một bus, ACK hoặc WHO_AM_I không
phân định nguồn, và thao tác cấu hình dải đo có thể tác động cả hai.
Khi được phép kiểm phần cứng, đối chiếu dây, mức nghỉ SDA/SCL, GND
và pull-up, nhận diện từng MPU ở điều kiện công suất ngắt. Nếu xác
nhận xung đột, chọn AD0 khác nhau nếu board cho phép hoặc dùng bus
riêng có pin đã kiểm. Cần xác nhận trước khi đổi dây/cấu hình. Giữ
chuỗi rung raw riêng khỏi Madgwick/EKF.
[ESP32-S3](https://documentation.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) ·
[MKE-M18](https://github.com/makereduvn/MKE-M18-BD62130-I2C-MOTOR-DRIVER-MODULE) ·
[MPU datasheet](https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/mpu-6000-datasheet1.pdf) ·
[MPU Register Map](https://cdn.sparkfun.com/datasheets/Sensors/Accelerometers/RM-MPU-6000A.pdf) ·
[Camsense driver](https://github.com/camsense/hclidar_driver_ros2)

## Xung đột tài nguyên, thuật toán và quyết định

- **IoT BLOCKED**. Không tìm thấy sketch/module được nhận diện là dự án
  IoT trong workspace, thư mục Arduino và các thư mục Desktop/Documents/
  Downloads đã kiểm. Điều đó không xác định mã nguồn IoT có tồn tại
  ở repo/thiết bị khác hay firmware đang chạy hay không. Chưa xác định
  FreeRTOS task/priority/core, stack, heap, CPU, timer, MQTT, Wi-Fi,
  reconnect, logging, FFT/ML, ISR hoặc cấu hình MPU của IoT.
- **Robot**. Sketch hiện tại đơn owner I²C0 trong loop Arduino, không tạo
  task IoT/Wi-Fi/MQTT/ML. Encoder ISR riêng và lock ngắn, UART RX xét tối
  đa 96 byte/lượt, TX tới 64 byte khi có chỗ; thời hạn theo micros.
  Số liệu footprint build chưa phản ánh heap/stack/high water mark hay
  tải thật. Một task IoT đọc bus chung có thể tranh lock và trì hoãn STOP.
  Wi-Fi/reconnect, logging/FFT/ML có thể tăng jitter và quá tải buffer;
  ngược lại, Robot ưu tiên STOP/TX và bỏ bớt đọc MPU khi sát deadline,
  nên cadence của Robot không phù hợp làm clock raw của IoT. Cần source,
  sơ đồ bus và đo đồng thời sau khi xác minh danh tính hai cảm biến.
- **Thuật toán**. Đọc và chạy regression trên Differential Drive,
  encoder rollover, ramp, PI, safety state, deadline/watchdog, ESTOP,
  stall, reconnect, lease, freshness, USB parser, wheel odometry và
  joint states. Launch giữ RobotStatePublisher/TF, Madgwick chế độ
  6 trục không phát TF. Bridge có thể publish IMU thô chưa xác minh,
  nhưng launch không đặt input IMU cho EKF khi `main_imu_verified=false`
  hoặc chưa có bias/TF. EKF wheel-only giữ vai trò odom → base_link.
  TF/EKF trên robot thật **BLOCKED**. Không thay thuật toán, sampling
  hay cấu hình nguồn. Giữ Robot calibration 65/65 mm, track 0,208613076 m,
  CPR 450,6/494,8, dấu −1/+1 và Kp/Ki 0,08/0,5. Giữ quy trình Encoder
  Calibration → System Identification/Dead Zone → Least Squares/
  Feedforward → PI Calibration → UMBmark. Chưa hiệu chuẩn thêm.

| Mức | Sai lệch và xử lý |
| --- | --- |
| P0 | Đã cô lập bốn lệnh legacy generated. Phần cứng vẫn NO-GO: 2.0.1 giữ watchdog 200 ms và reserve STOP 45 ms, logic mock chặn lệnh mới sau deadline, song IDF I²C có nhánh chờ event dài hơn timeout danh nghĩa. Driver ACK/STOP failure, WCET, ngắt nguồn độc lập và firmware thật chưa được chứng minh trong cấu hình hai đồ án. |
| P1 | Firmware hiện tại UNKNOWN, mã IoT và bằng chứng chạy đồng thời thiếu. Không hòa trộn overlay legacy. Core mới mở quyền ARM/V chỉ khi handshake v2 định danh đúng 2.0.1; điều này chưa thay thế Checkpoint B. |
| P2 | Nguồn IMU tại `0x68`, hướng trục, encoder thực tế, gyro bias, calibration đều cần xác minh riêng. |
| P3 | GUI offscreen đạt. Logging/tần số telemetry với tải IoT chưa đo. |

| Test hiện tại | Kết quả |
| --- | --- |
| Firmware Robot và sketch I/O | Build offline PASS, không nạp. |
| Parser/kinematics/timestamp/lease và bridge compatibility | 28/28 regression, 3/3 compatibility, 9/9 probe PASS offline. |
| Production-style mock | 2 nhóm firmware, case P0 và 22/22 fault injection PASS offline. |
| ROS build và GUI | Build Humble trong overlay tách và PyQt6 offscreen PASS. |
| Runtime Robot/IoT và phần cứng | Firmware live UNKNOWN, USB/ACK/STOP/IMU/IoT integration BLOCKED. |

[Log và manifest](../../results/preflight/step0_20261205_144613) ·
[Giới hạn I²C và Checkpoint B](../stage_03/DEADLINE_WATCHDOG_FIX.md)

Để chuyển sang nhiệm vụ phần cứng, cần đường dẫn hoặc archive đúng
bản IoT, sơ đồ nối dây hiện tại của hai MPU/driver cùng thông tin ngắt
công suất và xác nhận mới rằng nguồn công suất đã ngắt vật lý và cổng
ESP32 rảnh trước mọi phép đọc có khả năng reset. Sau đó mới xác minh
runtime và định danh từng MPU. Bước kiểm tra này không thay đổi firmware
đang nạp, wiring, địa chỉ, bus, các bộ lọc hoặc thông số calibration.

## Bước 0 bổ sung cho 03B.1-VERIFY

Đọc baseline và đối chiếu source, binary, backup cũng như prefix ROS đã audit.
Quyền thực thi của bốn lệnh điều khiển legacy trong install mặc định vẫn được
cô lập. Chạy lại regression offline, kết quả PASS. USB thật tiếp tục BLOCKED,
firmware runtime và xung đột IoT hiện tại vẫn UNKNOWN. Kết luận NO-GO cho
Checkpoint B được giữ. Source, wiring, firmware đang nạp và calibration giữ
nguyên. [Báo cáo 03B.1-VERIFY](../stage_03/DEADLINE_WATCHDOG_VERIFY.md)

## 03B.1-VERIFY đầy đủ — 2026-12-05 14:58 +07:00

Đối chiếu lại AGENTS.md, baseline revision 2, source manifest, binary
2.0/2.0.1, backup và overlay trước khi chạy. So inventory trước sửa
không phát hiện file Robot bị thêm/xóa trong tập theo dõi hoặc thay đổi
source ngoài sai lệch lịch sử đã biết. Repo con LiDAR vẫn có chỉnh sửa
từ trước khớp manifest. ROS Humble, Ubuntu 22.04.5 WSL2, Python 3.10.12;
USB node vắng và libusb lỗi -99. Mã nguồn IoT và runtime hiện tại vẫn
UNKNOWN/BLOCKED. Không kiểm trực tiếp wiring, thiết bị hay nguồn.

Trong nhiệm vụ này, sau Bước 0 đã tái hiện khe nhận V qua deadline,
lưu backup rồi sửa mỗi sketch nhận V và allowlist. Source/binary mới
2.0.2 protocol v2, app 287.952 byte, SHA256
`d216d141632074cae0d016ecee7f71808dcb21e98e86bc09db17b3082026d189`.
Bản 2.0/2.0.1 chỉ monitor với bridge mới. ROS build overlay tách riêng,
default legacy vẫn quarantine và không launch. Không đổi calibration,
GPIO, bus, sampling, các thành phần bảo toàn hoặc firmware đang nạp.
Build verbose xác minh **Wire 2.0.0 đi kèm ESP32 Core 2.0.17**; chỉnh rõ
cách ghi phiên bản trong baseline.

Regression PASS offline. Ma trận 27 ca giữ 13 ca vi phạm deadline STOP
dù không có giao dịch khác 0. Khe gia hạn V khi scheduler trễ đã được chặn
offline bằng kiểm lại watchdog tại commit. I²C và tính tương thích IoT
thật chưa xác minh. **GO_OFFLINE · NO_GO_MOTION · BLOCKED_HARDWARE**.
[Log mới](../../results/stage_03B1_verify/run.YFwjYR) ·
[Robot–IoT](../stage_03B1_verify/ROBOT_IOT_COMPATIBILITY.md) ·
[Deadline](../stage_03B1_verify/DEADLINE_VERIFICATION.md)

## 03B.1-HW-PREP — 15:08 +07:00

Kiểm lại AGENTS.md, baseline revision 3, source snapshot, các binary và
backup gốc cùng prefix ROS của overlay lưu. Không phát hiện thay đổi trong
tập source/firmware được theo dõi; ROS overlay đã lưu vẫn khớp file nguồn,
bốn executable điều khiển legacy vẫn bị khóa. Git con LiDAR giữ chỉnh sửa
từ trước, checksum file bảo toàn khớp. Mã IoT, topology và wiring thực tế
vẫn chưa xác minh. Cổng USB chưa khả dụng trong phiên. Runtime UNKNOWN.
Chưa mở Serial hoặc thử chuyển động.

Thêm công cụ định danh file dump app slot và kiểm pipeline 120 giây với
mock, chốt điều kiện đọc board, backup, verify và rollback. Không đổi bất
kỳ file firmware/bridge/configuration. Binary 2.0.2 tiếp tục là ứng viên
kiểm thử, chưa sẵn sàng nạp. GO_OFFLINE / BLOCKED_HARDWARE / NO_GO_MOTION.
[Log](../../results/stage_03B1_hw_prep/run.d3Iu1i) ·
[Hồ sơ readiness và quy trình đo](../stage_03B1_hw_prep/HARDWARE_READINESS.md)

## 03B.1-HW-TEST — kiểm kê mới, dừng trước A2

**GO_OFFLINE · GO_PASSIVE_USB_INVENTORY · BLOCKED · NO_GO_MOTION.**
Kiểm lại manifest/backup và overlay lưu, bốn executable legacy vẫn mode
644, source/robot.yaml và các file bảo toàn vẫn khớp. Runtime, dây và source
IoT vẫn UNKNOWN. Kiểm kê thụ động báo libusb -99, không có node Serial.
Chưa xác nhận A2 cho phiên này. Không đọc/ghi flash, không dùng Serial,
không chạy lại full regression, không tạo binary hoặc mô phỏng mới.
Không có dữ liệu timing trên board. Hồ sơ mới chỉ ghi bằng chứng phiên và
checkpoint; giữ nguyên firmware, cấu hình và log lịch sử.
[Log](../../results/stage_03B1_hw_test/run.lbPxag) ·
[Xác minh phần cứng](../stage_03B1_hw_test/ACTUAL_HARDWARE_VERIFICATION.md)

## 03B.1-HW-TEST tiếp tục — kiểm kê Ubuntu đã có, chờ A2

Ubuntu thật đã quan sát USB–UART ESP32 5CF7072537 mode 0660, root:dialout,
ttyACM0, fuser không báo tiến trình tại thời điểm kiểm; LiDAR 5B90000071
ánh xạ ttyACM1. Codex vẫn libusb -99 và thiếu node Serial. Source Robot,
robot.yaml, binary 2.0.2, options, backup, ROS overlay và bốn executable
legacy cô lập khớp hồ sơ. Safety source vẫn watchdog 200 ms, reserve 45 ms,
I²C timeout cấu hình 20 ms và kiểm lại deadline lúc commit V. Không phát
hiện source IoT mới trong nơi kiểm tra. GPIO/I²C theo source không đổi;
định danh hai MPU, wiring và runtime vẫn UNKNOWN. Không chạy lại regression.
A2 chưa xác nhận; không có readback mới, không thông qua FLASH hay Checkpoint B.
[Ubuntu do người dùng báo](../../results/stage_03B1_hw_test/a2.ZkeBHJ/ubuntu_inventory_user_report.tsv) ·
[Codex kiểm USB](../../results/stage_03B1_hw_test/a2.ZkeBHJ/passive_usb_codex.log) ·
[Manifest và toolchain](../../results/stage_03B1_hw_test/a2.ZkeBHJ/integrity.log) ·
[Lệnh đọc sau A2](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md)

## 03B.1-HW-TEST — A2 cấp quyền đọc, USB Codex còn BLOCKED

A2 được người dùng xác nhận cho đọc/backup ESP32 ID 5CF7072537 và nguy cơ
reset, công suất ngắt. Không cấp quyền ghi hoặc vận hành. Source manifest,
file bảo toàn, ảnh 2.0.2 và backup trước 03A còn khớp. Codex vẫn thiếu
by-id/by-path và libusb -99; trình đọc dừng trước esptool. Không có readback,
archive hoặc firmware runtime mới. Quy trình đọc chỉ tiếp tục trong Ubuntu
thật. FLASH chưa duyệt và Checkpoint B NO-GO.
[USB log](../../results/stage_03B1_hw_test/a2_read.4bpNaF/passive_usb.log) ·
[Đọc và bảo toàn](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md)

## 03B.1-HW-TEST — Đã thu readback trên Ubuntu thật

A2 cho đọc, terminal Ubuntu thật xác nhận chip/MAC, flash vật lý
16 MB, security flags và encryption counter bằng 0. Bảng phân vùng,
OTA và boot region trùng hồ sơ 03A và chọn app0. Backup đủ 1.310.720
byte đã verify trên thiết bị và SHA256SUMS được kiểm lại. App0 hiện
UNKNOWN_IMAGE; descriptor 6671d0b/ESP-IDF v5.5.5. Firmware runtime,
protocol và source IoT chưa xác minh. Source Robot/cấu hình vẫn khớp
manifest. Không ghi flash hay thu mẫu timing. Firmware deployment
NOT READY và Checkpoint B NO-GO.
[Readback](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md) ·
[Đối chiếu](../../results/stage_03B1_hw_test/a2_read.4bpNaF/readback_audit.json)

## 03B.1-HW-TEST — rà soát registry và recovery trước FLASH

Source Robot, backup app0, manifest, board options, ROS overlay lưu và
bốn executable legacy đã đối chiếu. GPIO/I²C, watchdog 200 ms, reserve
45 ms, timeout I²C 20 ms và safety rules không thay đổi. Không có
đường dẫn source/binary IoT được cung cấp; wiring thật chưa đối chiếu.
Không chạy regression lại vì source/binary không đổi.

Ảnh UNKNOWN_IMAGE có vùng từ đầu ảnh tới hết digest 957.904 byte,
khác với bản sao toàn slot 1.310.720 byte. App0 rollback plan đã được
chuẩn bị dựa trên verified dump, full-system recovery chưa xác minh.
Core của ứng viên có nhánh xóa NVS ở boot; đọc thêm NVS/SPIFFS cần
phê duyệt hẹp. Không mở Serial, đọc thêm flash, flash, cấp công suất
hoặc thu timing. Deployment NOT READY; Checkpoint B NO-GO.
[Registry](../../firmware_registry/FIRMWARE_REGISTRY.md) ·
[Recovery](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md)

## 03B.1-HW-TEST · Đối chiếu source IoT · 2026-12-05T15:48:22+07:00

**GO_OFFLINE · BLOCKED_HARDWARE · NO_GO_MOTION.** Source IoT chính thức
đọc được. Robot source, binary và app0 backup khớp manifest. Shell dùng
install mặc định, bốn executable legacy mode 644; parser overlay riêng
2.0.2 khớp source. Không khởi chạy ROS runtime. Không chạy lại regression
vì chỉ cập nhật tài liệu.

App0 A2 tiếp tục UNKNOWN_IMAGE exact và runtime UNKNOWN. So nguồn đạt
PROBABLE_SOURCE_MATCH nhờ 10 marker trong phần app đã xác thực. Source
IoT có Wi-Fi/HTTP motor control, MPU6500 lấy rung trái và host xử lý FFT;
không có IoT binary gốc trong thư mục cung cấp. Robot/IoT cùng cấu hình
GPIO8/9, MPU 0x68 và MKE-M18 0x40, tạo rủi ro dùng nhầm MPU hoặc đụng bus
nếu dùng chung phần cứng. Đấu nối chưa xác minh; giữ main_imu_verified=false.
Ứng viên 2.0.2 nguyên hash, NOT READY. Đề xuất bổ sung riêng NVS 20 KiB
trước ghi/boot, chờ phê duyệt đọc; không đọc flash hoặc ghi thêm. Checkpoint
B giữ NO-GO. [Phân tích](../stage_03B1_hw_test/ROBOT_IOT_SOURCE_ANALYSIS.md) ·
[Kiểm tra](../../results/stage_03B1_hw_test/iot_source.Swe2Z2/preflight_checks.log)

## 03B.1-HW-TEST · Đổi MPU Robot · 2026-12-05T16:01:53+07:00

**GO_OFFLINE / BLOCKED_HARDWARE / NO_GO_MOTION.** Preflight đã kiểm
manifest source Robot 2.0.2, binary, backup A2 và 18 file IoT trước sửa,
đối chiếu parser overlay và quyền executable. Source IoT nguyên vẹn.
Sau bản sửa Robot 2.0.3, MPU chính chỉ ở 0x69; WHO_AM_I 0x68 là giá trị
nhận dạng, không phải địa chỉ dự phòng. Runtime chưa xác minh. 28
regression, 22 fault injection, ma trận 27 ca và các nhóm kiểm thử khác
đã chạy lại. Giữ 13 ca STOP trễ hạn. Hai sketch và ROS overlay riêng
build PASS. Bridge v2 chưa cấp ARM/V. Chờ xác minh AD0, backup NVS,
duyệt ghi riêng và xác minh cutoff.
[Báo cáo](../stage_03B1_hw_test/MAIN_IMU_ADDRESS_CHANGE.md) ·
[Preflight](../../results/stage_03B1_hw_test/main_imu_2_0_3/preflight.log).

## 03B.1-HW-TEST · Pha A offline · 2026-12-05T16:25:23+07:00

**GO_OFFLINE / BLOCKED_HARDWARE / NO_GO_MOTION.** Không có drift kể từ
16:01: inventory 44/44 khớp, binary 2.0.3 `4246fec6…341c`, app0 backup
`19baae5d…2b87`, baseline/history 0011 giống hệt, không file mới. Hai thiết
bị USB hiện diện, `dialout` đủ, `fuser` sạch, nhưng **không mở cổng**.
Người dùng chưa duyệt đọc NVS nên chỉ làm phần offline. Phát hiện P1:
overlay ROS mặc định còn bridge cũ 15.218 B mode 644 và thiếu
`serial_protocol.py`, trong khi source 2.0.3 là 22.516 B + parser 7.623 B →
không chạy runtime từ overlay mặc định. NVS erase branch của Core 2.0.17
tái xác nhận. Dữ liệu bench 03/12 (20 file) đã lưu vào
`diagnostics/backups/legacy_bench_20261203/` và ghi baseline revision 12 với
phân loại `LEGACY_PROTOCOL_ONLY`; `track` vẫn chưa đo thực nghiệm. Kế hoạch
FLASH 2.0.3 đã soạn nháp, trạng thái NOT_AUTHORIZED. Checkpoint B NO-GO;
13/27 ca STOP vẫn FAIL. [Báo cáo Pha A](../stage_03B1_hw_test/PHASE_A_OFFLINE_READINESS.md) ·
[Kế hoạch FLASH nháp](../stage_03B1_hw_test/FLASH_PLAN_2_0_3_DRAFT.md)

## 03B.1-HW-TEST · NVS backup · 2026-12-05T16:45:46+07:00

**GO_OFFLINE / PASS_HARDWARE (chỉ đọc NVS) / NO_GO_MOTION.**
Người dùng phê duyệt chỉ đọc NVS và xác nhận đủ điều kiện an toàn. Phiên
OpenCode chạy được `wsl.exe` → lần đầu tiên mở được cổng ESP32 từ agent
(khác Codex `libusb -99`). Nhận dạng: ESP32-S3 rev v0.2, MAC
`90:70:69:f6:d6:50` khớp 03A, flash 16 MB; cổng by-id lúc đọc → `ttyACM1`
(đã re-enumerate). NVS `0x9000/0x5000` đọc 2 lần giống hệt, `verify_flash`
OK, SHA256 `9b863da2…6486b`, lưu 0600 tại `nvs.20261205_164546`. app0
recheck giữ nguyên `19baae5d…2b87` → không có ghi flash. Không mở LiDAR,
không I²C, không cấp công suất. Loại blocker "NVS backup pending"; còn
runtime UNKNOWN, 13/27 ca STOP, I²C/timing thật, cutoff độc lập, AD0/MPU.
FLASH NOT_AUTHORIZED.
[Chi tiết](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md) ·
[Bằng chứng](../../results/stage_03B1_hw_test/nvs.20261205_164546/run.log)

## 03B.1-HW-TEST · Yêu cầu nạp firmware · 2026-12-05T17:53:36+07:00

**BLOCKED_HARDWARE · NO_FLASH · NO_GO_MOTION.** Người dùng yêu cầu đọc dự án
và nạp code vào ESP32. Bước 0 rút gọn: manifest 44/44 `OK`, source
`doan-drive-2.0.3` protocol 2 (MPU chính `0x69`), binary
`4246fec6…341c` khớp baseline, bốn executable legacy vẫn `644`.
Windows chỉ thấy CH343 `5B90000071` = cổng LiDAR (COM3); ESP32
`5CF7072537` **không hiện diện**, WSL không có node Serial. Không mở cổng,
không đọc/ghi flash, không cấp công suất. `flash` vẫn NOT_AUTHORIZED;
Checkpoint B NO-GO. Cần cắm ESP32, xác nhận ngắt nguồn công suất, kê bánh và
phê duyệt FLASH riêng cho SHA256 trên trước khi thực hiện.
[Quyết định](../../results/stage_03B1_hw_test/flash_request_20261205/DECISION.md) ·
[Kiểm kê cổng](../../results/stage_03B1_hw_test/flash_request_20261205/serial_inventory.log) ·
[Bước 0](../../results/stage_03B1_hw_test/flash_request_20261205/step0_checks.log)

## 03B.1-HW-TEST · Rà soát lại trước nạp ESP32 · 2026-12-05T18:31:17+07:00

**GO_OFFLINE · BLOCKED_HARDWARE · NO_GO_MOTION.** Manifest source và
binary 2.0.3 khớp. Bản sao app0/NVS kiểm tra được trên đĩa. Kiểm cú pháp
workspace, 10 ca bridge/IMU/EKF/compat/probe và build overlay ROS riêng
PASS_OFFLINE. Overlay mặc định vẫn là bản cũ và được giữ nguyên.
Không thấy thiết bị ESP32 by-id trong phiên agent; Windows interop
trả lỗi socket. FLASH chưa thực hiện. Cần xác nhận nguồn công suất
đã ngắt và phê duyệt ghi đúng binary, sau đó xác minh lại board/layout
và nội dung so với backup trước khi ghi.
[Hồ sơ và log](../../results/stage_03B1_hw_test/deploy_review.U9zbyZ/DECISION.md).

## Launcher giám sát · 2026-12-05T18:54:01+07:00

**GO_OFFLINE · BLOCKED_HARDWARE · NO_GO_MOTION.** Trước sửa, source khớp
manifest 2.0.3. Sau sửa, `python3 app.py` mở launch giám sát qua overlay
riêng. 6 test launcher, 28 regression bridge, 3 compatibility, 3 IMU/EKF,
hai nhóm Qt offscreen và colcon đều PASS_OFFLINE. Log esptool phiên trước
xác nhận ghi và verify app0 2.0.3. Người dùng báo probe v2 PASS với 177
mẫu DISARMED và imu:null. Log launch cũ xác nhận nhận điểm LiDAR, còn
/scan và MPU trên phần cứng chưa thử lại. Checkpoint B NO-GO.
[Báo cáo](../stage_03B1_hw_test/MONITOR_LAUNCHER.md) ·
[Bằng chứng](../../results/monitor_launcher.YTQwh5/).

## Mũi tên RViz và kiểm tra bộ lọc · 2026-12-05T19:12:43+07:00

Bỏ đúng display Odometry EKF khỏi hai cấu hình RViz của mô hình Robot.
YAML trước/sau chỉ khác display này. Không thay topic odometry, TF, bộ
lọc, driver hoặc firmware. Build overlay hiện hành tạm dừng vì người dùng
đang giữ khóa phiên giám sát. Cập nhật overlay sau khi phiên hiện tại đóng.

Madgwick thiếu đầu vào: log ghi imu:null và chờ /imu/data_raw. EKF cấu
hình chỉ dùng odometry bánh, kiểm tra gate IMU/EKF 3/3 PASS_OFFLINE. SDK
LiDAR có báo nhận điểm và báo lỗi; sandbox không xác minh được mẫu ROS
qua DDS. Launch hiện dùng /scan, không khởi chạy KalmanScan. Kiểm thử
offline logic KalmanScan với mẫu tổng hợp đạt. Không bật bộ lọc mới,
không mở khóa chuyển động. Checkpoint B NO-GO.
[Bằng chứng](../../results/rviz_sensor_check.l29p3K/).

## Chẩn đoán MPU Robot trên phiên giám sát

**GO_OFFLINE · BLOCKED_HARDWARE · NO_GO_MOTION.** RViz mở được với XCB.
USB Bridge vẫn nhận telemetry và log imu:null. Probe trước của người dùng
báo 177 mẫu DISARMED/imu:null. Trong firmware 2.0.3, lỗi STOP không ACK
đưa state về FAULT và bỏ qua MPU; nếu telemetry hiện tại là DISARMED với
motor_i2c [0,0], tập trung kiểm ACK và WHO_AM_I của MPU Robot tại 0x69.
Không đổi địa chỉ 0x68 dành cho IoT. DDS và USB trong phiên agent bị chặn.

Thêm hai kịch bản mock cho cấu hình MPU bị NACK và STOP chưa được ACK;
9/9 ca MPU và toàn bộ hồi quy hiện hành đạt offline. Kết quả firmware
hoạt động khi mô phỏng đúng model không chứng minh module thật phản hồi.
Ma trận vẫn giữ 13/27 vi phạm hạn STOP. Firmware vận hành, launcher,
ROS overlay, calibration và LiDAR giữ nguyên. Chờ telemetry từ Ubuntu
và kiểm tra I²C thật trước khi thay code hoặc wiring.
[Bằng chứng offline](../../results/stage_03B1_hw_test/mpu_triage.ffwCv2/).

### Telemetry Ubuntu sau kiểm tra MPU

Mẫu người dùng cung cấp ở phiên 3771551371, sequence 20027, báo DISARMED,
motor_i2c [0,0], motor_ack_pwm [0,0] và imu:null. STOP đã được ACK tại tầng
I²C, nên loại nhánh bỏ đọc MPU vì STOP chưa được ACK tại mẫu này. Còn phải
đo ACK và WHO_AM_I tại 0x69 để phân biệt thiếu phản hồi, sai danh tính,
NACK khi cấu hình hoặc lỗi đọc mẫu. Chưa đổi firmware hoặc sơ đồ phần
cứng. [Mẫu telemetry người dùng](../../results/stage_03B1_hw_test/mpu_triage.ffwCv2/operator_sample.json).

## Sketch chẩn đoán MPU một bo · 2026-12-05T19:23:36+07:00

**GO_OFFLINE · BLOCKED_HARDWARE · NO_GO_MOTION.** Manifest trước sửa khớp.
Người dùng xác nhận không có bộ đọc I²C hoặc bo dự phòng. Mở rộng riêng
sketch robot_io_check để phân loại ACK, WHO_AM_I và số byte đọc MPU,
không gửi PWM và không địa chỉ IoT. Build ESP32-S3 và kiểm thử mock đạt.
Firmware Robot và IoT giữ nguyên. Chưa có phê duyệt ghi diagnostic hay
rollback. Cần sao lưu app0/NVS hiện tại trước khi xem xét triển khai.
[Hồ sơ](../stage_03B1_hw_test/MPU_DIAGNOSTIC_FIXTURE.md).

### Kết quả ghi ảnh chẩn đoán MPU

PASS_HARDWARE cho backup app0 Robot/NVS và write/verify ảnh chẩn đoán
robot-io-check-mpu-v1. NVS khớp ngay sau ghi. ESP32 còn ở bootloader,
chờ log sau EN/RST. Chưa nghiệm thu MPU và chưa rollback.
[Log ghi](../../backups/stage_03B1_hw_test/firmware/pre_mpu_fixture.2azJ84/status.log).

## Robot MPU6500 · 2026-12-05T19:37:35+07:00

**GO_OFFLINE · NO_GO_MOTION.** Manifest trước sửa khớp. Telemetry của
sketch chẩn đoán xác nhận ACK Robot 0x69 và WHO_AM_I=0x70. Robot 2.0.3
từ chối identity này; 2.0.4 chấp nhận cùng với 0x68 tại đúng địa chỉ
Robot. Không đọc hoặc sửa MPU IoT. Build ESP32-S3, overlay và hồi quy
PASS_OFFLINE. 11 ca mock MPU đạt, ma trận cố định 13/27 STOP trễ.
App0 đang chứa diagnostic theo log hardware gần nhất. Chưa duyệt ghi
2.0.4. Giữ main_imu_verified=false và Checkpoint B NO-GO.
[Phân tích và kết quả](../stage_03B1_hw_test/MPU6500_ROBOT_FIX.md).

## Robot 2.0.4 · Verify flash và dữ liệu MPU · 2026-12-05T19:44:32+07:00

**PASS_HARDWARE (đọc IMU, 5 giây) · NO_GO_MOTION.** Manifest source 2.0.4
khớp; flash và verify app0/NVS thành công. Probe người dùng báo 165/165
mẫu DISARMED có IMU, 0 mẫu imu:null. Đây là bước xác nhận đường dữ liệu,
chưa có dữ liệu hiệu chuẩn trục/bias hoặc đo thời gian dừng thực tế.
Giữ main_imu_verified=false và Checkpoint B NO-GO.
[Báo cáo](../stage_03B1_hw_test/MPU6500_ROBOT_FIX.md).

## Điều khiển góc nhìn RViz · 2026-12-05T19:56:32+07:00

Manifest trước sửa khớp. Thêm Move Camera, Focus Camera, Select, Measure
và bảng Views/Selection cho 2D/3D live và preview. Orbit 3D đặt tâm gần
thân Robot theo base_link; 2D giữ TopDownOrtho. Kiểm thử YAML và plugin
offline đạt. Các display của mô hình, TF, LiDAR Best Effort, cấu hình
EKF và chính sách Checkpoint B NO-GO giữ nguyên. Không thay firmware.
Overlay chính đang được phiên giám sát giữ khóa; chỉ cập nhật sau khi
phiên hiện tại đã đóng. [Bằng chứng](../../results/rviz_orbit.uxOHC1/).

## Phục hồi lúc bắt đầu telemetry · 2026-12-05T20:21:08+07:00

Log người dùng 20:15 có Madgwick chờ dữ liệu, RViz loại /scan và không có
cảnh báo imu:null từ bridge. Chưa xác minh USB/DDS trực tiếp. Tái hiện lỗi
bridge nhận HELLO nhưng không có sample đầu tiên sẽ giữ session. Sửa để
tái bắt tay sau timeout 300 ms và báo rõ SERIAL_UNAVAILABLE,
WAITING_HELLO, WAITING_TELEMETRY. Cấu hình RViz giám sát lấy base_link
để hiển thị /scan khi chưa có odom. 42 test offline và build overlay riêng
PASS. Overlay giám sát hiện hành còn khóa vì phiên cũ. Không đổi firmware
hoặc driver, giữ NO-GO.
[Bằng chứng](../../results/imu_startup_recovery.h43lbN/).
