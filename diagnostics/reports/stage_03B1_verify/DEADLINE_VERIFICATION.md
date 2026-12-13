# Deadline verification

Đơn vị dưới đây là ms tương đối với reference/điểm nhận lệnh cũ trong
harness. Tick được điều khiển bởi mô hình, thời gian trên bus và cơ
khí thật chưa đo. Hạn 200 ms áp dụng cho việc hết quyền phát PWM.
Báo riêng thời điểm gọi API STOP và thời điểm API trả kết quả/ACK.

| Ca P0, loop vào ở 195 ms | PWM trái / phải bắt đầu | STOP trái bắt đầu→kết thúc | STOP phải bắt đầu→kết thúc |
| --- | --- | --- | --- |
| 2.0, harness gốc dựng lại từ backup | 195 / 210 | 244→259 | 259→274 |
| 2.0.1, harness dựng lại từ backup | chặn / chặn | 195→210 | 210→225 |
| 2.0.2, cùng fixture | chặn / chặn | 195→210 | 210→225 |

Kết thúc các API trong bảng được suy ra từ thời lượng mock cố định 15 ms
mỗi giao dịch, và được xác nhận trực tiếp cho bản mới trong CSV. Bản 2.0
còn đọc MPU 19 ms trước lượt kiểm tiếp theo. Reserve 45 ms chỉ được áp
dụng khi code có cơ hội chạy. Vào vòng ở 195 ms nghĩa là đã tiêu mất 40 ms
kể từ mốc bắt đầu reserve 155 ms. Trong mô hình còn 5 ms, thiếu 25 ms
so với hai giao dịch 15 ms. Không có API nào hoàn thành trước 200 ms
trong ca này. **SOFTWARE STOP TIMING: FAIL trên mô hình late-entry,
giới hạn phần cứng UNVERIFIED.**
[2.0](../../results/stage_03B1_verify/run.YFwjYR/deadline_2.0.log) ·
[2.0.1](../../results/stage_03B1_verify/run.YFwjYR/deadline_2.0.1.log) ·
[2.0.2](../../results/stage_03B1_verify/run.YFwjYR/deadline_2.0.2.log)

## Khe hết hạn mới tại commit V

2.0.1 kiểm watchdog trước xử lý gói thường. Fixture cho thời điểm bắt đầu
phân tích trước 155 ms, chèn preemption tổng hợp đến **201 ms**. Gói V
mới có reference 150 ms nên vẫn đủ mới. Code cũ ghi đè mốc lệnh trước
khi thu hồi phiên chuyển động đã hết hạn, rồi gọi motor ở **201,000 /
201,630 ms**, sau hạn của quyền cũ. Cả hai giao dịch hợp lệ theo mốc
mới sai chỗ. 2.0.2 lấy tick tại commit, kiểm watchdog của quyền cũ với
reserve trước khi lưu V, xóa intent và yêu cầu STOP cả hai nếu cửa sổ
đã đóng. Test giữ V hợp lệ tại 154,999 ms và từ chối gia hạn tại 155/201 ms.
Không tăng watchdog/timeout/reserve và không thêm byte telemetry.
[Trước sửa](../../results/stage_03B1_verify/run.YFwjYR/commit_race_before.log) ·
[Sau sửa](../../results/stage_03B1_verify/run.YFwjYR/deadline_extra.log)

## Ma trận và kịch bản D01–D28

Ma trận 9 mốc vào vòng × 3 độ dài STOP tổng hợp (0,630 / 15 / 20 ms),
cùng kết quả trên 2.0.1 và 2.0.2, gồm **27/27 ca chặn PWM khác 0**,
**14 ca** STOP cả hai hoàn tất trong hoặc đúng hạn và **13 ca**
**FAIL_DEADLINE**. Với STOP 20 ms mỗi bánh, hoàn tất B lần lượt tại
180, 190, 195, 200, 215, 235, 239, 240 và 241 ms cho mốc vào vòng
140, 150, 155, 160, 175, 195, 199, 200 và 201 ms. Ca 160 ms
vừa sát hạn, không có dự phòng trong mô hình này. Bất biến A/B được
test riêng ở actuator tại 134,999/135/199/200/201 ms và sai session.
[CSV kết quả](../../results/stage_03B1_verify/run.YFwjYR/deadline_matrix_2.0.2.csv)

