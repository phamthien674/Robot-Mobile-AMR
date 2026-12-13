# 03B.1 — Quyết định Checkpoint B

**NO-GO.** 33 Hz ở trạng thái đứng yên chưa chứng minh tốc độ vòng
điều khiển khi RUNNING. Lỗi P0 I²C đã tái hiện cho phép một lệnh
khác 0 qua sau thời hạn watchdog. Duy trì ngắt công suất. Không thực
hiện ARM, ESTOP, FAULT, thử động cơ hay nạp firmware trong phiên 03B.1.
[Xác minh logic](HARDWARE_SAFETY_RESULTS.md) ·
[Log P0](../../results/stage_03/03b1.mJaTp6/i2c_deadline.log)

## Các phương án truyền thông

| Phương án | Ổn định, trễ, jitter và độ tin cậy | Tương thích, watchdog, calibration và chi phí |
| --- | --- | --- |
| A. Giữ 115200 | Giữ link đã có hai capture ổn định về phiên/thứ tự, 33 Hz, nhưng jitter 20/40 ms và frame bị cắt khi SYNC còn tồn tại. | Không đổi giao thức, chi phí thấp. Giữ tick/sequence cho calibration. Không xử lý P0. Chọn hiện tại, đánh giá nhịp dữ liệu theo yêu cầu bài đo sau. |
| B. Tăng baud | Có thể giảm serialization/backlog nếu CH343, UART, WSL và Ubuntu Native ổn định ở baud mới. Chưa đo lỗi/latency ở baud mới. | Đổi firmware/bridge/probe đồng loạt, test tương thích và rollback. Wheel Calibration có thể lấy nhiều mẫu hơn. Không xử lý I²C/P0. Hoãn. |
| C. Rút gọn JSON | Ít byte giảm tải, jitter hàng đợi và tác động của SYNC khi dùng chung TX. Với 50 Hz, tối đa lý tưởng 230,4 B/mẫu trước overhead. | Giữ semantic CPR/tick/seq và các trường hiệu chuẩn, schema đổi cần version và test. Chi phí trung bình. Không tự sửa P0. Xem xét khi có yêu cầu định lượng. |
| D. Tách deadline control và telemetry | Ưu tiên ngăn work telemetry trì hoãn STOP, giảm jitter điều khiển nếu bounded I/O. Cần xác minh lock, bus chung và STOP khi có lỗi. | Có thể giữ wire v2. Chi phí cao hơn, có thể preserve snapshot/tick cho calibration; cần đo lại tương quan encoder, PWM, IMU. Ưu tiên đường deadline và ngắt độc lập để đóng P0. |

33 Hz hữu dụng cho quan sát trạng thái với cấu hình hiện tại. Mức phù
hợp với Wheel Calibration và yêu cầu jitter đầu-cuối còn cần xác định
theo bài đo. Không chọn baud mới chỉ để đạt 50 Hz.
[Phân tích UART](TELEMETRY_PERFORMANCE.md)

## Trình tự 03B.2 sau khi đóng P0 và có phê duyệt

Trước khi cấp công suất, xác minh bản sửa bằng harness có trễ/lỗi bus,
xác nhận đúng firmware trên robot và ngưỡng trễ dùng để nghiệm thu.
Người dùng phải xác nhận robot kê chắc, hai bánh chủ động rời sàn,
khu vực bánh trống, nguồn đúng điện áp, phương tiện ngắt công suất
độc lập đã kiểm tra và người vận hành đứng sẵn để ngắt. Xác nhận
riêng trước ARM/ESTOP/FAULT trên phần cứng và trước thử có chuyển động.

| Bước | Phép thử và bằng chứng cần ghi |
| --- | --- |
| 1 | Boot với MKE-M18 có nguồn sau khi qua cổng. Đối chiếu ACK và đầu ra an toàn của cả hai kênh trước/sau reset. |
| 2 | ARM với target 0, kiểm arm_seq, target/PWM và đầu ra điện hai bánh. |
| 3 | DISARM từ ARMED/target 0, xác minh thu hồi quyền và phản hồi state. |
| 4 | ESTOP Lock ở target 0, thử khóa qua HELLO và clear về DISARMED. |
| 5 | Sau các bài không chuyển động, thử watchdog ở tốc độ thấp đã được duyệt. Dừng refresh V và ghi mốc last V/ref và deadline theo MCU. |
| 6 | Giám sát STOP và đầu ra của từng kênh. Đo thời gian driver ngừng cấp công suất và bánh dừng riêng biệt. |
| 7 | Kiểm mất kết nối và reconnect bằng mock hoặc điều kiện an toàn được phê duyệt; kiểm phiên, lease, latch và PWM, không tự ARM. |
| 8 | Kiểm lỗi encoder bằng mô phỏng/trình phát xung cô lập và harness; không kẹt bánh thật, không rút dây khi có công suất. |
| 9 | Đồng bộ trace UART/I²C với đo điện và camera/tốc kế. Báo riêng (a) deadline đến firmware yêu cầu STOP từng bánh, (b) mốc ngừng công suất, (c) mốc cơ học. Thiếu thiết bị đo thì mục vật lý BLOCKED. |

