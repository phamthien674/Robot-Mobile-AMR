# Checkpoint B · Kiểm tra lại · 2026-12-06

**GO_OFFLINE · BLOCKED_HARDWARE · NO-GO chuyển động.**

- Bước 0: Git gốc chưa có commit, repo LiDAR lồng có sửa driver từ trước. Baseline BENCH-2.0.7. Không sửa code, wiring, GPIO, tham số ROS, IoT hoặc calibration.
- Source Robot 2.0.8 protocol 2. Artifact 2.0.8 SHA256 `464e68fd0e2f714856e549979be22ef49c6c7a7f0636fcfb2d951e4c89bd88f5`, FQBN esp32:esp32:esp32s3, Arduino Core 2.0.17 theo build lưu kho. Artifact 2.0.7 SHA256 `1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569`. Hai hash đã tính lại. Không rebuild firmware trong lần rà soát.
- Runtime hiện tại UNKNOWN. Mẫu gần nhất ngày 2026-12-06 16:06 tự khai báo 2.0.7, FAULT/MOTOR_I2C còn khóa, ACK STOP hai kênh và có mẫu IMU. Phiên hiện tại không thấy /dev/serial/by-id, ttyACM hay ttyUSB. Overlay monitor mặc định có parser 2.0.8, allowlist firmware lái rỗng. Không mở serial, reset, flash, cấp công suất hay ARM.
- GPIO theo source: I²C 8/9 100 kHz, MKE-M18 0x40, MPU Robot 0x69; MPU IoT 0x68 theo hồ sơ. Nguồn, hai MPU, danh tính/hướng trục, ACK và timing thực chưa đo mới. Source IoT có thể truy cập, hồ sơ vận hành cho biết Robot dùng firmware riêng. Tương thích chạy đồng thời và ảnh hưởng tới deadline chưa xác minh.
- Regression hiện tại: 15/15 nhóm PASS_OFFLINE, gồm mock firmware, watchdog/deadline, lỗi I²C, IMU, hàng đợi 2.0.8, parser/bridge, GUI. Bench tool 23/23 host test. Ma trận ghi 13/27 FAIL_DEADLINE của lệnh STOP phần mềm; runner PASS vì tái tạo đúng kết quả tham chiếu. Watchdog source 200 ms, xung yêu cầu 40 ms (hồ sơ cutoff cũ ghi 80 ms).
- Bằng chứng phần cứng lịch sử: 2.0.7 PASS_HARDWARE_BENCH ở các điều kiện đã thử ngày 2026-12-06 15:24. PWM0/ACK0 watchdog khoảng 160 ms theo phép đo giá; bánh dừng khoảng 200–241 ms theo phép đo giá. Chưa đo riêng thời điểm đầu ra điện ngừng cấp công suất, hành vi tự hết xung khi mất STOP, I²C WCET hoặc cutoff độc lập dùng trên sàn. Không suy rộng sang 2.0.8.
- P0 còn mở: giới hạn ngừng cấp điện khi gặp lỗi và ngắt công suất độc lập. P1: sự cố MOTOR_I2C trên runtime 2.0.7; hiệu quả khôi phục bus và hàng đợi 2.0.8 chưa thử trên xe. Bước phần cứng khả thi tiếp theo là giám sát ở nguồn công suất ngắt để xác minh runtime/ACK. Phép đo điện có công suất và thử có chuyển động cần checkpoint và xác nhận riêng.

[Log và ma trận](../../results/checkpoint_b_recheck_20261206/) · [Checkpoint B và thử trên giá](../stage_03/CHECKPOINT_B_RESULTS.md)
