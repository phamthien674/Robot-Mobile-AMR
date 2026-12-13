# Nhiệm vụ 01 — Audit hệ thống điều khiển 2WD

## Phạm vi và môi trường thực tế

Workspace `~/DoAn_Robot` chạy Ubuntu **22.04.5 LTS**, kernel
`6.18.58.1-microsoft-standard-WSL2`, ROS 2 Humble, Python 3.10.12. Có Arduino
ESP32 core 2.0.17 trong thư mục người dùng và môi trường PyQt6 import được
`PyQt6`, `rclpy`, `serial`. Kiểu máy triển khai Ubuntu Native chưa được kiểm tra
trong phiên này. Không chạy launch điều khiển, không mở serial thật, không flash.
Bằng chứng kiểm kê nằm trong [environment.log](environment.log).

Workspace gốc không phải repo Git. Repo lồng `src/hclidar_driver_ros2` có sẵn
thay đổi chưa commit ở `src/hclidar_driver_ros2_node.cpp`; không sửa hoặc khôi
phục file đó. So sánh byte các file đã cài với nguồn phát hiện
`config/robot_preview_3d.rviz` có layout đã lưu khác với source. Giữ cả hai.
Các script điều khiển, module GUI, launch và cấu hình còn lại đã kiểm tra khớp
bản cài. Phép so sánh này chỉ áp dụng cho file đã kiểm tra, không xác định
binary đang nạp trên ESP32 hoặc binary C++ tương đương với nguồn.

## Luồng điều khiển và dữ liệu

```text
app.py / PyQt6 ── /robot/command ─┐
ROS velocity source ── /cmd_vel ─┼─ robot_usb ── USB/UART ── ESP32-S3
GUI navigation permission ──────┘                         ├─ I²C MKE-M18 → 2 motors
                                                         ├─ GPIO encoder A/B → counts
                                                         └─ I²C MPU 0x68 → accel + gyro

ESP32 JSON → robot_usb → /robot/telemetry → GUI, measure_gyro
                       ├─ /joint_states → robot_state_publisher → /tf
                       ├─ /wheel/odometry → EKF → /odometry/filtered, odom → base_link
                       └─ /imu/data_raw → Madgwick → /imu/data → GUI

Camsense X2 → hclidar_driver_ros2_node → /scan → RViz
URDF → robot_state_publisher → /tf_static
laser_frame → laser_scan_frame (yaw π tại cùng vị trí) → /tf_static
```

