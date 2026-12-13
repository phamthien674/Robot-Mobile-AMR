# Lịch sử baseline

## 0001 · STEP-0 · 2026-12-05

Khởi tạo từ phép audit 14:46 +07:00. Lưu riêng source, artifact 03B.1-FIX,
firmware 03A quan sát lần cuối, rebuild offline và overlay ROS đã kiểm.
Checkpoint B NO-GO. Tình trạng IoT, firmware đang chạy và wiring thực tế
giữ UNKNOWN/BLOCKED.
[Bằng chứng](../reports/preflight/SYSTEM_CONSISTENCY_CHECK_step0_20261205_144613.md) ·
[Snapshot](history/0001_step0_20261205_144613.yaml)

## 0002 · 03B.1-VERIFY · 2026-12-05

Cập nhật nhiệm vụ, bằng chứng regression mới và trạng thái preflight.
Checksums source, firmware artifact và backup khớp. Kết quả build đã lưu
tiếp tục áp dụng cho source khớp manifest. Giữ nguyên trạng thái firmware thật,
wiring, IoT, calibration và quyết định Checkpoint B.
[Báo cáo](../reports/stage_03/DEADLINE_WATCHDOG_VERIFY.md) ·
[Snapshot](history/0002_03B1_VERIFY_20261205_145128.yaml)

## 0003 · 03B.1-VERIFY đầy đủ · 2026-12-05

Cập nhật source/binary 2.0.2 và overlay/timing evidence mới. 2.0.2 thu hồi
quyền hết hạn trước khi commit V. Sửa cách ghi Wire từ số bản core 2.0.17
sang version Wire 2.0.0 xác minh qua build. Giữ firmware đang chạy UNKNOWN,
thông số hiệu chuẩn, P0 timing vật lý và Checkpoint B NO-GO.
[Preflight](../reports/preflight/SYSTEM_CONSISTENCY_CHECK_03B1_VERIFY_20261205_145809.md) ·
[Snapshot](history/0003_03B1_VERIFY_20261205_145809.yaml)

## 0004 · 03B.1-HW-PREP · 2026-12-05

Xác nhận lại checksum/source/overlay, lưu runbook và test offline định danh
dump cùng pipeline 120 giây tổng hợp. Không có phép đo hoặc đọc flash thật
mới. Firmware thật, cutoff, IoT và timing phần cứng giữ nguyên trạng thái
UNKNOWN/BLOCKED. Checkpoint B NO-GO.
[Preflight](../reports/preflight/SYSTEM_CONSISTENCY_CHECK_03B1_HW_PREP_20261205_150838.md) ·
[Snapshot](history/0004_03B1_HW_PREP_20261205_150838.yaml)

## 0005 · 03B.1-HW-TEST · 2026-12-05

Đối chiếu lại workspace và inventory USB. Dừng trước A2 do cổng không
khả dụng trong phiên và chưa có xác nhận lần này. Không có dữ liệu
readback, deployment hoặc timing thật mới. Checkpoint B NO-GO.
[Preflight](../reports/preflight/SYSTEM_CONSISTENCY_CHECK_03B1_HW_TEST_20261205_151409.md) ·
[Snapshot](history/0005_03B1_HW_TEST_20261205_151409.yaml)

## 0006 · 03B.1-HW-TEST A2 · 2026-12-05

Ghi nhận Ubuntu thật theo báo cáo người dùng đã thấy ESP32 và LiDAR.
Codex chưa có thiết bị; chưa xác nhận A2 và chưa đọc flash. Giữ nguyên
firmware, runtime UNKNOWN, bằng chứng kiểm thử cũ và Checkpoint B NO-GO.
[Preflight](../reports/preflight/SYSTEM_CONSISTENCY_CHECK_03B1_HW_TEST_A2_20261205_152339.md) ·
[Snapshot](history/0006_03B1_HW_TEST_A2_20261205_152339.yaml)

## 0007 · 03B.1-HW-TEST A2 read · 2026-12-05

A2 cho phép đọc/sao lưu, không cho ghi flash. Trình đọc dừng trước khi mở
cổng vì Codex thiếu USB. Giữ runtime UNKNOWN và Checkpoint B NO-GO.
[Preflight](../reports/preflight/SYSTEM_CONSISTENCY_CHECK_03B1_HW_TEST_READ_20261205_152500.md) ·
[Snapshot](history/0007_03B1_HW_TEST_READ_20261205_152500.yaml)

## 0008 · 03B.1-HW-TEST A2 readback · 2026-12-05

Terminal Ubuntu thật xác nhận chip/flash và app0 được metadata chọn.
Backup đã verify với flash, ảnh hiện tại UNKNOWN_IMAGE. Không xác minh
runtime hay source IoT, không phê duyệt ghi, Checkpoint B NO-GO.
[Preflight](../reports/preflight/SYSTEM_CONSISTENCY_CHECK_03B1_HW_TEST_READBACK_20261205_152859.md) ·
[Snapshot](history/0008_03B1_HW_TEST_READBACK_20261205_152859.yaml)

## 0009 · 03B.1-HW-TEST recovery review · 2026-12-05

Thêm registry và phân biệt checksum ảnh với toàn app slot. Phát hiện
Core Robot có nhánh xóa NVS lúc boot, đề xuất xác nhận đọc bổ sung NVS
và SPIFFS. Kế hoạch app-only được ghi theo layout đã xác minh, chưa
thử ghi hoặc khôi phục, chưa có quyền FLASH. Checkpoint B NO-GO.
[Registry](../firmware_registry/FIRMWARE_REGISTRY.md) ·
[Snapshot](history/0009_03B1_HW_TEST_RECOVERY_20261205_153602.yaml)

## 0010 · 03B.1-HW-TEST IoT source review · 2026-12-05

Source IoT chính thức, marker readback và mapping hai đồ án đã kiểm tra
read-only. App0 exact UNKNOWN_IMAGE, quan hệ source PROBABLE_SOURCE_MATCH,
runtime UNKNOWN. Bằng chứng source thu hẹp phạm vi backup bổ sung mặc định
còn NVS 20 KiB. NOT READY cho FLASH và NO-GO tại B.
[Snapshot](history/0010_03B1_HW_TEST_IOT_SOURCE_20261205_154822.yaml) ·
[Phân tích source](../reports/stage_03B1_hw_test/ROBOT_IOT_SOURCE_ANALYSIS.md)

