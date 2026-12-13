# Đặc tả giao thức USB điều khiển v2

115200 baud. Host mở độc quyền pySerial, đọc không chặn, write timeout 20 ms.
Firmware hiện công bố `v:2` và `fw:"doan-drive-2.0"`. Không suy ra phiên bản
đang nạp từ phiên bản của file. Giao thức phục vụ một liên kết USB cục bộ
được kiểm soát, không phải cơ chế xác thực chống thiết bị hoặc publisher giả mạo.

## Framing và handshake

Frame lệnh ASCII phân cách bằng dấu phẩy và kết thúc LF. Giới hạn buffer RX
trên MCU 96 byte (tối đa 95 byte nội dung), frame dở hết hạn 50 ms. Host chỉ
nhận JSON ASCII mỗi dòng, tối đa 768 byte; sau dòng quá dài, bỏ đến LF.
Control byte `!` (ESTOP), `~` (DISARM) và `^` (STOP) có tác dụng ngay khi đọc,
kể cả giữa frame. Chúng chỉ giảm quyền. Không nhận các opcode chuyển động cũ.

| Chiều | Frame | Nghĩa |
|---|---|---|
| Host → ESP32 | `H,2,<challenge>\n` | Challenge uint32 khác 0, MCU tạo session khác phiên trước và yêu cầu dừng khi thay phiên. |
| ESP32 → host | JSON `type:"hello"` | `v,fw,boot,session,challenge,us`. `boot` là ID ngẫu nhiên mỗi boot, `session` do MCU phát mỗi handshake. |
| Host → ESP32 | `P,<session>,<challenge>\n` | Đồng bộ thời gian định kỳ khoảng 2 s, giữ nguyên session và sequence. |
| ESP32 → host | JSON `type:"sync"` | Cùng bố cục với hello, đối chiếu challenge, phiên và boot. |
| Host → ESP32 | `A,<session>,<seq>,<ref_us>\n` hoặc `C,…\n` | ARM hoặc xóa ESTOP/FAULT. Xóa lỗi chỉ về DISARMED. MCU phản hồi trạng thái qua mẫu kế tiếp. |
| Host → ESP32 | `V,<session>,<seq>,<ref_us>,<left>,<right>\n` | Mục tiêu count/s có dấu, quy ước dương là tiến của từng bánh. Không gửi PWM, PI gains hoặc lease trong gói lệnh. |
| ESP32 → host | JSON `type:"sample"` | Xem bảng bên dưới. Nhịp lấy mẫu danh định 20 ms. Bỏ lượt TX khi UART còn gói chờ, nên tần số nhận trên phần cứng cần đo. |

| Field sample | Kiểu và đơn vị |
|---|---|
| `v,boot,session,seq,us,arm_seq` | Số nguyên uint32 theo giới hạn. `v=2`; `boot` và `session` khác 0. `us` là tick phần cứng ESP32 µs. `arm_seq` đối chiếu lệnh ARM được MCU chấp nhận. |
| `left,right` | Counter tích lũy int32, ISR thật tăng trên uint32 và đọc ra signed một cách tường minh. Host tính delta modulo. |
| `imu` | `null` hoặc 6 số hữu hạn, không Boolean. `[ax,ay,az,gx,gy,gz]` theo g và °/s. IMU được đọc tại I²C 0x68, chưa xác định MPU vật lý; cấu hình mặc định chưa mở đường IMU vào EKF. |
| `state,reason` | Giá trị enum đã biết, xác nhận từ firmware. |
| `target,actual` | Cặp trái/phải count/s sau ramp và đo từ delta encoder. |
| `pwm,integral` | Cặp PWM có dấu theo hướng tiến mỗi bánh, ±100 đơn vị driver; cặp tích phân PI. |

## Tuổi dữ liệu và đồng hồ

- Host chỉ nhận HELLO/SYNC khớp challenge và RTT ≤80 ms. Version hoặc tên build
  không khớp làm khóa điều khiển. Bridge dùng mốc MCU ở giữa giới hạn gửi–nhận
  monotonic để tính tuổi tối đa, tính thêm dung sai drift 1000 ppm và 2 ms.
  Chỉ dùng anchor tối đa 6 s. Loại mẫu tuổi tối đa vượt 120 ms, mẫu lệch phiên,
  mẫu trùng hoặc sai thứ tự theo sequence và tick. Heartbeat/telemetry không
  tạo thêm lệnh chạy. Dòng sai loại hoặc lỗi schema không được publish.
- Mốc `ref_us` của lệnh V là tick telemetry đã xác minh tại thời điểm **nhận
  lệnh từ nguồn điều khiển**, trừ tiếp phần tuổi nguồn đã biết. Host giữ nguyên
  mốc đó cho các lượt ramp của cùng một intent. Firmware dùng tick của chính nó
  kiểm tuổi ≤150 ms, sequence mới và hàng rào sau ARM/STOP/clear/disarm. Dữ liệu
  giữ lâu trong UART vẫn hết hạn kể cả nếu sequence và session hợp lệ.
- Reset MCU đổi boot và session. Mất stream >300 ms, lỗi serial hay boot khác
  làm bridge xóa quyền, lease, baseline encoder và yêu cầu handshake. Bản tin
  hợp lệ chỉ khi MCU đồng ý phiên; mở được USB chưa phải connected. Không tự ARM.
- Tick firmware và monotonic được dùng cho các khoảng thời gian. ROS Clock
  dùng riêng để gắn header với `SampleClock`. Giữ thuật toán wrap và re-anchor.
  Khi thấy epoch đổi, bỏ baseline liên quan, không tính một bước odometry qua
  khoảng reset. Tuổi DDS của Twist và lease ROS được kiểm tra bổ sung bằng
  source timestamp của middleware so với system wall time. Nếu bước nhảy
  khiến tuổi ngoài cửa sổ thì từ chối. Deadline điều khiển vẫn độc lập với ROS
  Clock. Adapter executor chỉ dùng API nội bộ của Humble để giữ metadata, cần
  xác minh lại khi đổi distro/RMW.

## Interface ROS

Các topic sensor, odometry, joint, scan và TF giữ nguyên. `/robot/safety_state`
là String JSON transient local, gồm connected, trạng thái/nguồn quyền, lý do
và session. GUI gửi `<request>:<session>:<monotonic_ns>` qua `/robot/command`
cho ARM tay/ROS, xác nhận xóa lỗi và hướng tay. `s` và `disarm` là stop-only.
`/robot/emergency_stop` dùng Bool true reliable. Công cụ đọc calibration chỉ
nhận `/robot/telemetry` v2. Firmware cũ không có handshake sẽ không được ARM.
