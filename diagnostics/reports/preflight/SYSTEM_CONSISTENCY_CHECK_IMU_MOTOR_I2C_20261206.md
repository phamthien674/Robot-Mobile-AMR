# Preflight IMU và MOTOR_I2C · 2026-12-06 16:01 +07

Bằng chứng: terminal người dùng, boot 3076170555, session 3489535637, seq 6757. Runtime tự khai báo Robot 2.0.7. Source và overlay hiện tại 2.0.8 theo kiểm tra trước. Artifact lưu kho 2.0.7 theo manifest, chưa có readback mới.

P0: FAULT/MOTOR_I2C, pwm [0,0], motor_ack_pwm [null,null], motor_i2c [2,2]. Source lưu kho ánh xạ 2 sang ESP_FAIL. STOP chỉ được xác nhận khi cả hai giao dịch tới MKE-M18 0x40 thành công. Khi chưa xác nhận STOP, firmware bỏ đọc MPU ở 0x69. imu=null chưa xác định tình trạng của MPU. Fast DDS vẫn chuyển được hai mẫu dù cảnh báo SHM.

Phiên agent không thấy USB serial. Nguồn logic driver, GND, GPIO8/9, SDA/SCL, ACK 0x40/0x69 và tình trạng bus thật UNKNOWN. Không có bằng chứng mới về chạy đồng thời Robot–IoT. Không đổi nguồn, dây, firmware, ROS hoặc calibration. GO chẩn đoán đọc. Chờ xác nhận ngắt công suất để kiểm tra phần cứng. Chuyển động NO-GO.