## 0011 · 03B.1-HW-TEST MPU 0x69 · 2026-12-05

Robot 2.0.3 đổi địa chỉ MPU chính, thêm WHO_AM_I, loại fallback sang
địa chỉ IoT và giữ main_imu_verified=false. Build và regression offline
đã chạy, còn 13 vi phạm STOP mô phỏng. Bridge không có bản được phê duyệt
ARM/V. Không có quan sát phần cứng mới. Checkpoint B NO-GO.
[Snapshot](history/0011_03B1_MAIN_IMU_20261205_160153.yaml) ·
[Báo cáo](../reports/stage_03B1_hw_test/MAIN_IMU_ADDRESS_CHANGE.md).

## 0012 · 03B.1-HW-TEST Pha A offline · 2026-12-05

Bước 0 read-only xác nhận không drift: inventory 44/44, binary 2.0.3 và
backup app0 khớp checksum, history 0011 giống bản hiện hành. Người dùng
hoãn đọc NVS, chọn chỉ làm Pha A; ghi nhận 20 file bench 03/12 là
`LEGACY_PROTOCOL_ONLY` (không dùng cho 2.0.x) và giữ phạm vi workspace chỉ
`~/DoAn_Robot`. Phát hiện overlay ROS mặc định chưa build lại theo source
2.0.3 (bridge cũ, thiếu parser). Kế hoạch FLASH 2.0.3 soạn nháp, vẫn
NOT_AUTHORIZED. Không mở Serial, không đọc/ghi flash. Checkpoint B NO-GO.
[Snapshot](history/0012_03B1_PHASE_A_20261205_162523.yaml) ·
[Báo cáo Pha A](../reports/stage_03B1_hw_test/PHASE_A_OFFLINE_READINESS.md).

## 0013 · 03B.1-HW-TEST NVS backup · 2026-12-05

Người dùng phê duyệt chỉ đọc NVS; đọc `0x9000 + 0x5000` hai lần giống hệt,
`verify_flash` OK, SHA256 `9b863da2…6486b`, lưu 0600 tại
`nvs.20261205_164546`. Nhận dạng lại ESP32-S3 rev v0.2 MAC khớp 03A; app0
recheck vẫn `19baae5d…2b87` nên không ghi flash. Loại blocker "NVS backup
pending"; FLASH vẫn NOT_AUTHORIZED, Checkpoint B NO-GO, 13/27 ca STOP và
cutoff độc lập giữ nguyên. AD0/MPU và runtime vẫn BLOCKED/UNKNOWN.
[Chi tiết](../reports/stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md) ·
[Snapshot](history/0013_03B1_NVS_20261205_164546.yaml)

## 0014 · Launcher giám sát · 2026-12-05

Thêm chế độ mở toàn bộ giám sát bằng `python3 app.py`, overlay riêng
và khóa ARM/V, SLAM, AMCL, Nav2 trong phiên giám sát. Ghi lại bằng chứng
flash verify 2.0.3 và báo cáo probe của người dùng. Chưa kiểm thử live
launcher; giữ Checkpoint B NO-GO.
[Snapshot](history/0014_MONITOR_LAUNCHER_20261205_185401.yaml) ·
[Báo cáo](../reports/stage_03B1_hw_test/MONITOR_LAUNCHER.md).

## 0015 · RViz và bộ lọc cảm biến · 2026-12-05

Bỏ display mũi tên Odometry EKF trong hai cấu hình mô hình 2D/3D. Kiểm
gate IMU/EKF và KalmanScan offline đạt. Live IMU thiếu dữ liệu; DDS trong
sandbox chặn nhận /scan. Overlay chờ phiên hiện tại đóng để cập nhật.
[Snapshot](history/0015_RVIZ_SENSORS_20261205_191243.yaml).

## 0016 · Sketch chẩn đoán MPU · 2026-12-05

Chuẩn bị riêng robot-io-check-mpu-v1 cho tình huống chỉ có một ESP32.
Build và mock read-only đạt. Chưa ghi diagnostic, giữ Robot 2.0.3 và
Checkpoint B NO-GO.
[Snapshot](history/0016_MPU_FIXTURE_20261205_192336.yaml).

## 0017 · Robot MPU6500 · 2026-12-05

Đối chiếu ACK và WHO_AM_I 0x70 tại 0x69. Robot 2.0.4 hỗ trợ nhận dạng
MPU6500, giữ địa chỉ IoT. Build và kiểm thử offline đạt. Chưa ghi 2.0.4.
[Snapshot](history/0017_MPU6500_FIX_20261205_193735.yaml).

## 0018 · Robot 2.0.4, MPU có mẫu thực · 2026-12-05

Ghi/verify app0 và verify NVS trước boot thành công. Probe người dùng
xác nhận 165/165 mẫu DISARMED có IMU. Giữ gate EKF và Checkpoint B NO-GO.
[Snapshot](history/0018_MPU6500_LIVE_20261205_194432.yaml) ·
[Báo cáo](../reports/stage_03B1_hw_test/MPU6500_ROBOT_FIX.md).

## 0019 · Công cụ camera RViz · 2026-12-05

Thêm Orbit có tâm và công cụ camera/đo/chọn trong RViz live và preview.
Giữ nguyên display nguồn và trạng thái chuyển động. [Snapshot](history/0019_RVIZ_ORBIT_20261205_195632.yaml).

## 0020 · Phục hồi telemetry khi khởi động · 2026-12-05

Thử lại HELLO nếu thiếu mẫu đầu tiên, thêm trạng thái chẩn đoán và dùng
base_link cho RViz giám sát. PASS offline; giữ firmware 2.0.4 và NO-GO.
[Snapshot](history/0020_IMU_STARTUP_RECOVERY_20261205_202108.yaml).

## 0021 · Chuyển firmware Robot/IoT · 2026-12-05

Probe 21:40 cho thấy ESP32 đang chạy sketch IoT (log `I2C_FAULT`,
`VIB DROP … no WiFi client`), không trả HELLO v2; vì vậy MPU 0x69 không được
đọc. Cập nhật `firmware.runtime.current`. Thêm `tools/switch_firmware.py`
(sao lưu + verify layout/NVS/app0, nhận diện, xác nhận gõ tay, ghi + verify),
15/15 test offline. Chưa chạy trên thiết bị; Checkpoint B NO-GO.
[Snapshot](history/0021_FIRMWARE_SWITCH_20261205_214800.yaml) ·
[Bằng chứng](../results/firmware_switch.20261205_214800/).

