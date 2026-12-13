# 03B.1-HW-TEST · Pha A offline — 2026-12-05T16:25+07:00

**GO_OFFLINE · BLOCKED_HARDWARE · NO_GO_MOTION · PHASE_A_COMPLETE.**
Phiên tiếp nối sau đánh giá handover. Chỉ thực hiện phần offline độc lập:
Bước 0, đối chiếu drift, rà soát recovery/NVS, soạn kế hoạch FLASH. Không
mở Serial, không đọc thêm flash, không ghi flash, không cấp công suất.
Checkpoint B giữ **NO-GO**; `flash: NOT_AUTHORIZED`.

## 1. Quyết định của người dùng trong phiên

| Vấn đề | Quyết định |
| --- | --- |
| Đọc NVS `0x9000 + 0x5000` | **Chưa cho phép**; chỉ làm Pha A offline. |

> Cập nhật 16:45 +07:00: người dùng đã phê duyệt riêng việc **chỉ đọc NVS**
> và thao tác đã hoàn tất ở phiên sau. Xem
> [FIRMWARE_READBACK_AND_RECOVERY.md](FIRMWARE_READBACK_AND_RECOVERY.md)
> mục *NVS backup hoàn tất*. Bảng quyết định trên giữ nguyên làm lịch sử.
| Dữ liệu bench 03/12 | **Ghi nhận vào baseline là legacy**, không dùng làm bằng chứng cho 2.0.x. |
| Phạm vi workspace | Chỉ `~/DoAn_Robot` là workspace chính thức; thư mục ở home ngoài phạm vi (chỉ ghi chú). |

## 2. Bước 0 — đối chiếu hiện trạng (read-only)

Baseline đọc từ `diagnostics/baseline/SYSTEM_BASELINE.yaml` revision 11
(`evidence_time 2026-12-05T16:01:53+07:00`). Không có Git trong workspace;
đối chiếu bằng checksum và manifest.

| Hạng mục | Kết quả | Bằng chứng |
| --- | --- | --- |
| Source inventory | 44/44 file khớp `workspace.sha256`, 0 lỗi | `results/stage_03B1_hw_test/main_imu_2_0_3/workspace.sha256` |
| Firmware binary | 288.000 B, SHA256 `4246fec6…341c` khớp baseline/manifest | `.../firmware/SHA256SUMS` |
| App0 rollback | `old_app.bin` 1.310.720 B, SHA256 `19baae5d…2b87` khớp baseline | `backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/SHA256SUMS` |
| Partition layout | nvs 0x9000/0x5000, otadata 0xe000/0x2000, app0 0x10000/0x140000 | `a2.Ylg7fL/partition_live.csv` |
| Board/security (A2) | ESP32-S3 rev v0.2, MAC 90:70:69:f6:d6:50, flags 0, 16 MB | `a2.Ylg7fL/identity.log` |
| File thay đổi sau 16:01 | Không có | `find -newermt` |
| Baseline vs snapshot | `history/0011` giống hệt bản hiện hành | `cmp` |
| USB hiện tại | ttyACM0 = ESP32 `5CF7072537`, ttyACM1 = LiDAR `5B90000071`; user trong `dialout` | `ls -l /dev/serial/by-id`, `id` |
| Cổng ESP32 | `fuser` không thấy tiến trình (exit 1), **chưa mở cổng** | `fuser -v /dev/ttyACM0` |
| Toolchain | `esptool.py` v4.5.1, ROS 2 Humble | `--version`, `/opt/ros/humble` |
| NVS erase branch | Có trong Core 2.0.17 `esp32-hal-misc.c` (`nvs_flash_init` + `erase_range`) | source Core |
| Firmware constants | `kFirmware = doan-drive-2.0.3`, MPU `0x69` | `firmware/robot_drive/robot_drive.ino` |

Kết luận Bước 0: không có drift source/binary/backup kể từ bằng chứng 16:01;
không có bằng chứng phần cứng mới.

## 3. Phát hiện mới

1. **P1 — Overlay ROS mặc định chưa cập nhật theo source 2.0.3.**
   `install/robot_bringup/lib/robot_bringup/usb_bridge` là bản cũ 15.218 B,
   mode 644, **không có** `serial_protocol.py`; trong khi source hiện tại có
   bridge 22.516 B và parser 7.623 B (15:57 hôm nay). Bốn executable legacy
   (`usb_bridge`, `robot_control.py`, `bench_wheels`, `tune_speed`) vẫn mode
   644 trong install mặc định → bị chặn chạy, đúng trạng thái cách ly.
   **Không được chạy runtime từ overlay mặc định**; nếu cần runtime phải build
   overlay riêng từ source hiện tại và kiểm lại gate ARM/V.
