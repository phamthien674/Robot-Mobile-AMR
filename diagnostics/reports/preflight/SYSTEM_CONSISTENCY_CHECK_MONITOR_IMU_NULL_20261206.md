# Preflight giám sát · 2026-12-06 15:51 +07

- Overlay giám sát build PASS theo terminal. Parser tại overlay hiện khai báo Robot 2.0.8 và danh sách firmware được phép chuyển động rỗng. Source và artifact 2.0.8 theo báo cáo SLAM trước. Firmware runtime UNKNOWN.
- Bridge nhận telemetry chứa `imu=null` trong suốt lần chạy được báo cáo. Madgwick chờ dữ liệu raw. Các tiến trình dừng sạch sau khi tiến trình GUI kết thúc. Chưa xác minh mẫu /scan, odometry encoder, EKF hoặc TF trên xe.
- Source định địa chỉ MPU Robot 0x69. Wiring, nguồn, ACK I²C, danh tính và hướng MPU UNKNOWN. EKF giám sát dùng wheel odometry. Phiên kiểm tra hiện tại không thấy thiết bị serial USB. Không mở cổng, không reset, không flash.
- Không thay firmware, ROS, GPIO, calibration hay mã IoT. Source IoT tại đường dẫn đăng ký có thể truy cập. Chạy đồng thời UNKNOWN. Sửa đổi sẵn trong repo LiDAR lồng được giữ nguyên.
- Bằng chứng: `~/.ros/log/2026-12-06-15-51-23-265056-nhom3thangloz-35902/launch.log`, SHA256 `acafe4ac3f2a4fb186aa55ca97bf7e993b4600dd81dd4690c33bdde0974b56fb`.
- GO phân tích log. SLAM đẩy tay chờ xác nhận ngắt công suất và scan/odometry/TF hợp lệ. Tự hành NO-GO theo Checkpoint B. Không có regression mới do chẩn đoán chỉ đọc.
