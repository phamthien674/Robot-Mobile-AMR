# Preflight kiểm tra trực tiếp MPU · 2026-12-06

Bằng chứng gần nhất: Robot tự khai báo firmware 2.0.7, FAULT/MOTOR_I2C, imu=null. Source vận hành và overlay giám sát 2.0.8 theo báo cáo trước. Người dùng báo đã kiểm tra dây. Không thấy cổng USB serial trong phiên agent. Chưa có đo ACK, WHO_AM_I hoặc điện áp mới. Hồ sơ cũ có phản hồi WHO_AM_I=0x70 tại 0x69. Không có bằng chứng chạy đồng thời Robot–IoT mới.

Sketch robot_io_check dò 0x40 và 0x69, đọc WHO_AM_I, không phát lệnh motor. Sketch hiện tại dừng kiểm tra sâu khi ID khác 0x68, bao gồm MPU6500 0x70. Kiểm tra trực tiếp ưu tiên adapter hoặc ESP32 dự phòng. Mở cổng Robot và nạp fixture cần xác nhận riêng. Không đổi source, wiring, firmware, ROS hoặc calibration. GO phân tích offline, kiểm tra phần cứng chờ điều kiện, chuyển động NO-GO.
