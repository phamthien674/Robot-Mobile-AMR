# Preflight SLAM–AMCL–Nav2 · 2026-12-06

- Source Robot và parser ROS: 2.0.8, protocol 2. Artifact 2.0.8 khớp SHA-256 `464e68fd0e2f714856e549979be22ef49c6c7a7f0636fcfb2d951e4c89bd88f5`. Hồ sơ build dùng ESP32-S3, Arduino Core 2.0.17. Bản cuối có bằng chứng chạy trên board là 2.0.7 trên giá. Runtime hiện tại UNKNOWN.
- Overlay mặc định chứa parser 2.0.5 và đang bị giữ khóa. Build tách riêng trong thư mục bằng chứng. Launch SLAM, tham số AMCL và Nav2: 6/6 PASS_OFFLINE.
- Không thấy thiết bị serial USB. Chưa xác minh wiring, ngắt công suất, hai MPU, tần số lấy mẫu và timing phần cứng. Source dùng GPIO8/9 ở 100 kHz, MKE-M18 0x40, IMU Robot 0x69. EKF giám sát dùng encoder. Encoder phải còn nhiễu theo hồ sơ.
- Source IoT đọc được ở đường dẫn đã đăng ký. Hồ sơ gần nhất ghi board dành cho Robot. Hoạt động đồng thời và ảnh hưởng timing hai chiều UNKNOWN. Không thay firmware, wiring, tham số hay chức năng IoT.
- Git gốc chưa có commit. Repo LiDAR lồng có sửa đổi sẵn ở node driver. Không sửa mã điều khiển.
- GO cho kiểm thử offline. Mapping đẩy tay phụ thuộc xác nhận ngắt nguồn motor, đúng cổng ESP32 rảnh và dữ liệu LiDAR/odometry hợp lệ. Flash cần duyệt riêng. Chuyển động NO-GO theo Checkpoint B do thiếu ngắt công suất độc lập và bằng chứng thời gian ngừng cấp điện của driver.

[Bằng chứng](../../results/slam_amcl_readiness_20261206/)
