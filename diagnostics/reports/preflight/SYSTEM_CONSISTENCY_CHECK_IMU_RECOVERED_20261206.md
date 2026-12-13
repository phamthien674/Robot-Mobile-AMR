# Giám sát IMU · 2026-12-06 16:06 +07

Terminal người dùng, boot 3076170555, session 3489535637, seq 15650. Firmware tự khai báo 2.0.7 trong cùng phiên. IMU [0.0295,-0.0085,1.0027,-0.626,2.191,0.122], motor_i2c [0,0], motor_ack_pwm [0,0], FAULT/MOTOR_I2C còn khóa. Mẫu xác nhận đường đọc IMU và ACK STOP đã phục hồi tại thời điểm quan sát. Chưa xác minh độ ổn định, thời gian ngừng cấp điện, nguyên nhân lỗi cũ hoặc hiệu chuẩn. main_imu_verified=false.

Source/overlay 2.0.8 và artifact 2.0.7 theo hồ sơ trước. Không có readback mới, không thấy serial trong phiên agent. Không có thay đổi GPIO, firmware, ROS hoặc Robot–IoT. GPIO/nguồn thực tế và chạy đồng thời chưa kiểm mới. Dashboard chỉ yêu cầu scan, wheel odometry, filtered odometry và TF mới để bật SLAM. Mapping đẩy tay chờ xác nhận ngắt công suất và kiểm dữ liệu. Giữ FAULT. Chuyển động tự hành NO-GO.
