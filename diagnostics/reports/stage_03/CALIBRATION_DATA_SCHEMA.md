# Schema dữ liệu cho Wheel Calibration

**Đã sẵn sàng xử lý dữ liệu offline. Chưa thu bản ghi robot thật trong
Nhiệm vụ 03.** Hai executable `bench_wheels` và `tune_speed` trong overlay
v2 chỉ đọc `/robot/telemetry`. Chúng xuất CSV thô cùng schema. Mỗi lượt
chỉ mở một logger, yêu cầu file đích mới. [Test schema và probe](../../results/stage_03/offline_preparation.log)

| Nhóm trường | Nguồn và đơn vị |
|---|---|
| `run_id, firmware_version` | Metadata của lượt và firmware đo được từ HELLO trên cùng thiết bị. Không suy từ tên file; để firmware trống nếu chưa đo. |
| `boot_id, session_id, seq, esp_tick_us` | Firmware v2, uint32, tick micro giây. |
| `timestamp_ros_ns, timestamp_monotonic_ns` | Chưa có trong CSV Stage 02. Để trống. Lượt sau cần logger gắn thời điểm host nhận và ghi timestamp ROS thật riêng; không điền từ thời điểm chuyển đổi. |
| `sample_dt_s, missing_frames` | Hiệu tick modulo và số frame bị bỏ qua. Tính dt chỉ cho hai mẫu liên tiếp và dt 5–250 ms. Dòng đầu hoặc gap thì để trống dt/delta. |
| `left_encoder_count,right_encoder_count,left_delta_count,right_delta_count` | Count tích lũy có dấu int32 và delta thô modulo. Chiều thô phải đối chiếu riêng từng bánh và dùng dấu trong robot.yaml khi diễn giải. |
| `target_*_counts_s,actual_*_counts_s` | Firmware, sign dương là tiến. Target sau ramp; actual từ encoder. |
| `left_target_rpm,right_target_rpm,left_measured_rpm,right_measured_rpm` | Quy đổi từ count/s bằng CPR riêng. |
| `left_target_velocity_mps,right_target_velocity_mps,left_measured_velocity_mps,right_measured_velocity_mps` | RPM × π × đường kính riêng / 60. Hai bên đang dùng 0,065 m. |
| `left_pwm,right_pwm,left_integral,right_integral,safety_state,fault_code` | Output yêu cầu và tích phân PI, trạng thái/lý do từ MCU. Đây là PWM lệnh, không phải đo điện áp hoặc dòng. |
| `main_imu_verified,ax_g,ay_g,az_g,gx_deg_s,gy_deg_s,gz_deg_s` | Chỉ giữ mẫu IMU chính đã xác minh. Gia tốc g, gyro °/s. |
| `supply_v,supply_a` | Chưa có tín hiệu đo, để trống. |

## Thu và chuẩn hóa khi đã được phép

Sau khi hoàn thành các kiểm tra an toàn liên quan, giữ công suất ngắt khi
quay tay. Source overlay v2 như trong báo cáo ROS 2. Ví dụ lệnh ghi thụ động
và chuẩn hóa:

```bash
cd ~/DoAn_Robot
d=diagnostics/results/stage_03
run="manual_encoder_$(date +%Y%m%d_%H%M%S)"
ros2 run robot_bringup bench_wheels --duration 10 --csv "$d/$run.raw.csv"
PYTHONDONTWRITEBYTECODE=1 python3 diagnostics/reports/stage_03/normalize_capture.py \
  "$d/$run.raw.csv" "$d/$run.normalized.csv" --run-id "$run"
```

Có thể truyền `--firmware-version` với giá trị HELLO **đã đo và lưu**.
Giữ bản raw để truy nguyên mọi field. Chuẩn hóa dùng cấu hình
`src/robot_bringup/config/robot.yaml` hiện tại, nên metadata cho lượt sau
cần lưu hash hiệu chuẩn thực tế nếu chạy tệp khác. Công cụ loại file rỗng,
trùng/sai thứ tự, counter/tick ngoài miền, giá trị không hữu hạn và file
trộn boot/session. Khi có gap, raw giữ nguyên, không tích phân bắc cầu.
Hai bánh nằm trong một row cùng tick phần cứng; rollover được kiểm qua
fixture. Các fixture là dữ liệu tổng hợp, không phải dữ liệu thực nghiệm.

Không thay CPR, dấu, đường kính, track, PI hoặc feedforward. Các lệnh trên
không thực hiện PWM sweep, dead-zone identification, fit Least Squares,
PI tuning hay UMBmark.

## Cập nhật 03A

Telemetry 60 giây nhằm nghiệm thu giao thức, chưa thực hiện trên ESP32
thật. Dữ liệu probe dự kiến lưu JSONL riêng, không nối vào CSV hiệu chuẩn.
Không thu số liệu hiệu chuẩn hay thay tham số trong 03A.