2. **P2 — Hai cấu hình động học vẫn khác nhau.** `~/robot_calibration.yaml`
   (legacy, 03/12) có `track: 0.0` (chưa đo); `src/robot_bringup/config/robot.yaml`
   có `track: 0.208613076` lấy từ CAD. Track thực nghiệm vẫn chưa có.
3. **Dữ liệu bench 03/12 đã được lưu trữ.** 20 file (367.714 B) copy vào
   `diagnostics/backups/legacy_bench_20261203/`, kèm `SHA256SUMS` và README.
   Phân loại `LEGACY_PROTOCOL_ONLY / NOT_EVIDENCE_FOR_2_0_X`: chứng minh
   drivetrain/encoder/MKE-M18 từng chạy thật ở PWM 255 (4 hướng, ~10 m) và
   PI tune 0.15–0.7 m/s, nhưng thuộc giao thức cũ, trước stage_01.
4. **NVS boot-erase risk tái xác nhận.** NVS hiện do app IDF 5.5.5 ghi; app
   Robot dùng IDF 4.4.7. Nếu `nvs_flash_init()` trả `NEW_VERSION_FOUND` hoặc
   `NO_FREE_PAGES`, Arduino Core 2.0.17 xóa toàn vùng NVS 20 KiB. Đây là lý do
   bắt buộc backup NVS trước mọi lần đổi app.
5. **USB khả dụng trong phiên này** (khác Codex `libusb -99`): hai thiết bị
   hiện diện, quyền `dialout` đủ. Tuy nhiên phiên này **không mở cổng** theo
   quyết định của người dùng.

## 4. Kế hoạch FLASH (bản nháp, chưa được duyệt)

Đã soạn [FLASH_PLAN_2_0_3_DRAFT.md](FLASH_PLAN_2_0_3_DRAFT.md): danh tính
artifact, offset `0x10000`, vùng sector `[0x10000, 0x57000)` (71 sector),
lệnh write/verify/readback, vùng cấm, tác động IoT/NVS, rollback app0,
tiêu chí abort và mẫu phê duyệt. Trạng thái: **NOT_AUTHORIZED**.

## 5. Trạng thái checkpoint và blocker

Checkpoint B **NO-GO** giữ nguyên. Blocker hiện tại:

- `hard_stop_time_bound: UNVERIFIED`; mô hình STOP còn **13/27** ca vi phạm.
- I²C WCET và timing thật trên board chưa đo.
- Ngắt công suất độc lập chưa xác minh.
- Danh tính vật lý hai MPU (AD0/WHO_AM_I/vị trí/trục) chưa xác minh.
- NVS chưa backup (người dùng hoãn).
- Firmware runtime hiện tại UNKNOWN.

## 6. Việc tiếp theo

1. (Cần người dùng) Xác nhận đủ điều kiện an toàn để mở cổng ESP32 → backup
   NVS `0x9000 + 0x5000`, verify, lưu `0600`.
2. (Offline, làm được ngay) Build overlay riêng từ source hiện tại và kiểm
   gate ARM/V + parser 2.0.3; không chạy với robot.
3. (Offline) Đo/đối chiếu AD0 và danh tính MPU bằng kế hoạch thủ công —
   cần người dùng thao tác vật lý.
4. Chỉ sau khi đủ 1–3 và có phê duyệt riêng mới xét Checkpoint FLASH.
5. Đóng P0 STOP timing (đo trên board hoặc ngắt công suất độc lập) trước
   mọi thử chuyển động.

## 7. File thay đổi trong phiên

- Thêm: `diagnostics/reports/stage_03B1_hw_test/PHASE_A_OFFLINE_READINESS.md`
  (báo cáo này), `FLASH_PLAN_2_0_3_DRAFT.md`.
- Thêm: `diagnostics/backups/legacy_bench_20261203/` (20 file + manifest + README).
- Cập nhật: preflight, `CHECKPOINT_B_RESULTS.md`,
  `ACTUAL_HARDWARE_VERIFICATION.md`, `HARDWARE_SAFETY_READINESS.md`,
  `FIRMWARE_REGISTRY.md`, baseline revision 12.
- Không sửa source firmware, cấu hình ROS, hay bất kỳ artifact firmware nào.

## 8. Bằng chứng

- Baseline: `diagnostics/baseline/SYSTEM_BASELINE.yaml` (revision 12).
- Inventory: `diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/workspace.sha256`.
- Backup app0: `diagnostics/backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/`.
- Legacy bench: `diagnostics/backups/legacy_bench_20261203/SHA256SUMS`.
- Kế hoạch flash: `diagnostics/reports/stage_03B1_hw_test/FLASH_PLAN_2_0_3_DRAFT.md`.
