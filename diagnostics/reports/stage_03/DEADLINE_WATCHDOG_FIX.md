# 03B.1-FIX — Watchdog và đường ghi MKE-M18

**SOFTWARE FIX VERIFIED · TIMING BOUND UNVERIFIED · HARDWARE VALIDATION
PENDING · HARDWARE SAFETY BLOCKED.** Bản sửa đã giảm rủi ro gửi tiếp lệnh
sau khi hết hạn trong firmware. Test MKE-M18 thật và cấp công suất vẫn
NO-GO. ESP32 trên robot vẫn có bản 2.0 đã nạp ở 03A. Phiên này không mở
Serial thật và không flash. [Checkpoint B](CHECKPOINT_B_RESULTS.md)

## Tái hiện và nguyên nhân

Harness gốc chạy lại trước khi sửa và đối chiếu lại từ nguồn backup.
Mốc theo mô hình fake tick, không phải thời gian dừng của robot.

| Bản | Lệnh khác 0 A | Lệnh khác 0 B | Bắt đầu STOP A | Bắt đầu STOP B |
| --- | ---: | ---: | ---: | ---: |
| 2.0 | 195 ms | 210 ms | 244 ms | 259 ms |
| 2.0.1, cùng điều kiện | — | — | 195 ms | 210 ms |

Ở 2.0, `loop()` (dòng cũ 341–353) đọc `micros()` khi vào
`updateSpeed()` (298–324). `Safety::step()` kiểm watchdog với tick này
(dòng cũ 148–164 của `drive_safety.h`), rồi PI tính ra PWM. Lần ghi A
từ 195 tới 210 ms mất 15 ms và vẫn thành công. Nhánh `writeWheel()`
của B (dòng cũ 78, gọi tại 321) bắt đầu ngay với quyết định đã cũ từ
195 ms. Đây là giao dịch thành công nhưng chậm. Sau B, `telemetry()`
(dòng cũ 133–168) thực hiện thêm 19 ms MPU trước lượt `enforceStop()`
(dòng cũ 288–296). `stopMotors()` (67–71) ghi A và B tuần tự. UART
`flushTx()` (117–122) tiếp tục là một điểm tiềm ẩn blocking khác.
[Baseline](../../results/stage_03/03b1_fix/baseline.log) ·
[Nguồn gốc đã lưu](../../backups/stage_03B1_fix/firmware/robot_drive/robot_drive.ino) ·
[So sánh sau sửa](../../results/stage_03/03b1_fix/after.log)

## Thay đổi và timing budget

- `Safety::motionHasBudget()` giữ watchdog cứng **200 ms**, lấy mốc
  hết hạn sớm hơn giữa tick chấp nhận V và tick tham chiếu v2. So sánh
  bằng phép trừ uint32 để xử lý rollover. Tuổi nhận V tối đa 150 ms,
  fence, sequence, session và ARM giữ nguyên. Telemetry và SYNC không
  đổi deadline. Chuyển khỏi RUNNING xóa PI, PWM và quyền chuyển động.
- `sendMotorCommand()` chuẩn bị frame trước, kiểm lại tick và quyền
  ngay trước API actuator. Chỉ một loop sở hữu I²C0, không thêm task,
  timer callback hay ISR motor. Request motor dùng trực tiếp ESP-IDF
  với tham số đợi 20 tick ở FreeRTOS 1 kHz, tránh lock lớp Wire/HAL
  mặc định trước khi bàn giao motor transaction. Mỗi bánh một giao
  dịch, STOP thử cả hai dù lần đầu lỗi. Không retry chuyển động;
  retry cặp STOP sau ít nhất 20 ms kể từ lần trước hoàn tất.
- Ngân sách thiết kế là **20 ms cho một giao dịch**, **40 ms STOP 2 bánh**
  và **5 ms dự phòng** cho công việc vòng lặp. Chỉ bắt đầu ghi chuyển
  động nếu còn hơn **65 ms**. Lượt kiểm watchdog chủ động bắt đầu STOP
  khi còn **45 ms trở xuống**, hoặc sớm hơn nếu ghi tiếp không còn ngân
  sách. Ở giả định bus 20 ms mỗi STOP, bắt đầu ở 155 ms thì kết thúc
  cặp ở 195 ms. STOP không qua ramp. 5 ms là phần dự phòng thiết kế,
  chưa đo WCET. Kiểm thử ép loop vào ở 195 ms vẫn có thể kết thúc STOP
  sau deadline dù toàn bộ yêu cầu PWM khác 0 đã bị chặn.
