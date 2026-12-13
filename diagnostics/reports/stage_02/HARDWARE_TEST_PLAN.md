# Kế hoạch xác minh ESP32-S3 trên phần cứng

**Chưa thực hiện trong Nhiệm vụ 02.** Chỉ bắt đầu sau khi được phép thử riêng.

| Thứ tự | Việc cần xác minh | Bằng chứng cần lưu |
|---|---|---|
| 1 | Đối chiếu nhãn cổng LiDAR/ESP32 và bus MPU trên sơ đồ dây. Ghi toolchain, FQBN, USB CDC/UART mode, hash binary và revision nguồn. Xác định firmware đang nạp bằng quy trình bench được phê duyệt. Kiểm tra đường ngắt công suất độc lập. | Nhật ký cổng, nguồn xác nhận phiên bản, sơ đồ bus và trạng thái nguồn. Hai MPU cùng 0x68 cần tách bus hoặc đổi địa chỉ có xác nhận. |
| 2 | Khi nguồn motor ngắt, kiểm tra boot DISARMED, handshake v2, phiên mới và xác nhận ARM không cấp PWM. ESTOP giữ khóa, clear chỉ về DISARMED, reset/reconnect không tự chạy. Dùng logic analyzer để xác nhận lệnh STOP cả hai kênh và timeout xung MKE-M18. | Sequence/state/reason và trace I²C/PWM. Dừng nghiệm thu nếu thiếu STOP hoặc board không khớp bản định danh. |
| 3 | Trên giá thử được duyệt, bánh nhấc lên và có người giám sát cùng ngắt công suất riêng, xác minh dấu/hướng encoder bằng tay rồi kiểm tra mục tiêu vận tốc thấp. Thử hết lệnh, lease hết, rút USB, reset, ESTOP và reconnect. | Đo từ sự kiện lỗi đến tín hiệu STOP và từ STOP đến hai bánh dừng. Dùng dữ liệu MCU và đo ngoài, không dựa riêng vào timestamp ROS. |
| 4 | Dùng mô phỏng tín hiệu hoặc ngắt phản hồi encoder trên thiết bị thử cô lập. Kiểm tra fault hai phía và lỗi I²C. Đo khởi động, giảm tốc, đảo chiều để đánh giá ngưỡng provisional. | Mỗi phía có lý do riêng, hai bánh được dừng, clear và ARM tách biệt. Không cố tình làm kẹt động cơ thật. |
| 5 | Trước khi cho xe xuống sàn, xác nhận DDS metadata, owner của Twist, hành vi clock nhảy và stop khi mất nguồn lệnh trên Ubuntu Native. | Các lượt bị từ chối, đo thời gian dừng và ghi giới hạn vận hành được chấp nhận. |

Không suy ra thời gian dừng tối đa từ ngưỡng trong code. ESTOP hiện là dừng
phần mềm. Cần xác minh riêng đường ngắt công suất độc lập và phản ứng của
driver khi Wire block hoặc STOP không được ACK.
