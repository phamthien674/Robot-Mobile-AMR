# Kiến trúc an toàn robot 2WD

ESP32-S3 quyết định trạng thái và có quyền cuối cùng cấp PWM. USB Bridge quản lý
phiên và quyền điều khiển, còn dashboard hiển thị thông tin đã được firmware phản
hồi. PI vẫn chạy độc lập cho từng bánh trên firmware, giữ Kp 0,08 và Ki 0,5.

## Máy trạng thái

| Sự kiện | Điều kiện | Kết quả |
|---|---|---|
| Khởi động/reset MCU | Không cần phiên | DISARMED, thử gửi STOP đến cả hai kênh. Nếu driver từ chối thì FAULT. |
| Handshake mới hoặc DISARM | Phiên mới chỉ do firmware cấp sau HELLO hợp lệ; DISARM chỉ giảm quyền | DISARMED, xóa PI và yêu cầu lệnh mới. ESTOP/FAULT giữ khóa qua thay phiên trên cùng boot. |
| ARM | Phiên, sequence, tuổi và hàng rào thời gian hợp lệ, trạng thái DISARMED, STOP driver được xác nhận ở mức I²C | ARMED, PWM 0. Firmware phát lại `arm_seq`. Host chỉ cấp quyền sau khi nhận ARMED với đúng sequence. |
| Vận tốc mới | ARMED hoặc RUNNING, mẫu tham chiếu mới hơn hàng rào, trong giới hạn | RUNNING qua slew và PI. |
| STOP thường | ARMED/RUNNING hoặc yêu cầu cả hai mục tiêu bằng 0 | ARMED với mục tiêu 0, cập nhật hàng rào thời gian để loại lệnh đã tạo trước stop. |
| Watchdog hoặc mất quyền phía host | Deadline lệnh, telemetry hay lease hết hạn | DISARMED, xóa mục tiêu. Timeout firmware có lý do WATCHDOG; host thu hồi quyền ghi DISARM. |
| DỪNG KHẨN | Byte stop-only `!`, được nhận kể cả chưa có phiên hoặc đang gom frame | ESTOP, xóa mục tiêu và gửi STOP. Firmware không nhận lệnh chạy trong ESTOP. Host giữ yêu cầu ESTOP khi reconnect trong thời gian bridge còn sống. |
| Fault tính toán, encoder/stall, giao tiếp động cơ | dt ngoài guard, encoder vượt ngưỡng hoặc I²C lỗi | FAULT, dừng cả hai bánh. ESTOP vẫn giữ ưu tiên nếu lỗi I²C xảy ra khi dừng khẩn. |
| Xóa lỗi | Xác nhận riêng qua GUI, phiên mới, mẫu mới, STOP lại được ACK | DISARMED, ARM lại thủ công. Không phát lệnh vận tốc tự động. |

Mã chuyển trạng thái và PI nằm tại
`firmware/robot_drive/drive_safety.h`. Adapter nhận lệnh và gửi gói tới
MKE-M18 nằm ở `firmware/robot_drive/robot_drive.ino`. Reset MCU xóa trạng
thái trong RAM, nhưng luôn trở về DISARMED. Không lưu khóa ESTOP qua mất điện.

## Giới hạn áp dụng cho mọi đường chuyển động

- GUI chọn **ARM tay** hoặc **ARM ROS**. Tiến/lùi/xoay tay đi cùng nhánh target,
  ramp, deadline và PI như Twist. Không còn lệnh `F`, lệnh hướng một byte,
  legacy `v…` hay bench `t…` có thể cấp PWM. USB Serial chỉ một đầu mở độc
  quyền phía máy chủ. Công cụ calibration trong nhiệm vụ này chỉ đọc dữ liệu.
- Bridge clamp vx −0,10…0,20 m/s, wz ±0,70 rad/s và tốc độ bánh 0,25 m/s; ramp
  thân xe 0,35 m/s² và 0,45 rad/s². Firmware có giới hạn từng bánh theo CPR
  riêng và đường kính 65 mm, slew 0,45 m/s² theo từng bánh, giới hạn output
  PI ±100 đơn vị driver và xung MKE-M18 80 ms. Đây là giá trị lệnh, không phải
  cam kết giới hạn gia tốc hoặc quãng dừng thật. Normal stop, fault, ESTOP
  có thể đặt PWM 0 ngay.
- Deadline host dùng monotonic và timer STEADY_TIME, 120 ms cho lệnh đã nhận,
  lease ROS 250 ms. Firmware dùng tick micros modulo 32 bit, loại lệnh nếu
  mốc tham chiếu cũ quá 150 ms, dừng ở 200 ms kể từ mốc tham chiếu hoặc lần
  nhận lệnh hợp lệ, whichever first. Gói sync, lần gửi telemetry hay lease
  không làm mới mốc lệnh.
- ROS cần ARM ROS, lease còn hạn và đúng một publisher đang được khám phá
  cho mỗi đường điều khiển. Bridge ghi owner endpoint của Twist và disarm
  khi owner đổi hoặc có nhiều publisher. Metadata DDS đủ mới là chốt bổ sung.
  Nếu mất metadata hoặc tuổi không xác minh được, không nhận lệnh Twist.
  Teleop standalone cần nguồn lease chủ động, không chạy song song Nav2.
- Watchdog kiểm tra trước/sau xử lý RX và sau telemetry. Ghi UART theo số byte
  TX còn trống, không chờ hoàn thành toàn gói. RX có giới hạn số byte mỗi
  vòng. Wire vẫn đồng bộ với timeout 20 ms mỗi giao dịch. Độ trễ thực tế do
  USB, executor, bus I²C, MCU và driver chưa đo. ACK I²C không xác nhận motor
  thực sự mất công suất. Xung 80 ms là tham số giao thức cần xác minh trên
  MKE-M18, không thay cho phép đo giới hạn dừng.

## Phát hiện encoder/stall

`drive::Limits` cung cấp ngưỡng có thể cấu hình khi tạo bộ điều khiển hoặc
build firmware. Ngưỡng **PROVISIONAL** hiện tại là startup grace 350 ms,
mục tiêu tối thiểu 90 count/s, vận tốc đo theo chiều mục tiêu dưới 10 count/s,
PWM tuyệt đối tối thiểu 25, và sai lệch kéo dài 300 ms. Kết quả dùng cả encoder
delta, dt phần cứng và PWM. Guard encoder jump ở 2400 count/s; guard vòng
điều khiển ở 80 ms. Không tích lũy lỗi khi target bằng 0, đang giảm mục tiêu,
đang đảo dấu hoặc vừa khởi động. Hai kênh có timer riêng, một kênh lỗi đưa
cả robot về FAULT. Mã lỗi `LEFT_ENCODER_OR_STALL` hoặc
`RIGHT_ENCODER_OR_STALL` không phân biệt được kẹt, encoder hỏng, nguồn yếu
hay truyền động không phản hồi.

## Giới hạn an toàn vật lý

ESTOP là **dừng khẩn phần mềm**. Cần đường ngắt công suất độc lập và đo thời gian
dừng trên bench trước khi vận hành. Kiểm thử offline không chứng nhận độ an toàn
phần cứng. Chưa thực hiện thử kẹt motor, callback treo thật, xung driver,
đổi mode với robot đang chạy hoặc ngắt điện thực tế.
