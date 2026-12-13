# Nhiệm vụ 01 — Audit an toàn điều khiển

Mức độ là mức ưu tiên kỹ thuật trước thử xe. **CRITICAL** có thể làm mất khả năng
dừng, **HIGH** có thể gây chuyển động ngoài dự kiến, **MEDIUM** làm suy giảm
độ tin cậy hoặc quan sát, **LOW** chủ yếu làm tăng công sức chẩn đoán. Kết luận
về động cơ và driver thực tế chỉ là phân tích nguy cơ nếu chưa có bằng chứng đo.

## Ma trận tình huống lỗi

| # | Tình huống | Bảo vệ đã có và bằng chứng | Rủi ro còn lại và đề xuất |
|---|---|---|---|
| 1 | Mất USB | Bridge `drop()` xóa target, retry 1 s, ghi `s` khi mở lại. Firmware PI hết hạn 200 ms; bench cũng có heartbeat 200 ms. Đường PWM trực tiếp gửi xung 300 ms. Mock xác nhận reconnect ghi stop trước. `usb_bridge:77–94,168–185`, `robot_drive.ino:97–104,204–243`. | **HIGH.** Chưa đo thời gian motor dừng. Lease tồn tại qua reconnect, không có ID phiên. Thu hồi quyền, đòi dữ liệu mẫu mới và đo dừng khi rút USB tại giá thử trong nhiệm vụ có phép. |
| 2 | Mất Wi-Fi | Không thấy đường điều khiển Wi-Fi trong firmware hoặc bridge. USB là đường đã triển khai. | **MEDIUM, điều kiện tương lai.** Chỉ thêm Wi-Fi sau khi có watchdog cục bộ, ID phiên và nguồn sở hữu lệnh rõ ràng. Không công bố failover hiện có. |
| 3 | Mất `cmd_vel` | Bridge hết hạn lệnh sau 200 ms; firmware PI hết hạn 200 ms tính từ lệnh cuối nó nhận. Mock xác nhận stop phía host. `usb_bridge:137–153,181–187`, `robot_drive.ino:223–229`. | **HIGH.** Timer host lên lịch qua ROS clock; độ trễ executor/nối tiếp/I²C chưa đo. Không suy ra 200 ms là giới hạn dừng cơ khí. |
| 4 | GUI treo/đóng | GUI dừng khi nhả phím, mất focus, telemetry cũ hoặc đóng; heartbeat tay khoảng 95 ms và lease Nav khoảng 100 ms. `gui/qt_robot_panel.py:331–380,424–435,485–491`; `gui/navigation_panel.py:176–204`. | **HIGH.** Nếu GUI treo thì stop tức thì phụ thuộc timeout bridge/firmware; mất bản tin stop BEST_EFFORT vẫn có thể xảy ra. Kiểm tra cưỡng bức trong bench được cấp phép. |
| 5 | ESP32 reset | `setup()` cố gửi stop hai kênh. Bridge tái đặt baseline khi phát hiện epoch tick mới. `robot_drive.ino:246–256`; `usb_bridge:204–210`. | **HIGH.** Không có cờ boot/session, lệnh còn đệm có thể đến sau reset, ACK stop khi startup bị bỏ qua và hệ I²C có thể lỗi. Chỉ arm sau stop xác nhận và handshake mới. |
| 6 | Encoder ngừng phản hồi | Giới hạn PWM và watchdog lệnh vẫn chạy; encoder không đổi không làm bridge coi telemetry là chết. `robot_drive.ino:111–121,230–243`; `usb_bridge:226–234`. | **HIGH.** Encoder ngắt dây có thể làm PI tiếp tục đẩy công suất. Thêm chẩn đoán encoder, thời gian cho phép khởi động và dừng giữ trạng thái khi mất phản hồi. |
| 7 | Motor kẹt | PI chống tích lũy khi bão hòa và giới hạn đầu ra, chưa có stop theo stall hoặc đo dòng trong code. `robot_drive.ino:107–122,223–243`. | **HIGH.** Một bên có thể vẫn quay trong khi bên kia kẹt; cần phát hiện lệch, giới hạn thời gian/dòng và dừng cả hai kênh. |
| 8 | Serial sai định dạng | C++ từ chối nhiều lệnh PI lỗi bằng `sscanf`/finite; `s` hủy frame đang gom. Host loại JSON lỗi và bộ đệm chưa kết dòng >1024 byte. Mock phát hiện hai lỗi schema. `robot_drive.ino:148–157,272–338`; `usb_bridge:190–224`. | **HIGH.** Không có CRC/version/sequence, timeout riêng cho frame dở hoặc trạng thái kết nối xác thực. Khoảng int32 và kiểu từng trục IMU cần kiểm tra chặt. |
| 9 | Lệnh vượt giới hạn | Twist giới hạn vx −0,10…0,20 m/s và wz ±0,70 rad/s; tốc độ bánh tối đa 0,25 m/s trong nhánh PI. Sườn 0,35 m/s² và 0,45 rad/s². Firmware PI giới hạn effort ±100 đơn vị điều khiển, bench ≤255. `usb_bridge:143–166`; `robot_drive.ino:111–121,184–190`. | **HIGH.** Nhánh tay `F` dùng 255 và bỏ qua ramp/PI. Firmware chấp nhận mục tiêu/gain hữu hạn nhưng chưa có giới hạn vận tốc/gain cứng. Chưa xác nhận đơn vị và đáp ứng PWM của driver. |
| 10 | Hai nguồn điều khiển | Bridge ưu tiên lệnh tay bằng cửa sổ 250 ms, lease cho Twist khi launch chính bật yêu cầu. pySerial mở độc quyền trong các đường vận hành. `usb_bridge:96–153,173–175`. | **HIGH.** Twist không có định danh publisher/sở hữu; hai publisher hợp lệ có thể thay thế nhau. Bridge chạy trực tiếp mặc định không bắt lease. Cần arbitration rõ nguồn, mode, timeout và quyền ưu tiên stop. |
| 11 | Timestamp/dt bất thường | Hardware tick cho odometry, monotonic cho timeout, SampleClock re-anchor; test wrap/reset và +2,760 s. `sample_clock.py:12–59`; `usb_bridge:204–210,259–296`. | **HIGH.** Timer host phụ thuộc ROS clock và mẫu đệm cũ có thể làm mới `last_sample`. Firmware không kiểm tra dt PI tối đa ngoài watchdog lệnh. Tách clock an toàn và thêm guard tuổi mẫu. |
| 12 | Lease hết hạn | Khi đang chạy nguồn Nav và yêu cầu lease bật, `poll()` gửi stop; revoke false cũng gọi stop. Mock đã xác nhận. `usb_bridge:132–145,181–185`. | **HIGH.** Lease cũ giữ qua drop và có thể còn hiệu lực nếu phiên mới được tái lập trước lúc hết hạn. Trong reconnect thông thường có nghỉ 1 s, dài hơn 250 ms, nên test này xác nhận state chưa thu hồi chứ chưa chứng minh resume thực tế. |
| 13 | Mất LiDAR khi điều hướng | GUI đọc freshness bằng monotonic, yêu cầu scan/odom/wheel mới dưới 1 s và TF hợp lệ. Khi Nav2 không còn sẵn sàng, dừng Nav, revoke lease và gửi stop. `gui/map_panel.py:57–76`; `gui/navigation_panel.py:167–204,243–255`. | **HIGH.** Bridge không giám sát scan trực tiếp; an toàn phụ thuộc GUI và nguồn lease. Bản tin cũ vẫn tới callback có thể coi là mới; cần đối chiếu tuổi header và fail closed khi mất freshness. Chưa chạy SLAM/Nav2 trong audit. |

