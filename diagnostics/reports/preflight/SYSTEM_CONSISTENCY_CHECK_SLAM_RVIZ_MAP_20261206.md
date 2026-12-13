# Preflight · Bản đồ SLAM trong RViz · 2026-12-06

- GO offline. Đối chiếu baseline, hồ sơ SLAM, Git gốc chưa có commit và sửa đổi sẵn trong repo LiDAR lồng. Sao lưu hai file GUI và SHA256 ở `diagnostics/backups/slam_rviz_map_20261206/`. Không đổi firmware, wiring, calibration, các tham số ROS hoặc source Robot–IoT. Source IoT ngoài repo có thể truy cập, hoạt động đồng thời UNKNOWN.
- Source Robot 2.0.8 theo báo cáo trước. Artifact lưu kho 2.0.7 đối chiếu SHA256 `1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569`. Quan sát runtime gần nhất qua telemetry 16:06 báo 2.0.7 và FAULT/MOTOR_I2C còn khóa. Phiên này không thấy thiết bị USB serial. GPIO/I²C và firmware runtime hiện tại chưa xác minh. ROS Humble và cấu hình RViz của overlay mặc định đã đọc. Overlay mặc định cần build lại trước khi chạy GUI mới.
- Log lần thử 16:11 ghi SLAM Toolbox khởi động và tải Ceres. Log RViz giám sát có lỗi extrapolation về quá khứ với scan trước đó. Chưa có bằng chứng SLAM đã xuất /map trong lần chạy đó.
- GUI giữ RViz giám sát trong lúc chờ. Khi nhận OccupancyGrid hợp lệ ở frame map, GUI chuyển RViz sang map, dùng cấu hình /map transient local. AMCL vẫn chuyển RViz sang map như trước.
- PASS_OFFLINE: 10 ca RViz, 6 ca SLAM/AMCL/Nav2, ca bản đồ đầu tiên tổng hợp, build overlay cách ly và đối chiếu hai file cài đặt. Log tại `diagnostics/results/slam_rviz_map_20261206/`. Chưa thử với scan thật, không mở cổng hay khởi động robot.
- Mapping đẩy tay phụ thuộc ngắt nguồn công suất và dữ liệu scan/odometry/TF. Chuyển động tự hành NO-GO.
