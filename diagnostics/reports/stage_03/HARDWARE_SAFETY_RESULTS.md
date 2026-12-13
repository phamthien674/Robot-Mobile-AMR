# Kết quả an toàn phần cứng — Nhiệm vụ 03

**Đã đến Checkpoint B, chờ xác nhận trước khi cấp công suất.** Probe xác minh
DISARMED/PWM 0 sau HELLO và khi reconnect cùng boot. Các phép đo đầu ra
vật lý và bài thử có chuyển động còn BLOCKED. PASS trong cột bằng chứng offline
chỉ mô tả kiểm thử mô phỏng. [Regression chạy lại](../../results/stage_03/stage_02_regression.log)
· [Harness firmware đã chạy ở Nhiệm vụ 02](../stage_02/TEST_RESULTS.md)

## Checkpoint và bằng chứng

- **B:** chỉ sau khi hoàn thành firmware/handshake và đối chiếu wiring. Yêu
  cầu xác nhận robot kê chắc, hai bánh chủ động rời mặt đất, không người/vật
  gần bánh, nguồn đúng điện áp, có cách ngắt công suất độc lập và có người
  đứng sẵn để ngắt ngay. Thiếu điều kiện nào thì không cấp công suất.
- **C trước T06:** sau khi các bài không chuyển động đã đạt, xin xác nhận
  riêng cho T06 tốc độ thấp. Chỉ chạy một bài mỗi lần. T07–T12 nếu có cấp
  công suất hoặc chuyển động cũng cần xác nhận riêng trước mỗi bài. Không
  tự chạy chuỗi hoặc tăng tốc.
- Sau mỗi bài, đưa về DISARMED hoặc giữ ESTOP nếu đang khóa và ngắt công
  suất trước khi đổi dây hoặc setup. Có chuyển động ngoài ý muốn, thời
  gian dừng bất thường hoặc ESTOP không hiệu lực thì dừng chuỗi, ngắt công
  suất bằng công tắc độc lập và lưu log.

| Bài | Kết quả thật | Bằng chứng hiện có và việc cần xác nhận tại giá thử |
|---|---|---|
| T01 Boot Safety | BLOCKED nghiệm thu đầu ra vật lý | Firmware báo DISARMED/PWM 0 sau HELLO. Còn thiếu trace ngay lúc reset và phản ứng thực tế của driver. |
| T02 ARM | BLOCKED | Mock xác nhận ARMED đúng arm_seq, không ghi motor move. Trên bench chỉ ARM với mục tiêu bằng 0 và quan sát hai đầu ra. |
| T03 DISARM | BLOCKED | Mock kiểm tra thu hồi quyền. Quan sát DISARMED và thử từ chối lệnh chuyển động với công suất ngắt hoặc adapter đo, trước mọi thử với motor. |
| T04 ESTOP Lock | BLOCKED | Mock kiểm tra byte ESTOP ngắt frame và khóa qua handshake mới. Đối chiếu PWM zero, latch và stop cả hai kênh. |
| T05 Clear ESTOP | BLOCKED | Mock kiểm tra chỉ về DISARMED. Xác nhận màn hình và trace motor không có lệnh chạy tiếp. |
| T06 Watchdog | BLOCKED | Mock hết hạn theo tick, sync không gia hạn. Sau Checkpoint C, dùng bài thấp đã xác minh, ngừng gửi **lệnh chuyển động** và phân biệt timeout host với timeout firmware bằng trace. |
| T07 USB Disconnect | BLOCKED | Mock drop xóa quyền, firmware có watchdog. Đo USB mất và đầu ra thay đổi trên bench; không suy diễn từ log host bị mất. |
| T08 Reconnect | PASS phần firmware khi công suất ngắt | Cùng boot, đổi session, 165 mẫu DISARMED/PWM 0 và arm_seq 0. Kiểm tra lease qua USB Bridge thật và khôi phục sau lệnh chuyển động vẫn BLOCKED. |
| T09 ESP32 Reset | BLOCKED | Mock đổi boot làm xóa baseline. Đối chiếu boot ID trước/sau, trạng thái DISARMED và độ liên tục odometry khi quay tay. |
| T10 Command Arbitration | BLOCKED | Mock từ chối nhiều publisher/command cũ. Kiểm hai nguồn bằng công suất ngắt hoặc mock endpoint. Xác nhận ESTOP dùng độc lập với quyền owner. |
| T11 Motor Output Validation | BLOCKED | Chưa đo MKE-M18. Kiểm STOP qua cả hai kênh, I²C/đầu ra driver và bánh. Chỉ phân loại coasting/active braking khi trace điện hoặc phép đo cho phép. |
| T12 Fault Detection | BLOCKED | Harness mock cả hai phía mất encoder và NACK I²C. Dùng replay/tín hiệu encoder giả trên hệ thử cô lập, không giữ bánh quay hoặc tạo kẹt cơ khí. |

## Đo thời gian phản ứng