- `writeWheel()` đọc lại tick và xử lý byte dừng giữa hai bánh. Bus
  lỗi → FAULT/MOTOR_I2C hoặc giữ ESTOP nếu đã chốt. Giao dịch ACK chậm
  vượt budget trong lúc chạy → FAULT/CONTROL_TIMING, không gửi lệnh
  còn lại. MPU chỉ được đọc trong RUNNING nếu đủ ngân sách, kiểm thời
  gian sau I/O, và FAULT khi đọc vượt ngân sách. Sau mất quyền, chỉ
  ARM rõ ràng mới chạy được. PI/ramp và cấu hình encoder giữ nguyên.
- `readCommands()` xử lý tối đa 96 byte mỗi lượt, ưu tiên byte STOP,
  ESTOP, DISARM trong lượt quét và xóa frame thường đang chờ khi dừng.
  Giữ tối đa một frame thường chờ xử lý. Nếu vẫn còn RX sau lượt quét
  khi đang RUNNING, khóa chuyển động với CONTROL_TIMING. SOC hoặc UART
  có thể làm rơi byte trước khi ứng dụng đọc, nên đường ngắt công
  suất độc lập vẫn bắt buộc. UART TX giữ 115200, FIFO check và đoạn
  64 byte. Kiểm watchdog lại sau UART TX.
