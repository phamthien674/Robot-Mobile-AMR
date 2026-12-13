# Bước 0 · IMU không phát topic · 2026-12-05T22:15:01+07:00

**GO_OFFLINE · NO_GO_MOTION.** Manifest 45/45 khớp trước sửa; backup 5 file tại
`diagnostics/backups/iot_detect.20261205_221310/` (SHA256SUMS). Không mở Serial/flash.

## Nguyên nhân (bằng chứng đọc)

| Thời điểm | Bằng chứng | Kết luận |
| --- | --- | --- |
| 21:47 | `firmware_switch/20261205_214741_to_robot` PASS_WRITE_VERIFIED | IoT → Robot 2.0.4 |
| 21:51 | `20261205_215123_to_iot` PASS_WRITE_VERIFIED | Robot 2.0.4 → IoT |
| 21:59 | `20261205_215904_to_robot` CANCELLED, current=iot | Board **đang chạy IoT**; không đọc MPU 0x69 |
| 22:10 | launch.log: rsp, tf_markers, rviz2, static TF, hclidar | `robot_preview.launch.py`, **không có usb_bridge/Madgwick** |

Không có bằng chứng MPU Robot hỏng. LiDAR phát điểm bình thường.
[Chi tiết](../../results/iot_detect.20261205_221310/evidence_cause.md)

## Thay đổi (chỉ Python/launch)

- `serial_protocol.py`: `IOT_MARKERS`, `foreign_firmware()`; `parse()` không đổi.
- `usb_bridge`: dòng IoT → `reason=IOT_FIRMWARE_DETECTED` (2 s), cảnh báo log 5 s
  kèm lệnh `tools/switch_firmware.py robot`. Session/ARM/V/watchdog/allowlist không đổi.
- `qt_robot_panel.py`: thẻ ESP32/IMU hiện firmware IoT và lệnh chuyển.
- `robot_preview.launch.py`: LogInfo không có /imu, dùng `python3 app.py`.
- Test: 3 ca bridge/launch mới, 1 kiểm tra GUI offscreen.

## Regression

`run_main_imu_offline.sh` 12/12 nhóm trước và sau sửa (28 regression, 8 bridge/IMU,
compat, probe, firmware mock, 22 fault injection, ma trận 13/27 STOP giữ nguyên);
GUI monitor smoke, test launcher, 15 test switch PASS_OFFLINE; overlay giám sát
build lại, 3 lệnh legacy vẫn mode 644. [Log](../../results/iot_detect.20261205_221310/)

## Còn lại

Live: người dùng chuyển lại Robot (gõ `NAP ROBOT`), probe, mở `python3 app.py`.
Overlay mặc định `install/` vẫn cũ; preview chạy từ đó chưa có thông báo mới.
Checkpoint B NO-GO; `main_imu_verified=false`.