Chưa có thời gian phản ứng đo được. Để tách các mốc, cùng một phép thử cần
ghi thời điểm MCU nhận lệnh hợp lệ cuối, mốc watchdog theo tick, giao dịch
STOP cả hai kênh hoặc output yêu cầu zero, thời điểm driver hết cấp công
suất và thời điểm bánh thật dừng. Dùng logic analyzer cho RX/I²C, đồng hồ
chung hoặc trigger cho thiết bị đo công suất và camera hoặc cảm biến tốc
độ cho chuyển động. Ghi độ phân giải và sai số đồng bộ. Không có dụng cụ đo
cho mốc nào thì ghi BLOCKED ở mốc đó. Watchdog cấu hình 200 ms không phải
thời gian dừng cơ học. ESTOP software không thay thế ngắt công suất.

## Cập nhật 03A

T01–T12 vẫn **BLOCKED**. Chưa xác nhận nguồn công suất đã ngắt cho lần mở
cổng tiếp theo, chưa sao lưu hay ghi flash và chưa thu telemetry thật.
Probe 60 giây, thống kê lỗi, so reconnect và dừng sớm ở FAULT đã thử trên
mock. Không suy ra DISARMED hoặc phản ứng MKE-M18 từ log đó.
[Probe mock 03A](../../results/stage_03/probe_03a_mock.log)

## 03A — Sau khi ghi app0

Người dùng đã xác nhận ngắt nguồn công suất vật lý cho bước ghi.
Ghi/verify app0 đạt, còn T01–T12 giữ BLOCKED. Probe HELLO/SYNC trên
Codex dừng ở kiểm tra đường dẫn vì cổng thiết bị không khả dụng.
Chưa có bằng chứng hardware cho DISARMED, PWM 0, reconnect hoặc
thời gian phản ứng. Giữ công suất ngắt và dừng trước Checkpoint B.
[Log ghi/verify](../../results/stage_03/upload_03a.zUu9NE/exits.tsv) ·
[Log probe](../../results/stage_03/probe_access_03a.bw0trp/probe.stderr)

## 03A — Kết quả probe với công suất ngắt

Xác minh được trên ESP32 thật rằng cả 1.980 mẫu hợp lệ sau HELLO ở
DISARMED, PWM và target hai bánh bằng 0, arm_seq bằng 0. Đây là
bằng chứng cho trạng thái firmware sau handshake của T01. Khả năng
quan sát đầu ra vật lý ngay lúc boot, T08 reconnect và những phép
thử T01–T12 còn lại vẫn BLOCKED. Chưa đo thời gian phản ứng dừng.
[Kiểm tra lại log](../../results/stage_03/telemetry_03a.ZUAocX/postcheck.log)

## 03A — Reconnect trên board thật

Probe xác minh phiên mới trong cùng boot và firmware giữ DISARMED.
Thử khi công suất ngắt, từ một phiên vốn DISARMED. Chưa thử cắt USB
khi đang chạy, kiểm lease qua ROS 2, ESTOP hay thời gian watchdog.
Dừng tại Checkpoint B, nguồn công suất vẫn ngắt theo điều kiện 03A.
[Kiểm tra lại log](../../results/stage_03/reconnect_03a.I2sIMh/postcheck.log)

## 03B.1 — Logic và thời hạn dừng

**NO-GO cho kiểm thử động cơ.** Harness gọi `loop()` của sketch thật
với Serial/Wire giả và đã tái hiện P0 về thời hạn watchdog. Giữ công
suất ngắt cho đến khi xử lý và xác minh lại. Trạng thái trong telemetry
là state phần mềm; `stopped` nội bộ yêu cầu hai ACK I²C và ACK cũng
chưa chứng minh driver đã ngừng cấp công suất.
[Harness](test_i2c_deadline_03b1.cpp) ·
[Log P0](../../results/stage_03/03b1.mJaTp6/i2c_deadline.log)

| Trạng thái / sự kiện | Kết quả kiểm logic |
| --- | --- |
| Boot, HELLO hoặc DISARM | Boot DISARMED, state zero và setup thử STOP hai kênh. HELLO đổi session, disarm nếu không latch, xóa quyền lệnh cũ. DISARM hạ quyền, giữ latch ESTOP/FAULT. |
| DISARMED → ARMED | Cần đúng phiên, sequence, tick mới, state DISARMED và `stopped` dựa trên hai STOP được ACK. ARM reset desired/target/PWM và trả arm_seq, host chờ đúng arm_seq. |
| ARMED → RUNNING | V mới, hữu hạn, trong giới hạn riêng từng bánh. V bằng 0 hoặc STOP về ARMED, zero hai bánh. Đường tay và ROS cùng V, giới hạn vận tốc và ramp ở host và firmware. Firmware PWM bão hòa ±100, PI và stall check cho cả hai chế độ. |
| Bất kỳ → ESTOP | Byte `!` được xử lý cả giữa frame hoặc khi chưa có session, xóa target và khóa. I²C đang chặn vẫn có thể trì hoãn việc đọc byte và gửi STOP. Lỗi I²C không đè latch này. |
| FAULT | I²C NACK/timeout, sai dt hoặc encoder bất thường/stall có thể đưa về FAULT và zero PWM logic hai bánh. Stall chỉ xét khi qua grace, target/PWM đủ cao và tốc độ thấp; dưới ngưỡng chưa có đảm bảo phát hiện. |
| ESTOP/FAULT → DISARMED | C hợp lệ và phải ACK hai STOP. Clear zero quyền, tiến hàng rào timestamp, không tự ARM hay phục hồi target. |
| Watchdog và reconnect | RUNNING bị ngắt nếu receipt hoặc ref của V đến 200 ms. HELLO, SYNC và telemetry không gia hạn. Host poll dùng STEADY_TIME, deadline và lease dùng monotonic. Disconnect / boot đổi / timeout xóa lease, intent và baseline, chỉ ARM chủ động sau xác nhận MCU. Thời gian tường chỉ lọc tuổi DDS, ROS Clock gắn header. |