Dừng từng bài nếu có chuyển động ngoài ý muốn hoặc không đáp ứng
thời hạn, dùng ngắt công suất độc lập. Hiện tại phép đo 120 giây chỉ
được thực hiện với công suất ngắt và cổng ESP32 được xác nhận lại;
quy trình có trong báo cáo hiệu suất. Chưa thay đổi baudrate, nạp
firmware, đưa MPU chưa xác minh vào EKF hoặc hiệu chuẩn bánh.

## 03B.1-FIX — Kết quả mới

**NO-GO được giữ.** Bản 2.0.1 đã biên dịch và đạt ca tái hiện cùng
22 ca fault injection. Chưa nạp. Giới hạn dừng phần cứng, fallback
I²C ESP-IDF và đường ngắt công suất độc lập vẫn là điều kiện nghiệm
thu. Không cấp công suất theo kết quả mock.
[Báo cáo bản sửa](DEADLINE_WATCHDOG_FIX.md)

## 03B.1-VERIFY đầy đủ — firmware 2.0.2

**NO-GO cho cấp công suất và chuyển động.** 2.0.2 chặn việc gia hạn
quyền đã hết hạn khi parser V bị ngắt lịch. Build và regression offline
đạt. Ma trận vẫn ghi 13/27 ca vi phạm thời hạn hoàn tất STOP; I²C
WCET, timing vật lý, ngắt độc lập và hệ thống Robot–IoT đồng thời
chưa xác minh. Firmware hiện tại UNKNOWN. Bản 2.0.2 chưa được nạp.
[Deadline](../stage_03B1_verify/DEADLINE_VERIFICATION.md) ·
[Tiêu chí cổng B](../stage_03B1_verify/INDEPENDENT_MOTOR_CUTOFF_REQUIREMENTS.md)

## 03B.1-HW-TEST — dừng trước A2

**NO-GO giữ nguyên.** Không thấy USB trong phiên WSL2 hiện tại.
Chưa qua A2, chưa đọc flash, chưa phê duyệt FLASH, chưa đo H01–H08.
Firmware runtime, I²C/STOP timing và independent cutoff chưa xác minh.
Không có phép thử điện hoặc cơ, không cấp công suất.
[Hồ sơ readiness](../stage_03B1_hw_test/HARDWARE_SAFETY_READINESS.md)

## 03B.1-HW-TEST — A2 đã đọc và verify backup

**NO-GO giữ nguyên.** Terminal Ubuntu thật đọc/verify trọn app0. Boot
metadata khớp 03A và chọn app0, nhưng ảnh hiện tại UNKNOWN_IMAGE, chưa
xác minh runtime, nguồn IoT, ngắt độc lập hoặc timing thật. Chưa cấp
quyền FLASH. Không cấp công suất, không gửi lệnh ứng dụng/chuyển động.
[Readback và recovery](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md)

## Rà soát recovery Robot–IoT trước FLASH

**Checkpoint B NO-GO.** Không có firmware mới, ghi flash hoặc timing mới.
App0 backup vẫn PASS_HARDWARE; ảnh UNKNOWN_IMAGE. Phát hiện nhánh xóa
NVS trong khởi động Arduino Core 2.0.17 của ứng viên 2.0.2, cần bảo toàn
NVS trước khi đổi app. IoT/wiring, cutoff và bảo toàn toàn hệ thống chưa
xác minh. Deployment NOT READY, chưa mở checkpoint ghi.
[Registry](../../firmware_registry/FIRMWARE_REGISTRY.md) ·
[Recovery](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md)

## 03B.1-HW-TEST · Audit source IoT · 2026-12-05

**NO-GO**. App0 A2 PROBABLE_SOURCE_MATCH ở lớp source IoT, chưa xác minh
runtime. Đấu nối hai MPU chưa xác minh, source dùng chung địa chỉ 0x68 và
GPIO8/9. STOP timing mô phỏng FAIL 13/27 và chưa có bằng chứng ngắt công
suất độc lập. Firmware deployment NOT READY, chờ bảo toàn NVS và duyệt
ghi riêng. Không có mẫu timing hoặc thử chuyển động mới.
[Audit Robot–IoT](../stage_03B1_hw_test/ROBOT_IOT_SOURCE_ANALYSIS.md).

## 03B.1-HW-TEST · MPU chính Robot 0x69

