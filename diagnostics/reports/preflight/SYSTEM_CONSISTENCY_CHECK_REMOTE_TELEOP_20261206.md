# Preflight · Giao diện lái từ xa · 2026-12-06

Dashboard Qt có tab Điều khiển. Entry point app.py mặc định chạy monitor_only. Parser hiện có MOTION_APPROVED_FIRMWARE rỗng. Source/overlay 2.0.8 và artifact 2.0.7 theo hồ sơ trước. Runtime gần nhất 2.0.7 báo FAULT/MOTOR_I2C, motion_supported=false. Phiên này không thấy cổng USB serial nên trạng thái hiện tại UNKNOWN. ACK STOP từng phục hồi trong một mẫu, chưa có xác minh mới về ngắt công suất độc lập, GPIO/I²C, thời gian ngừng cấp điện hoặc chạy chung Robot–IoT.

GO giám sát SLAM/RViz. Lái bằng motor NO-GO. Không thay code, firmware, wiring hay quyền điều khiển. Không có regression mới cho kiểm tra chỉ đọc.
