# Bước 0 · Chuyển firmware Robot/IoT · 2026-12-05T21:48:00+07:00

**GO_OFFLINE · BLOCKED_HARDWARE (chưa chạy công cụ trên board) · NO_GO_MOTION.**

## Đối chiếu trước khi sửa

- Manifest `imu_startup_recovery.h43lbN/workspace.sha256`: 45/45 file khớp lúc
  21:3x. Overlay giám sát có receipt khớp source. Repo con LiDAR giữ thay đổi
  khai báo tham số từ trước.
- Log ROS người dùng: 19:46 có `/imu/data_raw` (Robot 2.0.4); 20:25–21:07 bridge
  mở cổng nhưng không nhận mẫu nào, không có cảnh báo imu=null; từ 21:07 mất
  by-id ESP32.
- Probe 21:40 (người dùng chạy, công suất ngắt): 22 frame văn bản của sketch
  IoT `ESP32_Robot_Left_IoT.ino` (dòng 499, 326), không HELLO v2, 0 mẫu.
  **Firmware runtime: sketch IoT.** Hash ảnh IoT hiện tại chưa readback.
  [Bằng chứng](../../results/firmware_switch.20261205_214800/operator_probe_iot_runtime.json)
- Nguyên nhân "MPU 0x69 không nhận": board đã bị nạp IoT khi làm song song hai
  đồ án; IoT không đọc 0x69. Chưa có bằng chứng MPU Robot hỏng. IoT báo
  `I2C_FAULT` (MKE 0x40 không ACK) phù hợp nguồn công suất đang ngắt — UNKNOWN.

## Thay đổi

| File | Nội dung |
| --- | --- |
| `tools/switch_firmware.py` (mới) | Chuyển app0 Robot ⇄ IoT: bắt buộc `--motor-power-off`, by-id ESP32 ≠ LiDAR, `fuser` rảnh, MAC/chip/secure flags/16 MB; đọc và `verify_flash` boot region, partition, NVS, otadata, app0 vào `diagnostics/backups/firmware_switch/<thời điểm>_to_<đích>/` (0600, SHA256SUMS); nhận diện robot-2.0.4/robot/iot/robot_io_check/unknown; layout phải trùng layout tham chiếu đã boot cả hai firmware (otadata tham chiếu hoặc trống), khác thì BLOCKED trừ `--restore-layout`; gõ `NAP ROBOT`/`NAP IOT`; ghi rồi verify; giữ board ở bootloader. Robot chỉ ghi binary 2.0.4 SHA256 `9b06fc07…af9d`. IoT chỉ ghi bản sao lưu IoT đã verify (kèm NVS trừ `--keep-nvs`). |
| `diagnostics/reports/firmware_switch/test_switch_firmware.py` (mới) | 15 ca với esptool giả dựa trên file. |

Không đổi firmware source, bridge, launch, calibration, GPIO/I²C, watchdog hay
source IoT. Chưa ghi flash.

## Regression

15/15 PASS_OFFLINE: IoT→Robot, khứ hồi khôi phục đúng từng byte IoT app0+NVS,
`--keep-nvs`, đã đúng đích không ghi, sai câu xác nhận, 2.0.3→2.0.4, bootloader
khác bị chặn và `--restore-layout`, otadata trống/lạ, sai MAC, thiếu bản IoT,
hash Robot sai, thiếu `--motor-power-off`, nhận diện 4 ảnh lưu, cổng LiDAR/mất
cổng. [Log](../../results/firmware_switch.20261205_214800/offline_tests.log).
Không chạy lại regression firmware/bridge vì không đổi.

## Giới hạn và quyết định

- Esptool thật chưa chạy qua công cụ; lần đầu dùng là kiểm thử phần cứng, cần
  người dùng xác nhận ngắt công suất và gõ câu xác nhận.
- Ảnh IoT do Arduino IDE (core 3.x) nạp có thể ghi bootloader mới; công cụ sẽ
  BLOCKED nếu khác layout tham chiếu.
- Robot/IoT vẫn không chạy đồng thời; khuyến nghị dài hạn là hai ESP32.
- Checkpoint B NO-GO; motion allowlist rỗng; `main_imu_verified=false`.