**NO-GO.** Robot 2.0.3 build offline thành công và phân MPU theo mục tiêu
0x68 IoT / 0x69 Robot. Chưa xác minh AD0 và danh tính vật lý. Bridge
2.0.3 chỉ monitor. Ma trận STOP vẫn vi phạm hạn 13/27; cutoff độc lập
chưa được xác minh. Checkpoint NVS và Checkpoint FLASH chưa được duyệt.
[Kiểm thử và triển khai](../stage_03B1_hw_test/MAIN_IMU_ADDRESS_CHANGE.md).

## 03B.1-HW-TEST · Pha A offline

**NO-GO giữ nguyên.** Không có bằng chứng phần cứng mới, không mở Serial,
không đọc/ghi flash. Bước 0 xác nhận không drift (44/44 checksum, binary
2.0.3, backup app0). Người dùng hoãn đọc NVS và chọn chỉ làm phần offline.
Kế hoạch FLASH 2.0.3 đã soạn nháp nhưng vẫn NOT_AUTHORIZED. Blocker không
đổi: 13/27 ca STOP, timing/I²C thật, ngắt công suất độc lập, danh tính MPU,
NVS chưa backup, runtime UNKNOWN.
[Báo cáo Pha A](../stage_03B1_hw_test/PHASE_A_OFFLINE_READINESS.md)

## 03B.1-HW-TEST · NVS backup · 2026-12-05T16:45+07:00

**NO-GO giữ nguyên.** Người dùng phê duyệt chỉ đọc NVS; đã backup
`0x9000 + 0x5000` (20.480 B, SHA256 `9b863da2…6486b`), đọc hai lần giống
nhau, `verify_flash` OK, app0 recheck không đổi. Loại một blocker
"NVS backup pending". Còn lại: runtime UNKNOWN, I²C/STOP timing thật chưa
đo (13/27 ca mô phỏng FAIL), ngắt công suất độc lập chưa xác minh, danh
tính vật lý hai MPU chưa xác minh. FLASH NOT_AUTHORIZED.
[Chi tiết](../stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md)

## Thử trên giá · firmware 2.0.7 · 2026-12-06 15:24 — PASS_HARDWARE_BENCH

Xe kê, bánh không chạm đất; ngắt công suất = rút giắc pin 3S (chỉ chấp nhận cho thử trên giá).
Công cụ `tools/bench_motor_test.py`, 0,08 m/s (177 counts/s), PWM đỉnh 26 %.
Bằng chứng: `diagnostics/results/bench_motor.20261206_152415` (samples, host_io, result).

| Sự kiện | Đổi trạng thái / PWM0 / ACK0 (ms) | Bánh dừng (ms) |
|---|---|---|
| Watchdog ×3 (từ tham chiếu lệnh cuối) | 160,5 · 160,2 · 160,1 | 240,6 · 240,2 · 200,2 |
| STOP `^` ×3 | 63,6 · 60,2 · 59,2 | 143,7 · 140,2 · 99,2 |
| DISARM `~` ×3 | 59,3 · 54,8 · 62,9 | 99,4 · 134,8 · 103,0 |
| ESTOP `!` ×3 | 64,7 · 74,9 · 42,9 | 144,7 · 155,0 · 123,0 |

Khóa ESTOP (A/V bị bỏ qua), sau `C` về DISARMED và V không tự chạy: PASS. I²C động cơ ≤ 764 µs,
IMU ≤ 1712 µs, 0 CONTROL_TIMING, 0 lỗi I²C. Lệnh V cách nhau ≤ 56 ms và telemetry ≤ 44 ms khi RUNNING.

Lịch sử trong ngày: 14:44 (2.0.5) bánh không quay — PWM % gửi thẳng vào trường 0–255 ⇒ 2.0.6;
15:01 (2.0.6) FAULT ct=3 race backlog Serial ⇒ 2.0.7; 15:18 (2.0.7) watchdog khi vẫn gửi V (lệnh mất,
nghi P/V tới sát nhau, firmware giữ 1 dòng chờ) ⇒ công cụ giãn dòng 15 ms, không SYNC khi đang chạy.

**Quyết định: Checkpoint B chuyển động vẫn NO-GO.** Còn mở: ngắt công suất độc lập cho chạy trên sàn;
firmware bỏ dòng lệnh thứ 2 khi đang có dòng chờ (bridge chưa giãn dòng); treo bus I²C sau reset;
tự hết xung MKE-M18 khi không có STOP phần mềm chưa đo; danh tính MPU chỉ LIKELY.

## Kiểm tra lại · 2026-12-06

**NO-GO chuyển động.** 15/15 nhóm regression offline và 23/23 ca bench tool đạt. Ma trận STOP vẫn có 13/27 ca vi phạm hạn. Chưa có đo điện hoặc kiểm cutoff mới. [Preflight và log](../preflight/SYSTEM_CONSISTENCY_CHECK_CHECKPOINT_B_RECHECK_20261206.md)