| ID | Bằng chứng | Kết quả |
| --- | --- | --- |
| D01 | F1, PI danh định 20 ms, hai write thành công | PASS_OFFLINE logic |
| D02 | Ma trận 9 mốc | Chặn PWM PASS_OFFLINE; 13 FAIL_DEADLINE của STOP |
| D03 | F2, I²C trái 19 ms, chặn bánh phải | PASS_OFFLINE logic |
| D04 | F3, I²C phải 19 ms đã được bắt đầu trong ngân sách | PASS_OFFLINE logic |
| D05 | F4, MPU định vị giả lập block 60 ms, FAULT | PASS_OFFLINE logic |
| D06 | `mpu_aux`, trì hoãn loop tương đương 175 ms | SYNTHETIC, chặn PWM, STOP cuối 215 ms FAIL_DEADLINE; MPU thật BLOCKED |
| D07 | `mutex`, transaction 19 ms gồm độ trễ giả định 18,37 ms | SYNTHETIC, chặn bánh còn lại; mutex thật BLOCKED |
| D08 | F7 NACK | PASS_OFFLINE logic |
| D09 | F5 timeout | PASS_OFFLINE logic |
| D10 | F8 STOP trái lỗi, ACK cũ khác 0 được giữ | PASS_OFFLINE logic |
| D11 | F9 STOP phải lỗi, ACK cũ khác 0 được giữ | PASS_OFFLINE logic |
| D12 | F10 cả hai STOP timeout, FAULT và khóa chạy | PASS_OFFLINE logic, không ACK |
| D13 | F11 UART TX full | PASS_OFFLINE logic |
| D14 | F12 RX flood, FAULT/CONTROL_TIMING | PASS_OFFLINE logic |
| D15 | HELLO và SYNC tại 154,999 ms | PASS_OFFLINE, HELLO thu hồi phiên, SYNC không gia hạn |
| D16 | F13 ESTOP xuất hiện trong ghi trái | PASS_OFFLINE, chặn ghi phải |
| D17 | F14 ghi trái bắt đầu 120 ms, kết thúc 201 ms | PASS_OFFLINE khóa PWM phải; STOP sau mốc 200 |
| D18–D20 | F15–F17 và kiểm actuator tại 199/200/201 ms | PASS_OFFLINE từ chối phát PWM, thời điểm STOP xem CSV |
| D21 | F18 tick rollover | PASS_OFFLINE logic |
| D22 | F19 tiến trình mới mô hình hóa reset MCU | PASS_OFFLINE logic |
| D23 | F20 đổi session, thử V thuộc session cũ | PASS_OFFLINE logic |
| D24 | F21 PI dt >80 ms | PASS_OFFLINE logic |
| D25 | `cpu`, thời điểm vào loop 195 ms | SYNTHETIC, chặn PWM; STOP cuối 235 ms FAIL_DEADLINE |
| D26 | `network`, tác động scheduling giả định đến 201 ms | SYNTHETIC, chặn PWM; STOP cuối 241 ms FAIL_DEADLINE; reconnect mạng thật UNKNOWN |
| D27 | `sampling`, tác động tổng hợp đến 160 ms | SYNTHETIC, STOP cuối đúng 200 ms; MPU phụ thật BLOCKED |
| D28 | `combined`, loop 199 ms, TX full và STOP trái timeout | SYNTHETIC, FAULT, STOP phải trả 239 ms FAIL_DEADLINE; tải thực BLOCKED |

A/B/C/G xác minh trên đường actuator, state, reset/reconnect và cả gói
V dở dang. D được kiểm bằng HELLO/SYNC và timer watchdog trong harness,
telemetry không gia hạn. E giữ độc quyền điều khiển trong source Robot,
quyền ghi của firmware IoT thật **UNKNOWN**. F thử thất bại STOP, giữ
timeout/lỗi và không báo ACK thành công. H/I ghi completion và ca trễ
riêng trong CSV; giới hạn bus phần cứng chưa chứng minh. J chạy lại toàn
bộ assertion cũ, không sửa fixture lịch sử.
[Fault trace](../../results/stage_03B1_verify/run.YFwjYR/faults.log) ·
[Trace bổ sung](../../results/stage_03B1_verify/run.YFwjYR/deadline_extra.log) ·
[Test CSV](test_verify_evidence.py)
