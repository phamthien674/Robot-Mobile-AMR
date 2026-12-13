# 03B.1-HW-TEST — Xác minh phần cứng

**GO_OFFLINE · GO_PASSIVE_USB_INVENTORY · BLOCKED trước A2 · NO_GO_MOTION.**
Cho phép kiểm kê thụ động, nhưng phiên WSL2 này trả libusb -99 và thiếu mọi
node by-id/by-path/ttyACM/ttyUSB. Không xác minh được hai thiết bị, ánh xạ
tty, quyền thực tế hoặc tiến trình giữ cổng. Thiếu thiết bị trong phiên
không chứng minh USB trên Windows hoặc terminal Ubuntu của người dùng đã
ngắt. Chưa nhận xác nhận A2 mới. Không mở cổng ESP32 hay LiDAR.
[Log kiểm kê](../../results/stage_03B1_hw_test/run.lbPxag/passive_usb.log)

Bước 0 đối chiếu AGENTS.md, baseline revision 4, các báo cáo stage_03
(gồm báo cáo 03B.1-FIX), VERIFY/HW-PREP, source, backup, manifest và
overlay. Source theo dõi và file bảo toàn khớp SHA256; source không có
thay đổi mới được xác minh. Hai sketch tìm thấy là robot_drive và
robot_io_check. Repo con LiDAR giữ chỉnh sửa lịch sử. Cấu hình nguồn
khai báo watchdog 200 ms, reserve 45 ms và I²C timeout danh nghĩa 20 ms.
Kiểm commit V khi hết quyền, chặn phát sau deadline, ESTOP/session và
STOP failure đối chiếu với source đã có hồi quy. Không chạy lại suite
vì source khớp, blocker hiện thuộc USB/A2.
[Đối chiếu integrity](../../results/stage_03B1_hw_test/run.lbPxag/integrity.log) ·
[Preflight](../preflight/SYSTEM_CONSISTENCY_CHECK.md)

| Hạng mục | Trạng thái |
| --- | --- |
| Source Robot / binary | Source 2.0.2 v2, binary đã build khớp manifest. |
| Runtime / ROS | Firmware đang chạy UNKNOWN. Lần xác minh thật cuối là 2.0 tại 03A. Shell hiện resolve prefix mặc định; bốn executable legacy mode 644. Overlay 2.0.2 đã lưu khớp file nguồn nhưng chưa sử dụng với board trong phiên này. |
| I²C và sensor | Theo code, I²C0 SDA8/SCL9, 100 kHz, MKE-M18 0x40; MPU định vị được đọc tại 0x68; encoder trái 4/5, phải 6/7. AD0 nối GND của MPU IoT chỉ là dữ kiện lịch sử. Bus/address/định danh thực của cả hai MPU vẫn UNKNOWN. Hai MPU cùng 0x68 trên cùng bus sẽ xung đột; ACK không phân biệt. |
| Robot–IoT | Không có mã IoT được định vị trong phạm vi đã kiểm, không có sơ đồ mới. Kiến trúc luân phiên/cùng chạy, Wi-Fi/MQTT, FreeRTOS task, heap, stack và ảnh hưởng timing UNKNOWN. |
| Nguồn vật lý | Nguồn logic, công suất ngắt vật lý, ngược nguồn USB, GND/pull-up, mức điện áp và ngắt công suất độc lập chưa xác nhận cho lần này. |

## Điều kiện tiếp tục A2