- [app.py:13](../../../app.py#L13) tạo node `robot_panel`; QTimer xử lý
  telemetry, cập nhật GUI và gửi lại lệnh tay. Các nguồn ROS gửi lệnh vào
  [usb_bridge:72](../../../src/robot_bringup/scripts/usb_bridge#L72).
  Tiến tay `f` được chuyển thành `F` (PWM 255). Lùi và xoay đi qua PI nếu
  cấu hình hợp lệ. Firmware đọc encoder và tính PI cục bộ. Bench và GUI Tk
  cũ có thể dùng serial trực tiếp, ngoài phân quyền của bridge.
- [usb_bridge:226](../../../src/robot_bringup/scripts/usb_bridge#L226) phát
  telemetry và IMU. Encoder sang góc bánh/joint state ở dòng 259 và odometry
  ở dòng 287. Caster trong mô hình là ước lượng từ hai bánh, không có encoder riêng.
- [robot.launch.py:123](../../../src/robot_bringup/launch/robot.launch.py#L123)
  khởi động bridge, GUI, Madgwick và driver LiDAR. Dòng 147 bật URDF và marker,
  dòng 167 bật EKF khi đủ hình học/mã hóa. Với `gyro_bias: null`, cấu hình
  mặc định dùng wheel odometry trong EKF; Madgwick vẫn phát `/imu/data` cho GUI.
  Madgwick tắt phát TF. Bridge chỉ phát Odometry, EKF sở hữu `odom → base_link`.
- [robot_preview.launch.py:25](../../../src/robot_bringup/launch/robot_preview.launch.py#L25)
  cố định joint trong bản URDF truyền cho publisher khi xem trước. Đây là hành vi
  có chủ đích. Không có bridge/điều khiển trong preview. Driver LiDAR chỉ chạy
  khi có `lidar_port`. [robot_lidar.launch.py:8](../../../src/robot_bringup/launch/robot_lidar.launch.py#L8)
  cung cấp phép bù hướng đã có. `scan_filter` có mã và đã cài nhưng launch chính
  không khởi động nó. Đường scan hiện tại vẫn là `/scan`.

### Package và executable

| Package | Vai trò và executable |
|---|---|
| `robot_bringup` | `usb_bridge`, `app.py`, `robot_control.py`, `scan_filter`, `tf_markers`, `measure_gyro`, `bench_wheels`, `tune_speed` đã được ROS Index liệt kê. `ros_panel.py` và các module GUI khác là file hỗ trợ hoặc đường chạy cũ. |
| `hclidar_driver_ros2` | `hclidar_driver_ros2_node` đọc Camsense; package được tìm thấy trong bản cài workspace. |
| `lidar_viewer` | Launch và cấu hình RViz; sử dụng executable `rviz2` từ hệ thống. |

Nguồn cài đặt là `src/robot_bringup/CMakeLists.txt:4–14`; dependency trong
`package.xml:8–35`. Prefix của EKF, Madgwick, tf2_ros, RViz, state publisher,
SLAM Toolbox và Nav2 đã phân giải được. PyQt6 là dependency của `app.py:6`,
hiện được cài qua venv bên ngoài manifest. Cần ghi rõ runtime GUI khi chuyển
sang Ubuntu Native. Không thấy đường dữ liệu điều khiển Wi-Fi/MQTT trong mã
vận hành. Trình sửa bản đồ có HTTP cục bộ, không phải transport điều khiển.

### Topic và service kiểm kê từ mã nguồn

| Interface | Type | Producer → consumer và điều kiện |
|---|---|---|
| `/robot/command` | `std_msgs/msg/String` | GUI → bridge; BEST_EFFORT depth 1 ở bridge. |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Nguồn vận tốc ROS → bridge; BEST_EFFORT depth 1, kiểm tra lease theo launch và ưu tiên tay. |
| `/robot/navigation_enabled` | `std_msgs/msg/Bool` | GUI → bridge; heartbeat khoảng 100 ms, hạn 250 ms, không nhận diện người phát. |
| `/robot/telemetry` | `std_msgs/msg/String` | Bridge → GUI/measure_gyro, JSON đã bổ sung metadata hiệu chuẩn, SensorDataQoS. |
| `/joint_states` | `sensor_msgs/msg/JointState` | Bridge → state publisher, khi bật model động. |
| `/wheel/odometry` | `nav_msgs/msg/Odometry` | Bridge → EKF/GUI, có track và hiệu chuẩn hợp lệ, `odom/base_link`. |
| `/imu/data_raw` | `sensor_msgs/msg/Imu` | Bridge → Madgwick, tùy profile có thể vào EKF sau hiệu chuẩn; SensorDataQoS, `imu_link`. |
| `/imu/data` | `sensor_msgs/msg/Imu` | Madgwick → GUI và EKF baseline khi đủ điều kiện. |
| `/odometry/filtered` | `nav_msgs/msg/Odometry` | EKF → GUI/RViz/định vị. |
| `/scan` | `sensor_msgs/msg/LaserScan` | Driver → RViz/GUI và tầng bản đồ; BEST_EFFORT, VOLATILE, `laser_scan_frame` với launch hiện tại. |
| `/tf`, `/tf_static` | `tf2_msgs/msg/TFMessage` | EKF và state publisher phát biến đổi động; publisher cố định và state publisher phát phần tĩnh. |
| `/robot/tf_markers` | `visualization_msgs/msg/MarkerArray` | `tf_markers` → RViz, chỉ hiển thị TF. |
| `/scan/filtered` | `sensor_msgs/msg/LaserScan` | `scan_kalman` nếu chạy riêng; chưa đưa vào launch chính. |
| `/map`, `/plan`, `/amcl_pose` | `OccupancyGrid`, `Path`, `PoseWithCovarianceStamped` | GUI đọc khi các module tương ứng hoạt động. |
| `/request_nomotion_update` | `std_srvs/srv/Empty` | GUI gọi khi AMCL sẵn sàng, `gui/navigation_panel.py:34,183–187`. Bridge không mở service điều khiển động cơ. |

## Trạng thái tính năng

| Tính năng | Trạng thái | Bằng chứng và giới hạn |
|---|---|---|
| JSON/UART, chia dòng và reconnect | IMPLEMENTED, STATIC_VERIFIED, UNIT_TESTED | Mock parser, serial và mất kết nối. Bốn hành vi lỗi được lưu trong log. |
| Điều khiển motor/PI và watchdog firmware | IMPLEMENTED, STATIC_VERIFIED | `robot_drive.ino:78–122,141–175,223–256`. Nguồn sketch không xác định binary đang nạp. |
| Encoder, odometry và joint state | IMPLEMENTED, STATIC_VERIFIED, UNIT_TESTED | Wrap/dt trong Python, kiểm tra unit trên mẫu tổng hợp và xác nhận cấu hình. |
| IMU chính, đổi đơn vị và Madgwick | IMPLEMENTED, STATIC_VERIFIED, UNIT_TESTED | Test đổi đơn vị và frame trong bridge. Địa chỉ vật lý và bias MPU chính BLOCKED. |
| EKF và TF | IMPLEMENTED, STATIC_VERIFIED | Đã parse hai URDF; EKF/TF runtime BLOCKED trong phiên này. |
| GUI PyQt6 và đường Tk cũ | IMPLEMENTED, STATIC_VERIFIED | Import thành công; luồng hiển thị và hành vi giao diện thật BLOCKED. |
| Lease và stop phần mềm | IMPLEMENTED, STATIC_VERIFIED, UNIT_TESTED | Mock xác nhận hạn lệnh, hạn telemetry, thu hồi lease. Không có xác minh an toàn phần cứng. |
| LiDAR | HARDWARE_VERIFIED theo số liệu nghiệm thu do người dùng cung cấp | 599,3 s, 4.338 bản tin, 7,24 Hz, MaxGap 0,151 s, 0 GAP. Chưa chạy lại bài đo ở Nhiệm vụ 01. |
| Wi-Fi điều khiển, tách nguồn MPU IoT trong ROS, stop giữ trạng thái, phát hiện stall | MISSING trong đường vận hành đã đọc | Chưa xác định hệ dây/firmware của MPU IoT hoặc công tắc an toàn ngoài mã. |
| Định danh firmware trên ESP32, graph ROS thật, thử motor | BLOCKED | Thiếu quyền truy cập USB/DDS trong phiên này và nằm ngoài kiểm thử chuyển động được phép. |

## Vấn đề tích hợp

- Giao thức nhận telemetry được kiểm tra lặp ở `usb_bridge:213`,
  `gui/robot_control.py:13`, `bench_wheels:20`, `tune_speed:17`; phép tính
  encoder wrap lặp ở bridge, `gui/wheel_speed.py:37` và `gui/trip_distance.py:29`.
  Các công cụ kiểm thử trực tiếp có hành vi và mức kiểm tra khác bridge.
- `bench_wheels:154–164,193–196` mô tả lựa chọn thời lượng cho phép 0–10 s
  phía host, nhưng firmware yêu cầu tối thiểu 100 ms tại `robot_drive.ino:186–190`.
  Đây là bất đồng validation, không phải lỗi LiDAR.
- `robot.launch.py:75–94` kiểm tra tham số khi dùng launch; chạy executable
  trực tiếp có thể bỏ qua phần xác thực và mặc định yêu cầu lease là false ở bridge.
- Các con số bench trong README là bằng chứng lịch sử. Không tự đổi từng
  CPR, đường kính, track, dấu hoặc gain. Xem [báo cáo giao thức](ESP32_PROTOCOL_REVIEW.md)
  và [báo cáo an toàn](SAFETY_REVIEW.md) để biết việc cần xác nhận trước khi chạy.
