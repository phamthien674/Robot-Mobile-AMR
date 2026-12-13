# IMU · Telemetry FAULT · 2026-12-06 16:00 +07

Terminal người dùng nhận /robot/safety_state: connected=true, firmware doan-drive-2.0.7, motion_supported=false, state=FAULT, session 3489535637. reason bị cắt do hiển thị CLI. /robot/telemetry chưa có mẫu trong đầu ra. Cảnh báo Fast DDS SHM xuất hiện nhưng lần đọc safety_state vẫn nhận dữ liệu.

Source và overlay monitor 2.0.8 theo báo cáo trước. Runtime tự khai báo 2.0.7. Artifact lưu kho 2.0.7 SHA256 1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569 theo manifest. Chưa có readback hoặc phép đo tại thời điểm này. Phiên agent không thấy serial USB. GPIO, bus và danh tính MPU thực tế UNKNOWN. Không có bằng chứng mới về chạy chung Robot–IoT.

GO đọc topic và phân tích offline. Chờ reason đầy đủ và mẫu telemetry. Không đổi code, cấu hình, wiring hoặc firmware. Chuyển động NO-GO.
