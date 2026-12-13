# Kiểm kê phần cứng — Nhiệm vụ 03

**Trạng thái hiện tại: dừng trước Checkpoint A.** Chưa mở serial, reset,
đọc flash trên thiết bị hoặc gửi lệnh điều khiển. [Log kiểm kê](../../results/stage_03/environment.log)

| Hạng mục | Giá trị đã biết | Trạng thái phiên này |
|---|---|---|
| Mini PC | Ubuntu 22.04.5 LTS trên WSL2, kernel `6.18.58.1-microsoft-standard-WSL2`, Python 3.10.12, ROS 2 Humble | PASS kiểm tra hệ thống. Ubuntu Native chưa được kiểm tra. |
| Workspace/overlay | `~/DoAn_Robot/install` là bản cài nền. Sau khi source `/tmp/doan-stage02-ros.kG4Yop/install/local_setup.bash`, ROS phân giải executable v2 trong overlay đó. | PASS. `usb_bridge`, `bench_wheels` và `tune_speed` đã so khớp byte với source. Overlay tạm có thể cần build lại nếu /tmp bị dọn. |
| ESP32-S3 | Theo lần kết nối đã biết là COM4, USB serial ID `5CF7072537`. Không khóa vào một số thứ tự tty. | BLOCKED kiểm tra cổng, quyền và tiến trình giữ cổng. |
| LiDAR Camsense X2 | Theo lần kết nối đã biết là COM3, USB serial ID `5B90000071`. | Không mở hoặc reset. Nghiệm thu LiDAR trước đây không phải phép đo trong lượt này. |
| Firmware v2 | `firmware/robot_drive/robot_drive.ino`, mã công bố `doan-drive-2.0`, giao thức 2, UART 115200. | PASS build và kiểm ảnh. Phiên bản **đang nạp trên MCU** chưa xác minh. |
| Board/toolchain | FQBN **esp32:esp32:esp32s3**, ESP32 Arduino core 2.0.17, CLI 1.6.0, thư viện Wire 2.0.0 và API ESP-IDF `esp_system.h`. | PASS offline. Chi tiết FQBN và artifact trong [FIRMWARE_DEPLOYMENT.md](FIRMWARE_DEPLOYMENT.md). |
| MKE-M18 và động cơ | Sketch gửi I²C `0x40`, SDA GPIO 8, SCL GPIO 9, 100 kHz; hai GA25-370 280 RPM và hai encoder. | BLOCKED kiểm ACK, wiring và phản ứng thực. |
| MPU chính và MPU phụ | Sketch đọc `0x68`. MPU phụ nối AD0 GND theo mô tả người dùng. Nếu cả hai là MPU6050 và cùng bus ở `0x68`, ID địa chỉ đơn lẻ không xác định được nguồn. | BLOCKED xác minh sơ đồ thực tế và từng cảm biến. Giữ `main_imu_verified:=false`, không fusion IMU vào EKF. |

## Kiểm tra tại terminal Ubuntu thật trước Checkpoint A

Các lệnh sau chỉ kiểm kê và không mở serial:

```bash
lsusb
ls -l /dev/serial/by-id/ /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
id -nG
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
if test -c "$esp"; then
  tty=$(readlink -f "$esp")
  stat -c '%A %U:%G %n' "$tty"
  test -r "$tty" && test -w "$tty" && echo 'ESP32 readable/writable'
  fuser -v "$tty"
  lsof "$tty"
fi
```

Xác nhận cổng theo ID USB và dây vật lý. Đóng Serial Monitor, bridge và các
chương trình đang giữ cổng ESP32 bằng thao tác bình thường. Không chạy
`fuser -k`. Hai thiết bị đều có thể hiện là CH343, nên tên chip USB không
đủ để chọn cổng. Trong sandbox, `lsusb` lỗi libusb -99, không thấy
`/dev/serial/by-id` và DDS không mở socket. Kết quả đó chưa xác nhận thiết
bị mất kết nối trên Windows.