1. Kiểm kê trong Ubuntu thật. Nếu Ubuntu không thấy cổng, chạy
   `usbipd list` trong Windows PowerShell. Xác minh đúng ESP32 dựa trên
   thiết bị thực và ID lịch sử 5CF7072537; LiDAR lịch sử 5B90000071.
   Nếu cần, chỉ bind ESP32 dưới PowerShell Administrator khi chưa share
   và attach bằng BUSID hiện tại. Không attach/reset LiDAR cho phép thử
   ESP32. [Hướng dẫn USB/IP của Microsoft](https://learn.microsoft.com/en-us/windows/wsl/connect-usb)
2. Gửi output Ubuntu gồm lsusb, by-id/by-path, ttyUSB/ttyACM, readlink,
   stat và fuser của đúng ESP32. Gửi path IoT và wiring/nguồn hiện tại nếu có.
3. Xác nhận trực tiếp đúng cổng, công suất ngắt vật lý, nguồn logic phù hợp,
   không cấp ngược, cổng rảnh và đồng ý kiểm firmware + đọc flash, hiểu kết
   nối có thể reset. Xác nhận này chỉ mở phần đọc. Ghi flash cần checkpoint
   riêng sau khi thông tin thiết bị và recovery đã được xác lập.

## Kiểm kê tiếp theo — 15:23 +07:00

Ubuntu thật theo log người dùng đã nhận hai USB–UART 1a86:55d3.
ESP32 ID 5CF7072537 → ttyACM0, mode 0660 root:dialout, fuser không
báo tiến trình tại thời điểm kiểm. LiDAR ID 5B90000071 → ttyACM1.
Dùng by-id để tránh đảo thiết bị nếu tty thay đổi. Đây là kiểm kê adapter,
chưa xác minh chip/flash/runtime của ESP32 ở lần này. Codex thử lại,
không có character device by-id/by-path, libusb -99 và phiên sandbox
không có dialout. Quyền đọc/ghi thiết bị thật chưa xác minh từ Codex.
Không chỉnh quyền, driver, kernel hoặc sandbox. A2 chờ xác nhận mới.
[Log người dùng](../../results/stage_03B1_hw_test/a2.ZkeBHJ/ubuntu_inventory_user_report.tsv) ·
[Log Codex](../../results/stage_03B1_hw_test/a2.ZkeBHJ/passive_usb_codex.log)

## Bằng chứng A2 từ Ubuntu thật

Đã kết nối ROM với ESP32-S3 rev v0.2 đúng MAC lịch sử qua USB
5CF7072537. Flash vật lý 16 MB, security flags và encryption
counter bằng 0. Có image app hợp lệ trong app0 được metadata boot
chọn, nhưng đó là UNKNOWN_IMAGE. App version descriptor là 6671d0b,
ESP-IDF v5.5.5. Không xác định firmware đang chạy, protocol, source
IoT, hai MPU hay mạch ngắt công suất từ phép đọc này.
[Đọc và recovery](FIRMWARE_READBACK_AND_RECOVERY.md)

## Đối chiếu phần cứng phục vụ recovery

Source Robot tiếp tục khai báo I²C0 GPIO8/9, 100 kHz, MKE-M18 0x40,
MPU 0x68, encoder quadrature A/B trái 4/5 và phải 6/7. ISR đếm trên
cạnh A, dùng B cho chiều; Robot gửi lệnh hai kênh qua I²C và STOP
từng bánh. ACK báo giao dịch, không đo đầu ra công suất. MPU phụ từng
được báo AD0 nối GND. Nếu đúng là MPU6050 và hai MPU cùng bus với
cùng địa chỉ 0x68, cần đối chiếu AD0 để cân nhắc 0x69 hoặc tách bus
sau phê duyệt. Live bus/address/pull-up/mức logic, sampling/DLPF,
GPIO conflict, timer/task, Wi-Fi/MQTT, CPU/RAM và contention của IoT
vẫn UNKNOWN. Giữ main_imu_verified=false. Không đổi wiring hoặc config.

Nguồn motor ngắt trong phiên đọc A2 theo xác nhận người dùng. Ngắt
công suất độc lập và hành vi MKE-M18 khi reset/mất I²C chưa được
nghiệm thu. Không chuyển sang motion hoặc kiểm thử PI với driver thật.

## Đối chiếu source IoT · 2026-12-05

Source IoT hiện đã đọc. App0 A2 có 10 marker khớp source IoT, phân loại
PROBABLE_SOURCE_MATCH ở lớp source, UNKNOWN_IMAGE exact. Firmware runtime
chưa có lần xác minh mới. ESP32-S3, layout, board flash và quyền đọc giữ
theo bằng chứng A2. Wiring thực tế, nguồn công suất và ngắt độc lập không
được xác minh lại. Hai sketch cùng dùng MPU 0x68 trên GPIO8/9 trong code;
không sử dụng MPU chưa xác minh làm IMU Robot.
[Bảng đối chiếu](ROBOT_IOT_SOURCE_ANALYSIS.md).

## Mục tiêu MPU Robot 0x69

Địa chỉ 0x69 được xác minh trong source, mock và binary 2.0.3. Dây AD0,
model vật lý, vị trí và trục MPU còn BLOCKED. Chưa thực hiện giao dịch
I²C thật hay đổi firmware ESP32. [Hardware Resource Map](HARDWARE_RESOURCE_MAP.md).

## Pha A offline · 2026-12-05T16:25+07:00

Trong phiên hiện tại, hai thiết bị USB hiện diện (`/dev/serial/by-id`):
ESP32 `5CF7072537` → ttyACM0, LiDAR `5B90000071` → ttyACM1; user thuộc
`dialout`; `fuser` không thấy tiến trình giữ cổng ESP32. Điều này khác
trạng thái Codex `libusb -99`, nhưng **cổng không được mở** vì người dùng
chưa duyệt đọc NVS. Không có giao dịch Serial, ROM, flash hay I²C nào.

Bước 0 xác nhận source 44/44 khớp inventory, binary 2.0.3 khớp manifest,
app0 backup khớp SHA256, không drift sau 16:01. Overlay ROS mặc định vẫn
dùng bridge cũ 15.218 B (mode 644) và thiếu `serial_protocol.py`; source
2.0.3 là 22.516 B + parser 7.623 B → runtime mặc định NOT READY, không chạy.
AD0/model/vị trí/trục hai MPU vẫn BLOCKED; `main_imu_verified=false`.
[Báo cáo Pha A](PHASE_A_OFFLINE_READINESS.md)

## NVS backup read-only · 2026-12-05T16:45+07:00

Đã mở đúng cổng ESP32 (by-id, lúc đọc → `ttyACM1`), nhận dạng lại chip
ESP32-S3 rev v0.2 MAC `90:70:69:f6:d6:50`, flash 16 MB. Đọc NVS
`0x9000 + 0x5000` hai lần (giống hệt), `verify_flash` OK, SHA256
`9b863da2…6486b`. app0 đọc lại vẫn `19baae5d…2b87` nên không có ghi
flash. Không mở LiDAR, không giao dịch I²C, không cấp công suất, không
ARM/V. AD0, model và hướng trục hai MPU vẫn BLOCKED.
[Chi tiết](FIRMWARE_READBACK_AND_RECOVERY.md) ·
[run.log](../../results/stage_03B1_hw_test/nvs.20261205_164546/run.log)