## Điểm chặn trước thử động cơ

- **CRITICAL — DỪNG KHẨN trong GUI là dừng phần mềm.** `emergency_stop()` gọi
  `navigation.stop_all()`, rồi revoke và gửi `s`. Firmware `stopSpeed()`
  chỉ xóa mode/integral và thử gửi stop. Không có khóa giữ trạng thái trong
  MCU, xác minh công suất đã ngắt, hoặc bằng chứng về dừng khẩn phần cứng.
  Lần sau cần thiết kế stop giữ trạng thái, đường ngắt công suất độc lập và
  reset/arm có chủ ý trước khi dùng trên sàn.
- Xác nhận sketch/bản build đang nạp, phản ứng MKE-M18 khi mất heartbeat, mất
  I²C và MCU reset, và thời gian dừng đo được. Điều kiện thử được phép sau
  Nhiệm vụ 01 gồm bánh nhấc khỏi sàn, vùng thử kiểm soát, ngắt công suất
  khả dụng và có người giám sát. Chỉ chạy sau khi có phê duyệt thử phần cứng.
- Xác nhận hai encoder/motor gắn đúng bên, loại bỏ khả năng đọc nhầm MPU IoT,
  đặt ngưỡng phát hiện stall và giới hạn từng mode trước khi test công suất.
  Mã `F` và các công cụ bench có thể bypass PI; không dùng làm bài test mặc định.

Không thay đổi gì ở firmware, driver, NTP hoặc URDF trong lượt audit. Các kết
quả mock chỉ xác nhận quyết định phần mềm và byte được ghi vào transport giả.
