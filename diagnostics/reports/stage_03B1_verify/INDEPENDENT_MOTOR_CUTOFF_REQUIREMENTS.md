# Ngắt công suất độc lập và đánh giá cổng B

MKE-M18 nhận I²C từ ESP32. Tài liệu module có lệnh STOP riêng và chạy
theo thời lượng; Robot gửi xung yêu cầu 80 ms. Revision MKE-M18 thật,
timeout module được bật hay không, giữ đầu ra khi mất I²C/reset, phanh
và chân enable/disable độc lập của board vẫn **UNKNOWN**. ACK là kết
quả bus, chưa xác nhận ngừng công suất hoặc bánh dừng.
[Tài liệu MKE-M18](https://github.com/makereduvn/MKE-M18-BD62130-I2C-MOTOR-DRIVER-MODULE)

| Cơ chế | Điều kiện |
| --- | --- |
| Ngắt nguồn tay trên giá thử | Người vận hành tới được ngay. Tách nguồn công suất motor, độc lập khỏi ESP32, ROS, USB, Wi-Fi, IoT, I²C và GUI. Kiểm nguồn logic, GND, nguy cơ cấp ngược và tránh tự cấp điện lại. |
| Ngắt tự động theo thời hạn | Định nghĩa mục tiêu trễ, đường cutoff độc lập, mất tín hiệu → ngắt. Đo thời gian đến bỏ công suất thật và cả hai kênh trong các fault phù hợp. Chưa chọn linh kiện hay sửa dây. |
| ESTOP phần mềm | Khóa logic và thử STOP bỏ qua ramp. Task treo hoặc I²C lỗi có thể trì hoãn hoặc làm thất bại. |
| Watchdog firmware | Chặn lệnh mới khi được thực thi. Reset ESP32 không là cơ chế duy nhất để ngắt motor. Mốc watchdog, gọi API STOP, ACK, dừng điện và dừng cơ là các mốc khác nhau. |

Cần sơ đồ nguồn, điện áp, dòng, phương tiện ngắt độc lập và xác nhận
của người dùng trước khi đề xuất đấu nối cụ thể. Khi có duyệt riêng,
đồng bộ trace tick/logic analyzer I²C với phép đo điện áp/dòng đầu ra
và encoder hoặc quan sát đã định chuẩn. Đánh dấu riêng thời điểm gọi
STOP, kết thúc/ACK, ngừng cấp công suất và ngừng chuyển động.

| Tiêu chí | Kết quả |
| --- | --- |
| SYSTEM CONSISTENCY | VERIFIED phần workspace/source/binary/overlay; BLOCKED phần runtime và wiring hiện tại |
| ROBOT-IOT COMPATIBILITY | UNKNOWN cho hệ chạy thật |
| PWM AFTER DEADLINE FIX | VERIFIED offline, gồm khe commit V; hành vi thực chưa đo |
| SOFTWARE STOP TIMING | FAIL trong 13/27 ca mô hình; giới hạn phần cứng UNVERIFIED |
| I2C WORST-CASE BOUND | UNVERIFIED |
| REGRESSION TEST | PASS, violation thời gian được ghi riêng |
| FIRMWARE BUILD | PASS, 2.0.2 và sketch I/O |
| ROS 2 BUILD | PASS, overlay riêng |
| HARDWARE TIMING | BLOCKED |
| ELECTRICAL STOP | BLOCKED |
| MECHANICAL STOP | BLOCKED |
| INDEPENDENT CUTOFF | BLOCKED |
| FIRMWARE DEPLOYMENT READINESS | NOT READY |
| CHECKPOINT B | **NO-GO** |

GO_OFFLINE cho phần mềm. Các bước có điều kiện tiếp theo gồm
(1) nhận source IoT, kiểm wiring/cutoff và backup firmware thật theo gate;
(2) kiểm candidate/handshake với công suất ngắt rồi đo timing ít nhất
120 giây/mỗi điều kiện phù hợp; (3) đo dừng điện và dừng cơ theo checkpoint
riêng. Bảo toàn Wheel Calibration 04A (CPR, sign, dead zone, identification),
04B (least squares, feedforward, PI/anti-windup/synchronization), 04C
(UMBmark, bán kính/track hiệu dụng, động học và ground truth). Chưa chạy
calibration, SLAM hay Nav2.
[Triển khai](FIRMWARE_VALIDATION_PLAN.md) · [Đo timing](TIMING_INSTRUMENTATION.md)