## 0022 · Nhận diện firmware IoT trên cổng Robot · 2026-12-05

Nguyên nhân IMU không có topic lúc 22:10: board chạy IoT (chuyển về IoT lúc
21:51, lần chuyển Robot 21:59 bị hủy) và lệnh mở là `robot_preview.launch.py`
(không có usb_bridge/Madgwick). Bridge báo `IOT_FIRMWARE_DETECTED` + cảnh báo
log; dashboard hiện rõ; preview in thông báo không có /imu. Công cụ chuyển
firmware đã ghi/verify thật cả hai chiều. Regression 12/12 + 8 bridge + GUI +
launcher + 15 switch PASS_OFFLINE. Checkpoint B NO-GO.
[Snapshot](history/0022_IOT_FIRMWARE_DETECT_20261205_221310.yaml) · [Bằng chứng](../results/iot_detect.20261205_221310/).

## Revision 23 — ROBOT-IOT-MERGE (20261205_222614)
- Thêm firmware gộp `doan-drive-2.1.0-iot` (Robot 2.0.4 + IoT rung, bỏ lái Wi-Fi). PASS_OFFLINE.
- `robot_drive.ino`: tên firmware ghi đè được và hai hook IoT rỗng mặc định; Robot thuần không đổi hành vi.
- Bridge nhận biết `doan-drive-2.1.0-iot` chỉ để giám sát; `switch_firmware.py` thêm target `robot-iot`.
- Phần cứng: chờ người dùng chạy ghi flash. Motion NO-GO.
- 23:18 ghi + verify app0 bản gộp (backup IoT 20261205_231822_to_robot-iot). Probe sau EN/RST: PASS, 248/248 mẫu có IMU 0x69, DISARMED.
  Sai lệch P1: telemetry 24,8 Hz so với 33,0 Hz của 2.0.4; khoảng hở tối đa 80 ms (2.0.4: 60 ms). Phía IoT chưa kiểm.

## Revision 24 — IMU-RVIZ-DISPLAY (20261206_002703)
- Thêm node `imu_markers` vẽ MPU Robot trong RViz: mũi tên gia tốc/vận tốc góc tại `imu_link`, trục tư thế Madgwick, bảng số. Chỉ hiển thị.
- Thêm display `MPU Robot (0x69)` vào robot_model_2d/3d.rviz và robot.rviz; launch chạy node. PASS_OFFLINE; phần cứng chưa xem.

### Sự cố 00:30 — IMU không hiển thị (USB treo)
- 00:29:34 người dùng chạy `switch_firmware.py robot`; esptool `get_security_info` treo ở `usb_kill_urb` (trạng thái D, pid 19173), không bước nào hoàn tất, **không ghi flash** (metadata BLOCKED, steps rỗng). Firmware trên board vẫn là doan-drive-2.1.0-iot (lần quan sát cuối).
- 00:30:15 `app.py` khởi động: usb_bridge kẹt ở `tty_lock_interruptible` chờ cổng ESP32; driver LiDAR cũng kẹt D ở `usb_kill_urb` → lớp USB/IP (usbipd) treo. Dashboard: ESP32 chưa kết nối, LiDAR chờ scan, IMU chờ ESP32.
- Sửa công cụ (P1): esptool có giới hạn thời gian mỗi bước (90 s; read/write/verify 600 s), không chờ vô hạn tiến trình kẹt, Ctrl+C thoát rõ ràng; `app.py` từ chối khởi động khi còn esptool giữ cổng ESP32. Test: switch 19/19, launcher 7/7, runner 12/12.
- Khôi phục cần thao tác phía Windows (usbipd detach/attach hoặc rút cắm) — không thực hiện được từ WSL. Bằng chứng: `diagnostics/results/imu_rviz.20261206_002703/stuck_processes_0035.txt`.
- 00:49 bridge báo IOT_FIRMWARE_DETECTED (log văn bản IoT gốc); không có lần ghi nào qua switch_firmware sau 23:18 — nguồn gốc chưa xác định.
- Quyết định người dùng 2026-12-06: chỉ chạy firmware Robot 2.0.4; không dùng IoT/bản gộp nữa. Chờ người dùng chạy `switch_firmware.py robot`.

