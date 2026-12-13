# Theo dõi IMU và FAULT · 2026-12-06 16:04 +07

Người dùng báo IMU đã có tín hiệu. Terminal mới xác nhận cùng session 3489535637, runtime tự khai báo 2.0.7, FAULT/MOTOR_I2C, motion_supported=false. Chưa có mẫu telemetry tương ứng để xác nhận ACK hiện tại hoặc IMU raw trong cùng phiên. Source lưu kho cho phép đọc IMU nếu các giao dịch STOP đã thành công dù state còn FAULT.

Source/overlay 2.0.8 và artifact lưu kho 2.0.7 theo báo cáo trước. Không thấy USB serial trong phiên agent. GPIO/ACK và hiệu chuẩn vật lý chưa xác minh. Không có bằng chứng chạy đồng thời Robot–IoT mới. Không đổi source, firmware, ROS hoặc wiring. GO đọc telemetry. Chuyển động NO-GO.
