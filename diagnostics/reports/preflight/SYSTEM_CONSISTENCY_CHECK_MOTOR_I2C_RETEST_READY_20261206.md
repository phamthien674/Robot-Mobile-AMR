# Preflight · Thử lại MOTOR_I2C · 2026-12-06

Kiểm tra WSL host chỉ đọc: ESP32 5CF7072537 -> ttyACM0, LiDAR 5B90000071 -> ttyACM1. Python3 PID 39047 đang giữ ttyACM0. Không mở hoặc reset cổng. Nguồn công suất đã được người dùng xác nhận ở phiên trước, cần xác nhận điều kiện hiện tại trước reset. Runtime gần nhất 2.0.7 qua ROS, source/overlay 2.0.8 và artifact theo hồ sơ trước. Không có readback, đo wiring, GPIO/I²C hoặc dữ liệu Robot–IoT đồng thời mới. Không đổi code, cấu hình, firmware hoặc trạng thái.

GO kiểm tra port chỉ đọc. Thử lại boot kiểm I²C chờ xác nhận cổng rảnh, nguồn công suất ngắt và đồng ý khởi động lại ESP32. Chuyển động NO-GO.