## Revision 25 — SLAM-NAV-DRYRUN (20261206_035347)
- 00:54 người dùng ghi + verify Robot 2.0.4 (app0 trước đó: iot). Probe sau ghi chưa nhận.
- Chế độ giám sát: mở SLAM và AMCL; Nav2 chạy thử (lập đường đi, không lease, bridge khóa motor).
- Thêm `slam.launch.py`, `navigation.launch.py` (tham số từ robot.yaml qua nav_config). README cập nhật.
- ~04:00: USB gắn lại lúc 03:59 (ESP32 → ttyACM3, LiDAR → ttyACM2). usb_bridge 5934 và hclidar 5944 của phiên cũ mồ côi, kẹt D (`usb_kill_urb`) và giữ session.lock, nên `app.py` báo "Đang có phiên giám sát". Kill bị chặn trong phiên Claude → người dùng tự xử lý.
- README: lệnh CLI SLAM/Nav2 phải source overlay giám sát; overlay `install/` cũ không có launch mới và không được rebuild (sẽ khôi phục executable legacy).
- 04:05 phần cứng: `app.py` chạy lại, Madgwick nhận IMU, SLAM Toolbox tạo `/map` (80x78 ô) và RViz hiển thị (PASS_HARDWARE một phần; probe 2.0.4 chưa nhận).
- Sửa: chữ của marker IMU trong RViz chỉ dùng ASCII (RViz không vẽ được tiếng Việt có dấu, ω, °, ²); slam.yaml đặt `min_laser_range` 0.12 và `max_laser_range` 8.0 theo Camsense X2. Test imu_markers 8/8, launch 4/4. Cần build lại overlay sau khi đóng app.py.
- 04:15 đo trực tiếp (ROS, chỉ đọc): bridge kết nối `doan-drive-2.0.4`, DISARMED, motion_supported=false; `/robot/telemetry` 33,2 Hz, `/imu/data_raw` 32,8 Hz, `/scan` 6,0 Hz. Xác nhận runtime Robot 2.0.4 (PASS_HARDWARE quan sát qua bridge).
- 04:16 lỗi P3 (GUI, do thay đổi SLAM-NAV-DRYRUN): khi đã chọn bản đồ mà chưa có scan, `MapPanel.ready()` trả `None` → `amcl.setEnabled(None)` ném TypeError ở mỗi chu kỳ, làm `refresh()` của dashboard dừng trước khi cập nhật thẻ ESP32/LiDAR/IMU (kẹt "Đang chờ ESP32" dù `/robot/telemetry` 33 Hz). Sửa: `MapPanel.ready()` và `NavigationPanel.ready()` luôn trả bool. Thêm test hồi quy trong `gui_monitor_smoke.py` (thử đột biến: code cũ làm test FAIL). Runner 12/12, launcher 7/7, launch 4/4 PASS_OFFLINE. Sao lưu `diagnostics/backups/slam_nav.20261206_035347/fix_0416/`. Overlay chưa build lại (app.py đang giữ khóa). Không ảnh hưởng an toàn chuyển động; NO-GO giữ nguyên.
- 08:47 WHEEL-CALIB-TOOL: thêm `tools/wheel_calibration.py` (Encoder Calibration, bước 1 trong WHEEL_CALIBRATION_READINESS): chỉ subscribe `/robot/telemetry`, `/robot/safety_state`; không publisher, không mở serial. `cpr` (kê xe, quay tay N vòng mỗi bánh, tiến/lùi) và `rollout` (đẩy xe trên quãng đo bằng thước). Hủy lượt nếu PWM≠0/RUNNING, đổi boot/session hoặc telemetry cũ >0,5 s; kiểm dấu so với robot.yaml (không đề xuất đổi dấu vì dấu nằm cả trong firmware). Ghi kết quả + proposal.yaml vào `diagnostics/results/wheel_calib.<time>/`; robot.yaml KHÔNG bị sửa. Test 11/11 PASS_OFFLINE, đột biến bị bắt, smoke đọc thật PASS (2.0.4, DISARMED). Calibration có chuyển động (dead zone, feedforward, PI, UMBmark) vẫn NO-GO theo Checkpoint B. Bằng chứng: `diagnostics/results/wheel_calib_tool.20261206_084734/`.
- 09:00 WHEEL-CALIB lượt 1 (PASS_HARDWARE quay tay, nguồn động cơ ngắt, fw doan-drive-2.0.4; `diagnostics/results/wheel_calib.20261206_085521/`): encoder vẫn đếm khi ngắt nguồn công suất. TRÁI 451,75 đếm/vòng (4517/4517/4519/4517 trên 10 vòng, lệch 0,04%, dấu −1 khớp; robot.yaml 450,6, +0,26%). PHẢI 453,9 (4558/4503/4540/4555, lệch 1,2% > 1% → FAIL lặp lại; dấu +1 khớp). Giá trị PHẢI 494,8 trong robot.yaml sai ~8,3% (P2: odometry/SLAM/Nav2). Đứng yên 10 s: không nhảy số. robot.yaml chưa sửa; chờ đo lại bánh phải (`--wheel right --repeats 3`). Thêm tùy chọn `--wheel`; test 12/12.
- 09:30 WHEEL-CALIB lượt 2 (`diagnostics/results/wheel_calib.20261206_092343/`): PHẢI 6 lượt 4481/4497/4500/4508/4468/4559 (lệch 2,0% → FAIL lặp lại). Gộp 10 lượt PHẢI: trung bình 451,69 đếm/vòng (SD 33,5 đếm/lượt, SE 1,06/vòng) ≈ TRÁI 451,75 (SD 1,0 đếm/lượt). Cùng cách đo, phải nhiễu gấp ~33 lần trái → lỗi tín hiệu encoder PHẢI khi quay (GPIO6/7, ISR CHANGE trên A, INPUT_PULLUP nội), không phải lỗi tay; đứng yên không nhảy số. P2 (odometry/SLAM); ghi nhận rủi ro phụ cho phát hiện stall khi chạy động cơ. Đề xuất: CPR 451,7 cả hai bánh (chờ phê duyệt); kiểm tra phần cứng encoder phải; lâu dài cân nhắc PCNT + glitch filter (đổi firmware, cần duyệt riêng). robot.yaml chưa sửa.
- 09:39 rev 26 WHEEL-CPR-CALIB: lượt 3 phải (cắm lại giắc) 4494/4505/4490/4521/4497/4476, SD 15. Gộp 16 lượt phải 450,95 (SE 0,73). Người dùng duyệt "mỗi bánh một giá trị đo": robot.yaml left_counts 451.75, right_counts 450.95 (cũ 450.6/494.8). Regression PASS_OFFLINE (runner 12/12 …). Phát hiện P1: drive_safety.h ghi cứng CPR cũ trong giới hạn tốc độ/slew (bánh phải ~0,274 m/s). Báo cáo `diagnostics/reports/preflight/SYSTEM_CONSISTENCY_CHECK_WHEEL_CPR_20261206_093904.md`.
- 09:52 rev 27 PI-DESIGN-TRACK: track 0.208 (người dùng đo, CAD 0.2086), đường kính 65 mm xác nhận. Nhận dạng offline từ dữ liệu legacy 03/12: trái K 19,50 τ 0,284 d 4,6; phải K 19,32 τ 0,243 d 4,2 (fit rms ~6 %). PI 0,08/0,5 giữ nguyên (Ms 1,12–1,13, GM 15–17, PWM dao động thấp nhất); SIMC kp≈0,2/ki≈0,9 chỉ tốt hơn nếu plant trên sàn chậm ≥2–3 lần (chưa đo). Ghi chú: hiệu chuẩn cũ "right +4948 / 10 vòng" ≈ 11 × 449,8 → có thể đã quay 11 vòng. Regression PASS_OFFLINE. Báo cáo `diagnostics/reports/pi_design/PI_DESIGN_REPORT.md`.
- 10:55 TRIP-GAP (P3 GUI, ảnh hưởng kiểm tra odometry): người dùng đẩy 1,00 m, dashboard báo 0,33 m + "Có đoạn thiếu dữ liệu encoder". Nguyên nhân: `gui/trip_distance.py` bỏ cả đoạn khi hai mẫu GUI xử lý cách >250 ms hoặc khi dữ liệu cũ (interrupt xóa mốc), dù bộ đếm encoder là tích lũy. Tái hiện offline: 2 lần khựng → 0,41/1,00 m. Sửa: giữ mốc qua khoảng trống, bù từ bộ đếm khi cùng boot/session và |Δ| ≤ CPR + 2400·Δt; chỉ mất quãng đường khi đổi boot/session hoặc nhảy phi vật lý (cờ `lost`); bỏ qua mẫu trùng/ngược thứ tự. Nhãn GUI phân biệt "đã bù" và "mất dữ liệu". Test mới 5/5 (FAIL trước sửa), runner 12/12, GUI smoke PASS_OFFLINE. Truyền tải ROS lúc đứng yên không có khoảng trống >90 ms; nguyên nhân khựng khi đẩy chưa rõ (đang ghi `diagnostics/results/trip_gap.20261206_105504/telemetry_gaps.jsonl`). Sao lưu `diagnostics/backups/trip_gap.20261206_105504/`. Odometry bridge/EKF không đổi.
- 11:01 ODOM-1M (PASS_HARDWARE, đẩy tay, nguồn động cơ ngắt, overlay mới): người dùng đo 1,00 m → dashboard lệch trái ~6 mm, phải ~4 mm, thân ~4 mm (0,4–0,6 %). Bộ ghi telemetry: cửa sổ 11:00:30 trái −2226, phải +2212 đếm (kỳ vọng 2212/2208 cho 1 m); không có khoảng trống telemetry khi đẩy (chỉ 86 s lúc khởi động lại app.py). Đạt ngưỡng ±1–2 cm; giữ CPR/đường kính/track. Tinh chỉnh đường kính bằng rollout 2 m là tùy chọn.
- 11:18 ROT-HAND (quay tay, nguồn động cơ ngắt): người dùng xoay 180° → encoder −166,6° (EKF ~−167°); xoay 360° → encoder −330,9°, EKF −331° (cả hai chiều kim đồng hồ; số 360° tính từ lần đọc 11:10 nên có thể gồm thao tác chỉnh vị trí). Thiếu đều ~7,5–8 %: nghi trượt bánh khi xoay tay hoặc track hiệu dụng ≠ 0,208 (tương đương ~0,191 m). Không sửa track (cần UMBmark/IMU tham chiếu). Bắt đầu ghi so sánh encoder vs tích phân gyro MPU 0x69 (\`diagnostics/reports/imu_rotation/rotation_recorder.py\`, chỉ đọc).
- 11:24 ROT-GYRO (PASS_HARDWARE quay tay, chỉ đọc; `diagnostics/results/imu_rotation.20261206_111824/`): 1 đoạn liên tục 16,9 s: gyro z tích phân −720,5° (2 vòng, chiều kim đồng hồ; x/y +5°), encoder −666,3° → encoder/gyro 0,925; track hiệu dụng khi xoay tay 0,1924 m (khớp 2 lượt trước ~0,191–0,193). Gyro trục z: dấu khớp base_link (z lên, CW âm); bias z −0,86…−1,06 °/s, y +2,16 °/s, x −0,40 °/s (đứng yên). Chưa sửa track (xoay tay có trượt ngang; cần UMBmark khi chạy động cơ). main_imu_verified vẫn false (mới xác minh dấu trục z).
- 11:27 IMU-CALIB-TOOL: thêm `tools/imu_calibration.py` (chỉ subscribe; không publisher/serial; không sửa robot.yaml/main_imu_verified). `bias`: đứng yên N s → gyro_bias (°/s, trục cảm biến), gyro_variance ((rad/s)²), kiểm chuẩn gia tốc; hủy nếu bánh xoay, PWM≠0, đổi session, gyro dao động >0,5 °/s. `axes`: phẳng / kê đầu xe / kê bên trái → kiểm trục cảm biến khớp base_link (URDF imu_joint không có rpy). Test 8/8 PASS_OFFLINE; smoke đọc thật PASS (2.0.4, 24,5 Hz).
- 11:36 IMU-CALIB (PASS_HARDWARE, chỉ đọc, fw 2.0.4): bias 60 s (`diagnostics/results/imu_calib.20261206_113147`): gyro_bias [−0,394; +2,188; −0,760] °/s, std [0,125; 0,140; 0,159] °/s → gyro_variance [4,74e−6; 6,00e−6; 7,65e−6] (rad/s)², gia tốc 1,006 g. Trục (`imu_calib.20261206_113427`): kê đầu xe → +x (≈90°, x trước ĐÚNG); phẳng → +z (ĐÚNG); "kê bên trái" → −y (≈79°). Firmware chuyển trục thô không đổi dấu (robot_drive.ino:220-222) và MPU là hệ tay phải, nên x trước + z lên ⇒ y phải là trái; nghi kê nhầm bên phải. Chờ đo lại bước bên trái. Chưa sửa robot.yaml; main_imu_verified vẫn false.
- 11:45 IMU-IDENTITY (người dùng nghi dùng nhầm MPU): bằng chứng hiện có: 0x69 ACK + WHO_AM_I 0x70 (=MPU6500, không phải MPU6050 như mapping 03B.1); dữ liệu 0x69 gắn cứng thân xe (1,006 g, gyro z 720,5° = 2 vòng). Chưa chứng minh module vật lý/vị trí. Thêm `imu_calibration.py tap` (chỉ đọc) để gõ từng module và xem module nào ở 0x69. Test 9/9 PASS_OFFLINE. main_imu_verified vẫn false; chưa áp dụng bias.
- 11:55 IMU-NCS (thông tin người dùng: MPU Robot không nối NCS, MPU IoT có nối NCS). Đối chiếu chỉ đọc: source IoT `ESP32_Robot_Left_IoT.ino` dùng I²C GPIO8/9, MPU6500 0x68 (kiểm WHO_AM_I 0x70, dòng 271/302); không dùng SPI. Bằng chứng 05/12: firmware IoT in "VIB DROP #2181" (chỉ khi vibReady ⇒ 0x68 ACK + ID 0x70); firmware Robot 0x69 ID 0x70. ⇒ hai module đều họ MPU6500 (module có chân NCS; GY-521/MPU6050 không có), nhãn "MPU6050 Robot" trong HARDWARE_RESOURCE_MAP sai loại chip. WHO_AM_I không phân biệt được hai module; địa chỉ chỉ do AD0/SDO. NCS không đổi địa chỉ. Rủi ro P2: NCS thả nổi ở module Robot (datasheet: chế độ I²C nối nCS lên VDDIO) — chưa đo; đề xuất đo điện áp NCS, không tự đổi dây. Định danh module tại 0x69 vẫn UNKNOWN (chờ `imu_calibration.py tap` + AD0).
- 11:48 IMU-NCS-IOT (thông tin người dùng): NCS module IoT nối 3,3 V ⇒ đúng chế độ I²C theo datasheet. Module Robot: NCS hở, chưa đo. Định danh module tại 0x69 vẫn UNKNOWN.
- 11:57 IMU-NCS-WIRED (người dùng nối NCS module Robot lên 3,3 V; PASS_HARDWARE chỉ đọc qua ROS, `diagnostics/results/imu_ncs.20261206_115727/`): 20 s, fw 2.0.4, DISARMED, 473 mẫu, imu_null 0, max gap 81 ms; gia tốc 1,005 g; gyro mean [−0,43; 2,08; −0,83] std [0,13; 0,14; 0,16] °/s ≈ lần đo 11:31. Boot id không đổi (743427574) ⇒ ESP32 không khởi động lại, đấu nối khi còn điện; chưa kiểm cấu hình IMU sau một lần cấp điện lại.
- 12:15 IMU-TAP (người dùng chạy tap 12:12:10–12:12:33, Ctrl+C nên tool không lưu file; số liệu do người dùng dán): nền 0,09–0,20 °/s; đợt A 12:12:14–12:12:20 2–35 °/s; đợt B 12:12:21–12:12:26 47–91 °/s liên tục; 12:12:26–33 về nền. Chưa gán đợt nào với module nào (chờ người dùng cho biết thứ tự gõ). Định danh 0x69 vẫn UNKNOWN.
- 12:17 IMU-TAP-ROBOT (người dùng xác nhận cả hai đợt 12:12 chỉ gõ module Robot): 0x69 phản ứng 2–91 °/s khi gõ module Robot ⇒ bằng chứng mạnh 0x69 = module Robot (LIKELY). Còn thiếu đối chứng gõ riêng module IoT để loại trừ truyền rung qua khung.
- 12:47 FW-2.0.5-OFFLINE (rev 28): drive_safety.h CPR 451,75/450,95 (P1); kPulseMs 80→40 + static_assert để xung MKE-M18 kết thúc ≤ 200 ms dù STOP phần mềm trễ (P0, phụ thuộc hành vi module UNVERIFIED). Build 2.0.5 `62f207283e4f…` PASS; runner 13/13; test mới fail trên 2.0.4. Chưa nạp; switch_firmware chưa trỏ 2.0.5. `diagnostics/results/fw_2_0_5.20261206_124441/`
- 12:50 FW-2.0.5-FLASH-PREP (người dùng đồng ý chuẩn bị nạp): `tools/switch_firmware.py` target `robot` → 2.0.5 (`ROBOT_SHA256` = app 2.0.5); 2.0.4 vẫn nhận diện là robot-2.0.4 (ROBOT_PREVIOUS) và được thay. Test switch 20/20 (thêm ca 2.0.4→2.0.5), runner 13/13. Chưa ghi flash; người dùng tự chạy và gõ 'NAP ROBOT'.
- 13:34 FW-2.0.5-FLASH (rev 29): người dùng nạp 2.0.5 (switch_firmware, ghi+verify SHA256 62f207283e4f…, backup app0 2.0.4). Sau reset bằng RTS board chỉ gửi một phần hello rồi im; sau khi rút/cắm USB probe PASS: fw doan-drive-2.0.5, 330 mẫu/10 s (33 Hz), imu_null 0, DISARMED, PWM/ACK 0. 3 frame bị cắt ngay trước phản hồi sync (giống mẫu 2.1.0-iot: 2) ⇒ P3 ghi nhận, không chặn. Bằng chứng: diagnostics/results/fw_2_0_5.20261206_124441/hardware/operator_probe_after_power_cycle.json. Chuyển động vẫn NO-GO (MOTION_APPROVED_FIRMWARE rỗng).
- 14:00 SLAM-ORPHAN (P3, GUI): quan sát thực: sau "Dừng SLAM" còn `async_slam_toolbox_node` mồ côi (PPID 1) chạy song song SLAM mới ⇒ hai /slam_toolbox tranh /map và map→odom. Nguyên nhân: GUI SIGKILL `ros2 launch` sau 4 s trong khi launch cần tới ~10 s để dừng node. Sửa: `gui/process_tree.kill_tree` (diệt cả cây tiến trình) dùng ở `MapPanel.kill_slam` và `NavigationPanel.close_processes`; cài qua CMake. Test `diagnostics/reports/slam_orphan/test_process_tree.py` 3/3 (có ca chứng minh hành vi cũ để lại mồ côi), GUI smoke PASS, runner 13/13 PASS_OFFLINE. Node mồ côi PID 23507 đã dừng tay. Overlay chưa build lại (app.py đang chạy) ⇒ có hiệu lực sau `python3 app.py --build-monitor`. Sao lưu `diagnostics/backups/slam_orphan.20261206_135942/`. Không ảnh hưởng an toàn; chuyển động NO-GO.
- 14:05 AMCL-TUNING (P2, PROVISIONAL): `gui/nav_config.py` thêm `AMCL_DEFAULTS`/`amcl_parameters()` thay mặc định Nav2 (laser 100 m, alpha 0.2 đều): laser 0.12–8.0 m (scan thực range_min 0.10, range_max 10.0), alpha1 0.30 > alpha3 0.10 (quay tay thiếu ~7,5 %, đẩy 1 m lệch 4–6 mm), update 0.10 m/0.10 rad, recovery_alpha 0.001/0.1, transform_tolerance 0.5. Cho phép ghi đè có kiểm tra qua `amcl:` trong robot.yaml (chưa thêm). Dùng chung cho GUI và navigation.launch.py. Test slam_nav 6/6, GUI smoke PASS, runner 13/13 PASS_OFFLINE. Cần chạy lại `--build-monitor`. Sao lưu `diagnostics/backups/amcl_tuning.20261206_140523/`. Không đổi bridge/firmware; chuyển động NO-GO.
- 14:18 RVIZ-2D (P3, GUI/launch, người dùng yêu cầu bỏ RViz 3D): `robot.launch.py` nhận `rviz_view:=none` (không include view_lidar, dashboard nhận `manage_rviz`); `monitor_launcher` dùng `none` thay `3d`. Dashboard quản lý một RViz 2D (`gui/rviz_window.py`, `config/slam_nav_2d.rviz`: map, scan, hạt AMCL `/particle_cloud`, costmap, plan, robot, IMU markers, SetInitialPose, GoalTool, TopDownOrtho): frame `odom` khi giám sát, `map` khi SLAM/AMCL; cửa sổ bị đóng không tự mở lại tới khi đổi frame hoặc bấm "Mở lại RViz 2D". NavigationPanel bỏ RViz riêng. Test mới rviz_2d 10/10; launcher 7/7 (thêm ca none/4d), GUI smoke PASS (không mở RViz thứ hai), imu_markers, slam_nav 6/6, process_tree 3/3, runner 13/13 PASS_OFFLINE; build robot_bringup vào thư mục tạm PASS. Cần `--build-monitor`. Sao lưu `diagnostics/backups/rviz_2d.20261206_141512/`. Không đổi bridge/firmware/EKF; chuyển động NO-GO.
- 14:28 POWER-CUTOFF (thông tin người dùng): nguồn động cơ là pin Li-ion 3S 12 V, **không có công tắc/E-stop** cắt nguồn công suất; người dùng cho biết xe 'đã được test' (trước đây, không thuộc stack an toàn Robot 2.0.x). ⇒ mục 'ngắt công suất độc lập' P0 = FAIL/BLOCKED (không tồn tại), chuyển động giữ NO-GO. Đề xuất phần cứng tối thiểu (chờ người dùng quyết): công tắc/nút E-stop DC ≥10 A + cầu chì 7,5–10 A nối tiếp dây dương pin → MKE-M18.
- 14:36 BENCH-TOOL (P0 chuẩn bị, chưa chạy phần cứng): người dùng không lắp được công tắc; chọn **giắc pin động cơ (rút nhanh một tay)** làm điểm ngắt công suất TẠM THỜI, **chỉ cho thử trên giá** (xe kê, bánh không chạm đất). Công cụ mới `tools/bench_motor_test.py`: chỉ firmware doan-drive-2.0.5, tốc độ cố định 0,08 m/s (tối đa 0,12), mở cổng khi người dùng gõ 'DA RUT' (nguồn động cơ rút), cắm pin sau 'BAT DAU'; đo chiều quay, watchdog, '^' '~' '!' (state/PWM0/ACK0/bánh dừng tách riêng, theo đồng hồ ESP32), khóa ESTOP + không tự ARM sau C; hủy ⇒ ESTOP rồi C khi bánh đã đứng. Không sửa bridge/firmware/robot.yaml; `MOTION_APPROVED_FIRMWARE` vẫn rỗng. Test offline với ESP32 mô phỏng 14/14 (`diagnostics/results/bench_motor_tool.20261206_143659`) — chỉ kiểm tra công cụ, KHÔNG phải bằng chứng phần cứng. Ngắt công suất độc lập cho chạy trên sàn: vẫn FAIL/BLOCKED; chuyển động trên sàn NO-GO.
- 14:43 BENCH-RUN-1 (14:40, phần cứng): HỦY trước khi gửi lệnh chạy — lỗi CÔNG CỤ: lời nhắc 'BAT DAU' chặn việc đọc ~90 s nên telemetry bị coi là mất (1 mẫu, không có A/V, bánh không quay; `diagnostics/results/bench_motor.20261206_144057`). ESTOP gửi khi hủy, lệnh C không gửi được ⇒ board có thể còn ESTOP. Sửa: `Link.resume()` sau mọi lời nhắc, `clear_latched()` lúc kết nối (nguồn động cơ đang rút), `finish()` resume trước khi C. Test 17/17 (thêm 3 ca người dùng chậm/ESTOP sót) `diagnostics/results/bench_motor_tool.20261206_144344`. Chưa có dữ liệu phần cứng.
- 14:46 BENCH-RUN-2 (14:44, phần cứng, pin động cơ cắm theo người dùng): ARM→RUNNING OK; PI tăng PWM 3→28 trong ~280 ms, ACK khớp (driver nhận lệnh, i2c=0), **encoder không đổi (bánh không quay)**, IMU không rung; rồi **FAULT/CONTROL_TIMING** ⇒ PWM/ACK=0 ngay mẫu kế, ESTOP, C⇒DISARMED/CLEARED (đường an toàn hoạt động). Nguồn CONTROL_TIMING chưa phân biệt được: ghi I²C động cơ >20 ms, đọc IMU >20 ms khi chạy, hoặc backlog Serial >96 B (telemetry không có khoảng trống >40 ms ⇒ không phải dt>80 ms). Bánh không quay ở PWM 28: chưa rõ do vùng chết PWM hay nguồn động cơ chưa tới MKE-M18. `diagnostics/results/bench_motor.20261206_144444`. P1 mở; chuyển động NO-GO.
- 14:54 FW-2.0.6-OFFLINE (P1/P2, người dùng duyệt build): nguyên nhân bánh không quay ở bench 14:44 = firmware gửi PWM % (0–100) vào trường speed 0–255 của MKE-M18 (README) ⇒ 28 % chỉ ~11 %. 2.0.6: scale % → 0–255 ở khung driver; telemetry `ct`/`i2c_max_us`/`imu_max_us` để phân biệt nguồn CONTROL_TIMING. `drive_safety.h` không đổi; watchdog/xung 40 ms/giới hạn 0,25 m/s giữ nguyên. Build 288192 B, bootloader/partitions trùng 2.0.5; runner 13/13 + bench 19/19 + switch 20/20 + GUI/launcher/calib PASS_OFFLINE. switch_firmware → robot-2.0.6 (2.0.5 thành bản cũ nhận dạng được); bench tool chỉ chạy 2.0.6. Chưa nạp; chuyển động NO-GO. `diagnostics/reports/fw_2_0_6/FIRMWARE_2_0_6.md`.
- 15:04 BENCH-RUN-3 (15:01, 2.0.6, phần cứng): bánh QUAY TIẾN cả hai, encoder khớp, PI 150–200 counts/s @ PWM 11–18 %; I²C động cơ max 747 µs, IMU 1698 µs; FAULT/CONTROL_TIMING ct=3 sau 0,55 s ⇒ PWM/ACK 0 mẫu kế, ESTOP (đúng). `diagnostics/results/bench_motor.20261206_150100`. FW-2.0.7-OFFLINE: nguyên nhân = race trong readCommands (byte tới ngay sau khi drain bị coi là backlog >96 B); sửa chỉ FAULT khi đọc đủ 96 B mà còn dữ liệu. Test mới serial_race (FAIL trên 2.0.6, PASS 2.0.7), runner 14/14, bench 19/19, switch 20/20, GUI/calib PASS_OFFLINE. Build `1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569`. Chưa nạp; NO-GO.
- 15:16 PROBE-2.0.7 (phần cứng): firmware 2.0.7 chạy, nhưng ngay sau boot FAULT/MOTOR_I2C, motor_i2c=[2,2] (NACK cả hai lệnh STOP lúc setup), imu=null ⇒ cả MKE-M18 0x40 và MPU 0x69 không trả lời ⇒ bus I²C treo/mất kết nối, không phải lỗi logic 2.0.7 (giống sự cố sau nạp 2.0.5 lúc ~13:00, đã hết khi rút/cắm USB). Firmware giữ FAULT, PWM 0 (đúng thiết kế). Chờ người dùng rút USB ≥5 s rồi probe lại. Đề xuất P1 sau: khôi phục bus I²C lúc boot (9 xung SCL) — chưa làm.
- 15:22 BENCH-RUN-4 (15:18, 2.0.7, phần cứng): chiều quay OK (người dùng xác nhận); watchdog #2/#3 state 160 ms, bánh dừng 200–240 ms; STOP ×3 state 38–65 ms, bánh dừng 105–125 ms; I²C max 755 µs, IMU 1717 µs; không CONTROL_TIMING. **Sai lệch:** watchdog #1 (sau lời nhắc 5,5 s) và disarm #1: firmware DISARMED/WATCHDOG khi công cụ VẪN đang gửi V ⇒ lệnh bị mất; công cụ cũ ghi OK sai (2 sự kiện không hợp lệ). Hủy cuối: host từ chối gửi V vì telemetry cũ (khoảng 80 ms + RTT sync). Giả thuyết (chưa chứng minh): dòng SYNC 'P' và 'V' tới sát nhau, firmware chỉ giữ 1 dòng chờ ⇒ dòng sau bị bỏ. Công cụ sửa: giãn ≥15 ms giữa các dòng lệnh, tạm dừng SYNC khi bánh quay (đồng bộ trước mỗi lượt), FAIL nếu firmware tự dừng khi đang nhận V, watchdog <100 ms = FAIL, bỏ qua 1 lần từ chối (hủy nếu >120 ms không gửi được), ghi host_io.jsonl. Test 22/22 (3 test mới FAIL trên công cụ cũ) `diagnostics/results/bench_motor_tool.20261206_152251`. `diagnostics/results/bench_motor.20261206_151843`. P1 mở: firmware bỏ dòng lệnh thứ 2 khi đang có 1 dòng chờ (ảnh hưởng cả bridge) — cần sửa firmware trước khi lái thật.
- 15:26 BENCH-RUN-5 (15:24, 2.0.7, phần cứng): **PASS_HARDWARE_BENCH** — direction OK; watchdog 160 ms/bánh dừng 200–241 ms ×3; STOP 59–64/99–144; DISARM 55–63/99–135; ESTOP 43–75/123–155; khóa ESTOP + không tự ARM OK; I²C ≤764 µs, IMU ≤1712 µs, 0 CONTROL_TIMING; khi RUNNING V ≤56 ms, telemetry ≤44 ms, 0 SYNC trong lượt chạy (16/16 sync ngoài lượt). `diagnostics/results/bench_motor.20261206_152415`. Baseline rev 30 (BENCH-2.0.7) + snapshot history/0030. Checkpoint B cập nhật; chuyển động vẫn NO-GO (blockers trong baseline).
- 15:30 FLOOR-DECISION (người dùng): chấp nhận chạy trên sàn ≤0,15 m/s, đi sát bên xe, rút giắc pin làm ngắt công suất thay công tắc; chỉ mở khóa sau khi 2.0.8 PASS trên giá. Người dùng chịu rủi ro thiếu ngắt độc lập.
- 15:33 FW-2.0.8-OFFLINE: hàng đợi 4 dòng lệnh (2.0.7 bỏ V sau P — đối chứng counter_test_2_0_7.txt), telemetry drop/bus, khôi phục bus I²C lúc boot. Runner 15/15 (deadline_matrix khớp 2.0.2), bench tool 24/24 (chỉ chạy với 2.0.8), switch 20/20, GUI/SLAM/calib PASS. SHA256 464e68fd…, 297856 B. `diagnostics/results/fw_2_0_8.20261206_153009`. Chưa nạp; chuyển động NO-GO.
- 13:50 2026-12-07 STEP0-DRIFT: phát hiện thay đổi ngoài phiên này — firmware doan-drive-2.0.9 (Limits 0,60 m/s, slew 1,0, stall 90 %/1 s; build fw_2_0_9.20261207_002830, ghi 00:43 và 13:40), MOTION_APPROVED_FIRMWARE=(2.0.9,) theo yêu cầu chủ dự án (FIRMWARE_2_0_9.md). Không hoàn tác. Theo yêu cầu người dùng: dừng phiên giám sát, mở dashboard chế độ điều khiển (monitor_only:=false, ekf wheel, main_imu_verified=false) sau khi người dùng xác nhận đã rút giắc pin động cơ và cổng rảnh; log /tmp/claude-1000/s/407898942655/scratchpad/control_app.log. State ARMED/manual do nút 'ARM tay' trên GUI (bridge chỉ ARM theo yêu cầu GUI).
