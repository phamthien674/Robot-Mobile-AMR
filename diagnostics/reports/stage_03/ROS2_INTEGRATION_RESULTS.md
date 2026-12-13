# Kết quả tích hợp ROS 2 — Nhiệm vụ 03

- **PASS offline:** ROS 2 Humble chọn overlay `/tmp/doan-stage02-ros.kG4Yop`
  sau khi source. Các executable điều khiển và capture đã so khớp source.
  28 regression test chạy lại PASS, gồm phiên mới, odometry và joint state
  qua rollover, loại dt sai và reset baseline. [Log](../../results/stage_03/stage_02_regression.log)
- **BLOCKED live:** DDS trả `getifaddrs: Operation not permitted` và lỗi
  tạo UDP socket. `/parameter_events` và `/rosout` không xác nhận graph
  robot. Chưa thử bàn phím điều khiển, RViz2 hoặc LiDAR trong lượt này.
  [Log môi trường](../../results/stage_03/environment.log)
- Cấu hình LiDAR, ROS scene, URDF và robot.yaml khớp manifest bảo toàn.
  Tần số scan 7,24 Hz/MaxGap 0,151 s là số liệu nghiệm thu đã có, chưa đo lại.

| Topic | Kiểu theo code | Dự kiến và bằng chứng live còn thiếu |
|---|---|---|
| `/cmd_vel` | `geometry_msgs/msg/Twist` | Bridge subscribe BEST_EFFORT; khi không bật nguồn ROS điều khiển có thể chưa có publisher. Không chủ động publish lệnh thử trong lượt này. |
| `/joint_states` | `sensor_msgs/msg/JointState` | Bridge phát với model động, joint `left_wheel_joint` và `right_wheel_joint` từ URDF. Caster chỉ là ước lượng. Đợi phép quay tay đối chiếu vật lý. |
| `/wheel/odometry` | `nav_msgs/msg/Odometry` | Phát khi calibration hợp lệ, timestamp ROS, dt từ tick. Cần xác nhận không nhảy khi reset/reconnect và không NaN/Inf. |
| `/imu/data_raw` | `sensor_msgs/msg/Imu` | Sensor Data QoS, nếu MCU có mẫu IMU. Frame `imu_link`; dữ liệu có thể chưa xác định nguồn. |
| `/imu/data` | `sensor_msgs/msg/Imu` | Madgwick, chỉ có khi nhận mẫu phù hợp. Trạng thái nguồn chính chưa xác minh. |
| `/odometry/filtered` | `nav_msgs/msg/Odometry` | EKF, mặc định wheel-only khi `main_imu_verified=false` hoặc gyro bias null. |
| `/tf`, `/tf_static` | `tf2_msgs/msg/TFMessage` | EKF sở hữu `odom → base_link`. State publisher phát TF model, TF bù yaw LiDAR tĩnh. Quyền phát trên graph thật chưa xác nhận. |
| `/scan` | `sensor_msgs/msg/LaserScan` | BEST_EFFORT, VOLATILE, frame `laser_scan_frame`. Không mở lại port LiDAR chỉ để kiểm QoS nếu driver đã có. |
| `/robot/safety_state`, `/robot/telemetry` | `std_msgs/msg/String` | Trạng thái firmware và telemetry v2. Chưa nhận từ thiết bị thật. |

## Lệnh xác minh sau checkpoint liên quan

Lệnh đọc graph không gửi chuyển động. Dùng khi nút điều khiển và graph đã
được mở trong phiên phần cứng được duyệt:

```bash
cd ~/DoAn_Robot
source /opt/ros/humble/setup.bash
source install/setup.bash
source "$(cat diagnostics/reports/stage_02/ros_build_path.txt)/install/local_setup.bash"
ros2 pkg prefix robot_bringup
ros2 node list --no-daemon
ros2 topic list --no-daemon -t
for topic in /cmd_vel /joint_states /wheel/odometry /imu/data_raw /imu/data \
             /odometry/filtered /tf /tf_static /scan /robot/safety_state; do
  ros2 topic info "$topic" --verbose
done
timeout 5 ros2 topic echo --once /joint_states
timeout 5 ros2 topic echo --once /wheel/odometry
timeout 5 ros2 run tf2_ros tf2_echo odom base_link
```

Trong bài đối chiếu model, chỉ dùng một launch chính, dừng preview để tránh
trùng robot publisher. Nếu driver LiDAR đã chạy từ hệ khác, không mở lại
cùng cổng. Xác minh endpoint phát TF thực tế, không dùng số lượng publisher
của topic `/tf` làm bằng chứng duy nhất cho quyền sở hữu một transform.
Khi nguồn công suất đã ngắt và được phép quay tay, ghi encoder/JointState
trước–sau riêng từng bánh, kiểm bên trái/phải và dấu hiển thị. So khớp timestamp
ROS giữa joint/odom/TF trên graph thật, kiểm nhận giá trị hữu hạn và mẫu đầu
phiên không tạo bước nhảy odometry. Không chạy SLAM hoặc Nav2.

## Cập nhật 03A

Chưa chạy ROS bridge làm chủ cổng ESP32. Handshake planned ở lớp USB với
probe chỉ HELLO/SYNC trước khi thử bridge. Chưa nhận telemetry hoặc graph
từ thiết bị thật trong lượt này.
