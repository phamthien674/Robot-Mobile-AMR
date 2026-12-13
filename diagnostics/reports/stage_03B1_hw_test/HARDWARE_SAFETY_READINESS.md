# Hardware safety readiness

| Điều kiện | Quyết định |
| --- | --- |
| Workspace/source/binary | PASS_OFFLINE, không thay đổi firmware hoặc cấu hình. |
| Firmware deployment | NOT READY, A2/USB/readback/recovery và phê duyệt FLASH còn thiếu. |
| Robot–IoT | UNKNOWN, chưa xác minh runtime và hai MPU. |
| Hardware timing | BLOCKED, không có mẫu mới. |
| Software STOP timing | FAIL trong mô hình 13/27 ca lịch sử, WCET ngoài mô hình UNKNOWN. |
| Electrical STOP | BLOCKED, chưa đo và công suất không được cấp trong nhiệm vụ. |
| Mechanical STOP | BLOCKED, ngoài phạm vi lần này. |
| Independent cutoff | BLOCKED, chưa xác minh ngắt tay hoặc ngắt tự động độc lập, hành vi MKE-M18 khi bus mất/reset, timeout nội bộ hay đường enable/disable. |
| Checkpoint B | **NO-GO**. |

ACK STOP và PWM logic bằng 0 không xác nhận ngừng cấp điện. ESTOP phần mềm
và watchdog không thay ngắt công suất độc lập. Không cấp motor power và không
mở đường chuyển động đã chặn. Tiếp tục ở kiểm kê và xác nhận A2; nếu lại
BLOCKED, dừng trước mọi Serial/reset. Checkpoint FLASH cần phê duyệt riêng
sau khi biết firmware thực, slot, backup và tác động tới IoT.
[Yêu cầu cutoff đã phân tích](../stage_03B1_verify/INDEPENDENT_MOTOR_CUTOFF_REQUIREMENTS.md)

## Rà soát trước FLASH

2.0.2 phù hợp về dung lượng app0, nhưng Core 2.0.17 có nhánh xóa
NVS khi khởi động. Chưa phê duyệt đọc bổ sung NVS/SPIFFS, chưa xác minh
nguồn IoT và chưa đủ điều kiện xin FLASH. Ngắt độc lập, STOP timing,
mạch nguồn và nguồn MPU vẫn chưa xác minh. Không cấp công suất.
[Phạm vi bảo toàn](FIRMWARE_READBACK_AND_RECOVERY.md)

## Sau audit IoT source · 2026-12-05

ROBOT-IOT COMPATIBILITY PARTIAL (so source); phần cứng BLOCKED. Source IoT
có đường điều khiển motor qua HTTP riêng với timeout 550 ms, không dùng
handshake hoặc safety gate Robot. Cả hai dùng bus GPIO8/9 và MPU 0x68.
Không chạy hai controller hoặc dùng IMU chưa định danh cho EKF. Timing
phần cứng, ngừng cấp điện, dừng cơ học và cutoff độc lập vẫn BLOCKED.
Checkpoint B NO-GO. [Audit source](ROBOT_IOT_SOURCE_ANALYSIS.md).

## Pha A offline · 2026-12-05T16:25+07:00

Không có thay đổi trạng thái an toàn. Người dùng chưa duyệt đọc NVS nên
không mở cổng; không cấp công suất. Bước 0 không thấy drift; binary 2.0.3 và
backup app0 khớp checksum. Kế hoạch FLASH đã soạn nháp, vẫn NOT_AUTHORIZED.
Software STOP vẫn FAIL 13/27; electrical/mechanical STOP và independent
cutoff BLOCKED. Overlay ROS mặc định chưa build lại theo source 2.0.3 → không
dùng để chạy. [Báo cáo Pha A](PHASE_A_OFFLINE_READINESS.md) ·
[Kế hoạch FLASH nháp](FLASH_PLAN_2_0_3_DRAFT.md)

## NVS backup · 2026-12-05T16:45+07:00

NVS `0x9000 + 0x5000` đã backup và verify (`nvs.20261205_164546`, SHA256
`9b863da2…6486b`, đọc 2 lần giống nhau); app0 recheck không đổi. Đây là
điều kiện **bảo toàn dữ liệu**, không phải điều kiện an toàn chuyển động:
electrical/mechanical STOP, independent cutoff, I²C timing thật và STOP
deadline (13/27 ca mô phỏng FAIL) giữ nguyên. Checkpoint B **NO-GO**;
FLASH vẫn NOT_AUTHORIZED. Không cấp công suất.
[Chi tiết](FIRMWARE_READBACK_AND_RECOVERY.md)