## Xác minh MPU/I²C sau Checkpoint A

Đối chiếu dây SDA/SCL, nguồn logic và AD0 cho từng module khi ngắt công
suất. Chỉ đọc tín hiệu từ từng module cô lập hoặc dùng trace thụ động trên
bus khi phép thử đã được duyệt. Chưa quét toàn bus. Nếu xác nhận hai
MPU trùng địa chỉ trên cùng bus, hai phương án cần người dùng duyệt là
tách thiết bị sang bus riêng hoặc đổi AD0 trên module hỗ trợ. Chưa đổi
GPIO/địa chỉ. Một gói IMU hợp lệ chỉ chứng minh có dữ liệu từ `0x68`,
chưa chứng minh đó là MPU chính.

## Kiểm tra lại 03A

Không thấy cổng ESP32 hoặc LiDAR trong sandbox. ID USB đã biết chỉ là ứng
viên từ lịch sử, chưa đối chiếu thiết bị thật cho lượt này. Chip, flash size,
partition table, slot, Secure Boot và Flash Encryption của board đều
**BLOCKED**. esptool 4.5.1 và checksum artifact đã xác minh offline.
[Log môi trường 03A](../../results/stage_03/checkpoint_03a_environment.log)

## 03A — Kiểm kê người dùng gửi từ terminal thật

ESP32 ID 5CF7072537 hiện trỏ tới /dev/ttyACM1, LiDAR ID 5B90000071 tới /dev/ttyACM0. Cổng ESP32 có quyền crw-rw---- root:dialout. fuser không in tiến trình trong lần kiểm kê. Chưa xác minh tài khoản có quyền đọc/ghi, chưa nhận xác nhận ngắt nguồn motor hay cho phép mở/reset ESP32. [Bằng chứng](../../results/stage_03/user_usb_inventory_03a.6z8YBd)

## Cập nhật sau khi đọc ROM

Thiết bị USB ID `5CF7072537` đã được esptool xác nhận là ESP32-S3 rev v0.2
trên máy thật. Flags bảo mật và Flash_Crypt_Cnt đều bằng 0. Dung lượng flash,
bảng phân vùng và slot ứng dụng hiện hành chưa xác minh.
[Log ROM](../../results/stage_03/rom_03a.hpX8WZ/security.log)

Flash board đã đo: 16 MB quad SPI. Bảng phân vùng thật nằm trong 4 MB đầu
và khớp bản build; hai slot OTA ứng dụng đều 1280 KiB. Chờ đọc otadata hoặc
boot log để xác nhận slot khởi động. [Flash ID](../../results/stage_03/rom_03a.hpX8WZ/flash_id.log)

## 03A — Thiết bị sau khi ghi app0

ESP32-S3 rev v0.2 trên USB ID `5CF7072537` được xác nhận qua esptool
4.5.1. Flash vật lý 16 MB, ảnh dùng DIO/80 MHz/4 MB và nằm tại
`0x10000`. Ghi và đọc kiểm tra digest ảnh `doan-drive-2.0` đã đạt.
Phiên bản firmware đang chạy và protocol v2 chờ xác minh qua HELLO/SYNC.
IMU chính, IMU phụ và ACK MKE-M18 vẫn chưa được xác minh trên robot.
[Log thiết bị](../../results/stage_03/upload_03a.zUu9NE/preflight_flash_id.log) ·
[Verify app0](../../results/stage_03/upload_03a.zUu9NE/verify_app0.log)

### Xác minh lúc chạy

HELLO trên ESP32 thật xác nhận `doan-drive-2.0` / v2 với boot
`3639627258` và session `345376492`. Dữ liệu IMU có ở toàn bộ 1.980
mẫu hợp lệ, nhưng nhận diện MPU chính/phụ và ACK driver motor vẫn
chưa xác minh. Hai bộ đếm đứng ở 0 trong phép thử đứng yên.
[Capture](../../results/stage_03/telemetry_03a.ZUAocX/probe.jsonl)
