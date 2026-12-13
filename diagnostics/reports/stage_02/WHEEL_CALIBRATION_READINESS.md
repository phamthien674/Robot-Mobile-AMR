# Mức độ sẵn sàng cho Wheel Calibration

**Sẵn sàng về giao diện dữ liệu và ghi CSV**, chưa được kiểm tra trên xe.
Chỉ thực hiện hiệu chuẩn có chuyển động sau khi qua
[kế hoạch kiểm thử phần cứng](HARDWARE_TEST_PLAN.md).

`/robot/telemetry` v2 mang boot, session, sequence, tick MCU µs, counter,
mục tiêu và tốc độ đo riêng, PWM, tích phân PI, trạng thái và lý do stop/fault.
Host thêm CPR, dấu và đường kính từng bánh. Trình capture tính RPM trên từng
bánh. Firmware đo encoder cả khi đứng/disarmed để quan sát quay tay.
IMU chỉ xuất vào CSV sau xác nhận nguồn chính. Địa chỉ 0x68 giữ nguyên.

```text
boot,session,seq,us,left_count,right_count,state,reason,target_left_counts_s,target_right_counts_s,actual_left_counts_s,actual_right_counts_s,left_rpm,right_rpm,left_pwm,right_pwm,left_integral,right_integral,main_imu_verified,ax_g,ay_g,az_g,gx_deg_s,gy_deg_s,gz_deg_s
```

Giữ boot/session và timestamp thô khi xử lý. Loại khoảng thiếu mẫu và chia
đoạn khi đổi epoch. Khi có bench thật, lưu ID lượt, firmware, tải, điều
kiện mặt sàn, điện áp pin, checksum hiệu chuẩn và phương tiện đo tham chiếu.
Có thể bổ sung timestamp host, mục tiêu trước ramp và đóng góp feedforward
vào schema sau khi triển khai. Khối lượng chưa đo.

1. **Encoder Calibration.** Dùng `delta32`, `SampleClock`, `WheelSpeed` và
   logger. Đo nhiều lượt theo hai chiều với số vòng chuẩn độc lập cho từng
   bánh. Giữ riêng 450,6/494,8 count/vòng, đường kính 65 mm và track hiện tại.
2. **Dead zone, feedforward, PI.** Chế độ Calibration tương lai cần quyền
   điều khiển độc quyền, thu hồi Manual/ROS, qua cùng state machine, watchdog,
   giới hạn, stall và ESTOP. Fit tham số riêng bánh/chiều từ tốc độ và PWM
   đầu ra. Giữ PI 0,08/0,5 đến khi có kết quả kiểm chứng.
3. **Least squares và UMBmark.** Thu pose độc lập từ lượt thẳng và quay,
   tách tập fit/validation. Đánh giá đường vuông theo cả chiều kim đồng hồ
   và ngược chiều để tách hai sai lệch hệ thống. [Borenstein và Feng, UMBmark](https://www.cs.columbia.edu/~allen/F15/NOTES/borenstein.pdf)

`bench_wheels` và `tune_speed` v2 chỉ đọc telemetry. Chế độ Calibration chủ
động, nhận dạng feedforward, thuật toán fit và các lượt chạy chưa triển khai.