[State machine](../../../firmware/robot_drive/drive_safety.h#L88) ·
[Command/STOP](../../../firmware/robot_drive/robot_drive.ino#L196) ·
[Bridge](../../../src/robot_bringup/scripts/usb_bridge#L93)

### P0 — I²C đồng bộ kéo dài watchdog và cho phép motor write sau deadline

`updateSpeed()` kiểm thời hạn trong `Safety::step()` rồi gửi cả hai lệnh
motor I²C mà không kiểm lại giữa hai transaction. `loop()` còn có thể
đọc MPU đồng bộ trước lần `enforceStop()` tiếp theo. Harness giả định hai
motor transaction thành công mất 15 ms mỗi cái và một burst IMU mất
19 ms, đều trong cấu hình Wire 20 ms mỗi giao dịch. So với mốc V hợp lệ,
write trái bắt đầu lúc **195 ms**, write phải vẫn là lệnh chuyển động
lúc **210 ms**, STOP trái/phải bắt đầu lúc **244/259 ms**. Đây là thời
điểm gọi I²C dựa trên tick mô phỏng. Tác động vật lý và thời gian tối đa
trên ESP32 thật là **BLOCKED**. Lệnh xung motor chọn 80 ms, hiệu lực và
chế độ hãm của driver chưa được đo. Nếu I²C mất hẳn, retry STOP không
đảm bảo driver nhận lệnh. Host E-stop cũng đi qua ROS executor và UART,
không thay thế ngắt công suất phần cứng.

Gợi ý sửa cho đợt được phê duyệt sau. Kiểm lại deadline trước mỗi ghi
PWM khác 0, ưu tiên dừng giữa transaction và trước khi truy cập IMU,
tách đường telemetry khỏi deadline điều khiển, xác định ngân sách
trễ I²C và đường ngắt công suất độc lập nếu bus hỏng. Dùng test harness
làm tiêu chí, không có motor write khác 0 bắt đầu sau hạn. Các mốc
dừng thật cần trace và xác nhận riêng.
[Motor writes](../../../firmware/robot_drive/robot_drive.ino#L314) ·
[Loop](../../../firmware/robot_drive/robot_drive.ino#L341)

### P1 — Bằng chứng latency còn thiếu

UART dùng FIFO có kiểm tra chỗ trống, nhưng Arduino HAL gọi write
đồng bộ dưới lock, không có WCET đã đo. Host executor đơn luồng xử lý
callback, đọc/parse tối đa 4 KiB và publish DDS, serial write có timeout
20 ms. ESTOP callback có thể chờ callback/poll khác; mốc phụ thuộc scheduling
WSL2 và tải DDS. Firmware watchdog độc lập khỏi ROS Clock nhưng cùng loop
với các I/O nêu trên. Trạng thái ACK driver và cảm biến nào trả dữ liệu
MPU tại 0x68 chưa xác minh. Telemetry cắt ngang khi SYNC xem báo cáo hiệu suất.
[Hiệu suất UART](TELEMETRY_PERFORMANCE.md)

### Kết quả chạy lại

28/28 regression Python, 2 nhóm C++ với sketch thật và mock, PyQt6
offscreen và 9/9 test probe/normalization PASS. P0 tái hiện thành công,
khác với đạt tiêu chí an toàn. Lần đầu thiết lập harness chưa khởi tạo
IMU khi DISARMED nên assertion cho mốc 244 ms sai; sau khi thiết lập đúng
điều kiện IMU đã sẵn sàng, kết quả có thể tái lập.
[Logs](../../results/stage_03/03b1.mJaTp6) ·
[Tiêu chí Checkpoint B](CHECKPOINT_B_RESULTS.md)

## 03B.1-FIX — Xác minh offline

Bản 2.0.1 chặn chuỗi nonzero ở ca tái hiện gốc và 22 ca fault injection.
Giữ phân loại SOFTWARE FIX VERIFIED, TIMING BOUND UNVERIFIED và
HARDWARE SAFETY BLOCKED. Tham số 20 ms trong ESP-IDF không đặt trần
độ trễ end-to-end. Chưa thực hiện bất kỳ ca phần cứng T01–T12 nào
với bản 2.0.1. Checkpoint B vẫn NO-GO.
[Phân tích và kiểm thử](DEADLINE_WATCHDOG_FIX.md)
