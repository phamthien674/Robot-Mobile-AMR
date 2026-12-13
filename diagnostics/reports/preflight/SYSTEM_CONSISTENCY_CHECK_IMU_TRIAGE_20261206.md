# Chẩn đoán MPU Robot · 2026-12-06

Bằng chứng hiện có là launch log 15:51 đã đối chiếu SHA256 trong báo cáo MONITOR_IMU_NULL. Phiên này không thấy serial USB. Source và overlay 2.0.8 theo kiểm tra trước. Firmware runtime hiện tại UNKNOWN. Không thay source hay artifact.

Source tại GPIO8/9, 100 kHz, đọc MPU 0x69 khi đủ điều kiện an toàn. imu=null có thể do STOP chưa được ACK, đọc WHO_AM_I không thành công, ID ngoài 0x68/0x70, cấu hình bị NACK, hoặc đọc mẫu 14 byte không đủ. Telemetry mới qua ROS cần đối chiếu firmware, state, reason, motor_i2c và motor_ack_pwm. ACK tại 0x40 không xác minh thiết bị 0x69.

GPIO, điện áp, AD0, NCS, danh tính và luồng đo thực tế UNKNOWN. Hồ sơ Robot–IoT không có bằng chứng chạy đồng thời mới. Không mở cổng, reset, flash, đổi dây hoặc chạy thử động cơ. GO phân tích offline. Kiểm tra phần cứng bị chặn đến khi có thiết bị và xác nhận nguồn công suất ngắt. Chuyển động NO-GO. Không có regression mới do chẩn đoán chỉ đọc.
