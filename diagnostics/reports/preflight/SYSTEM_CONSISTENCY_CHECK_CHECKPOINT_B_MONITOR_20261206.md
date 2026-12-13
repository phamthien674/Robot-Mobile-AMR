# Checkpoint B · Giám sát với công suất ngắt · 2026-12-06 16:48 +07

Người dùng xác nhận đã rút nguồn công suất. WSL host xác nhận ESP32 5CF7072537 ttyACM0 và LiDAR 5B90000071 ttyACM1. Chỉ xem symlink và đọc topic ROS qua bridge đang chạy. Không mở serial, reset, flash, xóa FAULT, ARM hoặc thử chuyển động.

ROS safety_state xác nhận runtime tự khai báo doan-drive-2.0.7, protocol telemetry 2, session 1966879941, FAULT/MOTOR_I2C, motion_supported=false. Source và parser overlay 2.0.8, artifact 2.0.7/2.0.8 theo lần rà soát trước. Chưa có readback mới. Hai MPU, wiring, nguồn logic và hoạt động đồng thời Robot–IoT không kiểm mới. IMU Robot có mẫu, danh tính và hiệu chuẩn chưa xác nhận.

Capture 12 giây: 276 mẫu hợp lệ, span MCU 11.150742 giây, cùng session. Tất cả mẫu báo motor_i2c [0,0], motor_ack_pwm [0,0], FAULT/MOTOR_I2C và có IMU. Đây là giá trị giao dịch gần nhất do firmware lưu, không phải 276 phép STOP riêng. Cảnh báo Fast DDS SHM xuất hiện nhưng dữ liệu vẫn nhận được. Log và checksum tại [kết quả](../../results/checkpoint_b_monitor_20261206/).

GO giám sát với công suất ngắt. Dừng điện thực tế, tự hết xung và ngắt công suất độc lập chưa được đo. Chuyển động NO-GO. Không thay code, firmware, ROS, GPIO, thư viện hoặc cấu hình Robot–IoT.
