# Launcher giám sát một lệnh

## Bước 0

Manifest 2.0.3 khớp trước sửa; các thay đổi có sẵn của repo LiDAR được giữ.
App0 đã ghi và verify bằng esptool ở phiên người dùng trước. Probe do người
dùng cung cấp xác nhận 2.0.3/v2, 177 mẫu DISARMED và 177 mẫu imu:null.
Launch trước có 526 lượt báo nhận 416 điểm LiDAR từ SDK; chưa xác minh
topic /scan bằng DDS trong phiên agent. USB không xuất hiện trong phiên
agent. [Preflight](../../results/monitor_launcher.YTQwh5/preflight.log) ·
[Flash log](../../results/stage_03B1_hw_test/flash_2_0_3.cESD6C/status.log).

## Kết quả triển khai

- `app.py` chạy từ source sẽ mở launch giám sát. Node GUI do launch mở
  dùng `--dashboard-only` và vẫn nhận tham số ROS, tránh đệ quy.
- `monitor_launcher.py` dùng overlay `~/.cache/doan_robot/monitor`. Dùng
  `python3 app.py --build-monitor` để build lại khi source đổi. Kiểm chữ
  ký source, prefix cài đặt, Python GUI và serial by-id. Giữ overlay mặc
  định của workspace và cách ly ba executable legacy trong overlay mới.
- Khóa một phiên launcher. Khi dashboard giám sát thoát, ROS launch dừng
  node của phiên đó. Khi có cảm biến thiếu mẫu, dashboard tiếp tục hiển thị
  chẩn đoán. Bridge và GUI chặn ARM/V; GUI khóa SLAM, AMCL và Nav2. EKF
  dùng encoder. Dừng và ESTOP vẫn khả dụng.
- Firmware 2.0.3, thiết lập MPU, driver LiDAR, TF và calibration giữ nguyên.
  Nhãn IMU báo thiếu mẫu hợp lệ vì firmware hiện chỉ trả null khi không
  thể cung cấp mẫu. Kết luận về AD0, WHO_AM_I và nguồn logic cần kiểm tra
  trên module thật theo [Hardware Resource Map](HARDWARE_RESOURCE_MAP.md).

## Bằng chứng và trạng thái

| Phép kiểm | Kết quả |
| --- | --- |
| Launcher, khóa phiên, tham số ROS, sự kiện đóng dashboard | 6/6 PASS_OFFLINE |
| Bridge regression, tương thích, gate IMU/EKF | 28/28 + 3/3 + 3/3 PASS_OFFLINE |
| PyQt6 offscreen, dashboard giám sát và hồi quy dashboard cũ | PASS_OFFLINE |
| Colcon overlay riêng và kiểm executable/parser/launch args | PASS_OFFLINE |
| Dashboard, RViz, /scan và MPU trên phần cứng ở lần sửa này | BLOCKED, thiếu USB/DDS trong phiên agent |

Các ca hồi quy hành vi ARM được chạy với mock phê duyệt, không thay
allowlist thật. Các phép thử deadline trước đây vẫn có 13/27 ca STOP
trễ. Checkpoint B tiếp tục NO-GO.

Để chạy với USB đã attach, giữ nguồn công suất động cơ ngắt và đóng
launch cũ trước, rồi dùng `cd ~/DoAn_Robot && python3 app.py`. Chỉ xác nhận
LiDAR ROS sau khi có mẫu mới của `/scan` với `laser_scan_frame` và TF trong
RViz hợp lệ. Ghi rõ trạng thái chẩn đoán nếu mất LiDAR hoặc IMU.
[Log offline](../../results/monitor_launcher.YTQwh5/).