[Code firmware](../../../firmware/robot_drive/robot_drive.ino#L67) ·
[Deadline core](../../../firmware/robot_drive/drive_safety.h#L133)

## Phạm vi các giới hạn

| Công việc | Số đo hoặc giới hạn đang dùng | Giới hạn thực tế |
| --- | --- | --- |
| Ghi motor / STOP | 7 byte kể cả địa chỉ, 63 bit khoảng 0,63 ms ở 100 kHz trước START/STOP, clock stretch, IRQ. Harness giả lập 0,63–81 ms cho motor và 0,63–20 ms cho mỗi STOP. | Kết thúc giao dịch, ACK và áp dụng PWM trên MKE-M18 thật UNKNOWN. |
| Đọc MPU | 17 byte, khoảng 1,53 ms lý tưởng. 1 burst đọc kết hợp; cấu hình DISARMED có tối đa 3 lượt ghi. Harness 1,53–60 ms lúc fault injection. | Wire lấy lock với `portMAX_DELAY`; kiến trúc chỉ có một owner. Chưa đo với SDA/SCL giữ thấp. |
| Driver I²C và scheduling | Tham số 20 ms cho motor/STOP và Wire. IDF sử dụng timeout khi chờ mutex command. | Source IDF còn nhánh chờ event với khoảng tối thiểu 1.000 ms khi thiếu ISR/event và reset FSM khi timeout. Do đó tham số 20 ms không là trần end-to-end. Latency scheduling, mutex, clear bus và giao dịch sau chờ chưa chứng minh. |
| UART RX/TX, JSON, PI | RX theo lượt 96 byte, frame dở 50 ms; TX chỉ ghi tới 64 byte nếu báo còn chỗ. 64 byte cần 5,56 ms trên dây. PI chạy từ snapshot encoder với dt modulo, loại 0 hoặc >80 ms trong Safety.step. | HAL UART có lock và write đồng bộ, cách ly FIFO giúp giảm chờ nhưng không tạo WCET. JSON formatter, parser, vòng PI, IRQ và preemption chưa đo trên ESP32. Host time của harness chỉ mô tả chạy unit test. |

Motors dùng SDK ESP-IDF 4.4.7, FreeRTOS 10.4.3, Arduino ESP32 Core và
Wire 2.0.17. Sketch đóng gói protocol module trực tiếp; không liên kết
thư viện MakerEdu/MKE-M18 cài riêng. Tài liệu module có lệnh chạy theo
thời lượng, STOP và mô tả watchdog module; bản firmware trong MKE-M18
thật, hành vi giữ PWM khi mất bus, tác dụng xung 80 ms, phanh và chân
ngắt công suất chưa đo hoặc chưa xác minh. Không dùng ACK như bằng
chứng ngừng cấp điện. Nếu bus treo, STOP có thể thất bại hoặc chính
lệnh đang chờ chưa trở về; cần ngắt công suất độc lập phần cứng.
[ESP-IDF i2c.c](https://github.com/espressif/esp-idf/blob/v4.4.7/components/driver/i2c.c) ·
[Tài liệu MKE-M18](https://github.com/makereduvn/MKE-M18-BD62130-I2C-MOTOR-DRIVER-MODULE)

## Protocol, bridge và binary

Protocol v2 giữ các opcode, tick, sequence và trường đã có. Trường
`pwm` tiếp tục là PWM yêu cầu theo hướng tiến của bánh. Hai trường
bổ sung tùy chọn là `motor_ack_pwm` (PWM gần nhất được ACK từng bánh,
null nếu chưa có) và `motor_i2c` (giao dịch gần nhất từng bánh, -1
chưa thử, 0 ACK, 2 lỗi dạng NACK, 4 lỗi khác, 5 timeout). Khi gửi STOP
thất bại, ACK trước có thể vẫn là PWM khác 0, trong khi `pwm` đã về 0.
Chưa biết đầu ra công suất của driver. Trường mới tăng kích thước JSON;
tần số 33 Hz từng đo của 2.0 cần đo lại sau khi có phê duyệt nạp bản mới.

Bridge mới chấp nhận telemetry v2 của cả 2.0 và 2.0.1. Chỉ 2.0.1 được
gửi ARM/V. Dashboard dùng `speed_mode` hiện hữu để vô hiệu hóa quyền
di chuyển trên 2.0; vẫn thấy telemetry và gửi lệnh giảm quyền. Cần dùng
overlay đã build lại khi xác minh tích hợp thật. Các tool 03A và
manifest sao lưu cũ vẫn giữ nguyên để truy xuất lịch sử.
[Parser](../../../src/robot_bringup/scripts/serial_protocol.py) ·
[Bridge](../../../src/robot_bringup/scripts/usb_bridge)

Firmware build Arduino CLI 1.6.0, FQBN `esp32:esp32:esp32s3`, board
defaults giống 03A (DIO/80 MHz/4 MB, USB CDC On Boot tắt, UART0,
partition default). Binary và flasher image info có trong log, đã lưu
SHA256 artifact. Mã nguồn cũ và các file sửa có bản sao tương đối kèm
manifest đã verify.
[Binary](../../results/stage_03/03b1_fix/firmware/robot_drive.ino.bin) ·
[SHA256](../../results/stage_03/03b1_fix/firmware/SHA256SUMS) ·
[Backup](../../backups/stage_03B1_fix/SHA256SUMS)

## Kiểm thử

Harness cũ và mới gọi sketch thật qua các adapter giả. Log F01–F22
ghi ref nhận V, deadline, tick vào vòng, mốc gọi và trả về bus, lỗi,
từng STOP và state. F14 giả lập transaction bắt đầu lúc 120 ms, trả
lúc 201 ms; không phát PWM B và chuyển FAULT. F10 giả lập STOP timeout
cả hai và giữ ACK cũ, không công bố STOP thành công. F15–F17 kiểm 199,
200 và 201 ms. F19 dùng tiến trình mới với static initialization của
sketch. UART flood và ESTOP giữa giao dịch được thử offline; UART và
bus thật chưa được thử.

| Hạng mục | Kết quả |
| --- | --- |
| Baseline và chạy lại từ backup | Tái hiện 195 / 210 / 244 / 259 ms |
| Ca gốc sau sửa | PASS, chỉ gọi STOP từ 195 / 210 ms trong cùng tình huống |
| F01–F22 | 22/22 PASS trong harness |
| 28 regression, 2 nhóm firmware, 9 probe | PASS |
| Bridge v2 bổ sung | 3/3 PASS, gồm chặn ARM và V từ bản cũ |
| ROS 2 overlay, PyQt6 offscreen | PASS |
| Build ESP32-S3 và image_info | PASS, chưa nạp |

[Toàn bộ log](../../results/stage_03/03b1_fix) ·
[Trace F01–F22](../../results/stage_03/03b1_fix/faults.log) ·
[Harness](test_motor_deadline_faults.cpp)

Điều kiện trước khi xem xét cấp công suất: phân tích/đo trace thực của
I²C và scheduling, xác nhận đường ngắt công suất độc lập, firmware
định danh đúng và có xác nhận người dùng riêng. Thử ở trạng thái
ngắt công suất trước để xác nhận mức firmware và phản ứng I²C. Đo
riêng thời điểm gửi yêu cầu STOP, thời điểm ngừng cấp công suất và
thời gian bánh dừng. MPU chính/phụ chưa phân biệt, giữ ngoài EKF.
