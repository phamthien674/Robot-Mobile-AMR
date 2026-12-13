# 03B.1 — Hiệu suất UART và telemetry

Nguồn đo là capture 60 giây (1.980 mẫu) và reconnect 5 giây (165 mẫu),
ESP32-S3 v2 ở DISARMED, công suất ngắt. Probe sử dụng cùng parser và logic
freshness với bridge, dùng polling riêng. Tần số đọc, chấp nhận và publish
thực tế của node ROS 2 usb_bridge là **UNKNOWN**. Bridge có timer steady
10 ms, đọc tối đa 4.096 byte mỗi lượt, lọc giao thức và timestamp rồi mới
publish. Capture 120 giây **BLOCKED** do chưa tái xác nhận nguồn/cổng và
phiên Codex thiếu thiết bị USB.
[USB](../../results/stage_03/03b1.mJaTp6/usb_access.log) ·
[Bridge](../../../src/robot_bringup/scripts/usb_bridge#L312) ·
[Protocol v2](../stage_02/PROTOCOL_SPECIFICATION.md)

## Ngân sách đường truyền

Build 03A dùng Arduino ESP32 core 2.0.17 và USB CDC On Boot tắt, nên
`Serial` là HardwareSerial. ESP32 và pySerial dùng 115200 8N1.
Mỗi byte chiếm 10 bit và trần một chiều là **11.520 byte/s**.
Sketch định dạng JSON bằng `snprintf` rồi `Serial.write` từng đoạn
tối đa 64 byte nếu FIFO báo còn chỗ. Core mặc định không cấp TX ring,
dùng FIFO phần cứng. Chưa đo thời gian CPU của snprintf/write. Thời gian
truyền trên dây theo số byte, 64 byte khoảng 5,56 ms. Đây là thời gian
tuần tự hóa, còn thời gian gọi write phụ thuộc FIFO, lock và driver.
[Build](../../results/stage_03/board_details.log) ·
[TX](../../../firmware/robot_drive/robot_drive.ino#L112)

| Đại lượng | 60 giây | Reconnect 5 giây |
| --- | ---: | ---: |
| JSON mẫu min / mean / max, gồm LF | 290 / 292,60 / 294 B | 294 / 294,15 / 295 B |
| Băng thông mẫu được chấp nhận | 9.655,9 B/s | 9.707,0 B/s |
| Mẫu + HELLO/SYNC gồm LF mở đầu, mức sử dụng tối thiểu tính được | 9.716,3 B/s, 84,34% | 9.780,4 B/s, 84,90% |
| Trần mẫu lý thuyết bỏ overhead, theo kích thước trung bình | 39,37 Hz | 39,16 Hz |
| Nhu cầu ở 50 Hz, chỉ mẫu, theo kích thước trung bình | 14.630,1 B/s, 127,0% | 14.707,6 B/s, 127,7% |

Kích thước trên được tái dựng từ giá trị thực nhận và đúng định dạng ASCII
của firmware gồm số chữ số theo trường. Capture cũ lưu JSON đã parse và
không lưu byte thô. Băng thông kể trên bỏ phần frame hỏng, boot text và
byte chưa hoàn chỉnh ở ranh giới capture. Mức sử dụng toàn bộ đường dây
là UNKNOWN. Kích thước cũng có thể tăng khi bánh chạy và bộ đếm dài hơn.
[CSV 60 giây](../../results/stage_03/03b1.mJaTp6/telemetry_03a.ZUAocX.csv) ·
[CSV reconnect](../../results/stage_03/03b1.mJaTp6/reconnect_03a.I2sIMh.csv)

Một mẫu dài 292,60 B cần khoảng **25,40 ms** trên dây. Scheduler thử
telemetry mỗi 20 ms và bỏ lượt nếu còn phần chưa xếp vào UART. Không xếp
hàng nhiều sample. Trong 1.979 khoảng giữa các tick của mẫu hợp lệ, 976
gần 20 ms, 988 gần 40 ms, 15 gần 60 ms. Định lượng này phù hợp với ngân
sách UART và cơ chế bỏ lượt TX; FIFO cũng có thể đồng thời chứa phần
đuôi của mẫu trước. I²C và scheduling có thể góp phần thêm jitter, chưa
đo được đóng góp riêng. 33 Hz là tần số mẫu probe chấp nhận, không phải
tần số PI hay đo trực tiếp loop.
[Firmware](../../../firmware/robot_drive/robot_drive.ino#L133)

## Chu kỳ và độ trễ

| Thành phần | Thiết kế | Kết quả đo thật |
| --- | --- | --- |
| PI | Chạy khi RUNNING, khoảng cách lần cập nhật ≥20 ms, danh định tối đa khoảng 50 Hz. Dùng delta micros modulo uint32. `dt=0` hay `dt>80 ms` trong Safety.step gây FAULT nếu watchdog chưa dừng trước. | Không chạy PI trong capture DISARMED. Tần số RUNNING **UNKNOWN**. |
| Encoder | Xung cạnh lên/xuống kênh A bằng ISR, không có tần số poll cố định. Snapshot tốc độ mỗi ≥20 ms, snapshot telemetry riêng khi được xếp mẫu. | Hai counter đều 0. Số lần thực thi snapshot tốc độ **UNKNOWN**. |
| MPU | Một đọc burst 14 byte mỗi lần telemetry qua cửa TX và IMU sẵn sàng. Tick sample chụp trước I²C. | 1.980 mẫu hợp lệ đều có IMU, ít nhất 33 đọc thành công/s ở cửa sổ 60 giây. Tần số truy cập bus và ODR nội bộ **UNKNOWN**. |
| TX / bridge | Lượt thử TX tối đa 50 Hz. Bridge poll danh định 100 Hz; dt joint/odom từ tick MCU, không từ khoảng cách ROS Clock. SampleClock tái neo timestamp khi clock hoặc epoch đổi. | Probe nhận khoảng 33,87 dòng không rỗng/s gồm mẫu và reply. Chấp nhận 33,0 mẫu/s theo nhịp tick. Tần số bridge/ROS 2 **UNKNOWN**. |

Ở I²C 100 kHz, giới hạn lý tưởng từ bit clock khoảng 1,53 ms cho
MPU (17 byte có ACK) và 0,63 ms cho mỗi lệnh motor (7 byte có ACK),
chưa cộng START/STOP, driver và clock stretching. Wire đặt 20 ms cho
mỗi giao dịch. Với repeated START, Arduino Wire gom write/read thành
một lệnh đồng bộ trong `requestFrom`. Lock HAL có thể chờ vô hạn nếu có
tranh chấp, và thời gian thực tế của transaction/watchdog **UNKNOWN**.
[Sketch](../../../firmware/robot_drive/robot_drive.ino#L298) ·
[SampleClock](../../../src/robot_bringup/scripts/sample_clock.py) ·
[Watchdog](HARDWARE_SAFETY_RESULTS.md)

## Thống kê khoảng cách mẫu

Đơn vị ms, percentile nội suy tuyến tính, jitter báo bằng độ lệch chuẩn
tổng thể của interval. Cột host là thời điểm probe đọc/parse, có thể
gồm ảnh hưởng USB/IP, OS và polling. Hiệu hai interval là biến thiên bổ
sung phía host, không phải độ trễ truyền tuyệt đối.

| Capture | Clock | Min | Mean | Median | Std dev | P95 | P99 | Max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 giây | ESP32 | 19,999 | 30,304 | 40,004 | 10,302 | 40,034 | 40,049 | 60,617 |
| 60 giây | Host | 11,463 | 30,305 | 41,289 | 12,821 | 46,657 | 47,045 | 67,911 |
| 60 giây | Host trừ ESP32 | -8,540 | 0,001 | 1,284 | 3,250 | 6,608 | 6,866 | 7,897 |
| Reconnect | ESP32 | 19,999 | 30,260 | 40,004 | 10,243 | 40,032 | 40,045 | 60,028 |
| Reconnect | Host | 15,738 | 30,281 | 37,097 | 12,381 | 42,676 | 44,544 | 58,000 |

| Capture | Dòng tổng | Sequence thiếu | Frame lỗi | Trùng | Sai thứ tự | Stale/tương lai | Reset | Đổi phiên giữa capture |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 giây | 2.032 | 22 | 22 | 0 | 0 | 0 | 0 | 0 |
| Reconnect | 172 | 2 | 4 | 0 | 0 | 0 | 0 | 0 |

Reconnect chủ động đổi session khi HELLO với cùng boot. Cả 22/22
và 2/2 khoảng thiếu sequence có tick SYNC bên trong. Firmware có thể
ghi đè phần còn lại của telemetry khi SYNC đến và chèn LF để kết
thúc frame dở. Đó là cơ chế phù hợp với bằng chứng; nguyên nhân của
từng frame bị loại trong 4 frame reconnect vẫn **UNKNOWN**, nhất là
chênh lệch 4 frame lỗi so với 2 sequence thiếu. Không có raw bytes
cho hai capture cũ. Probe chẩn đoán nay ghi số byte thực nhận và
hex của frame lỗi nằm trong giới hạn buffer.
[Thống kê máy đọc](../../results/stage_03/03b1.mJaTp6) ·
[Logic reply](../../../firmware/robot_drive/robot_drive.ino#L124)

## Tái lập phép đo 120 giây

Chỉ thực hiện sau khi người dùng xác nhận lại công suất ngắt vật lý và
cổng ESP32 đúng thiết bị, rảnh. Dùng Ubuntu có USB thật. Probe chỉ gửi
HELLO/SYNC. Nếu probe báo trạng thái khác DISARMED hoặc PWM khác 0,
dừng và giữ công suất ngắt.

```bash
cd ~/DoAn_Robot
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
readlink -e "$esp"
fuser -v "$(readlink -e "$esp")"
# Chỉ chạy tiếp khi đã xác nhận nguồn ngắt và cổng đúng, không có tiến trình giữ cổng.
r=$(mktemp -d "$PWD/diagnostics/results/stage_03/telemetry_03b1.XXXXXX")
python3 -B diagnostics/reports/stage_03/probe_esp32.py --motor-power-off --seconds 120 \
  >"$r/probe.jsonl" 2>"$r/probe.stderr"
status=$?
printf 'probe\t%s\n' "$status" >"$r/exits.tsv"
if test "$status" -eq 0; then
  python3 -B diagnostics/reports/stage_03/analyze_telemetry.py "$r/probe.jsonl" "$r/samples.csv" >"$r/metrics.json"
fi
printf '%s\n' "$r"
```
