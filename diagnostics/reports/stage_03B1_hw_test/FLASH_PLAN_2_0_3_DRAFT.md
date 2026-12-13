# Kế hoạch FLASH 2.0.3 (DRAFT) — 03B.1-HW-TEST

**Trạng thái: NOT_AUTHORIZED · KHÔNG CHẠY.** Tài liệu này chỉ là bản nháp
chuẩn bị offline (Pha A). Không có lệnh nào trong đây được thực thi trong
phiên này. Checkpoint B vẫn **NO-GO**, `flash: NOT_AUTHORIZED`.

- Ngày soạn: 2026-12-05T16:25+07:00
- Nguồn: [MAIN_IMU_ADDRESS_CHANGE.md](MAIN_IMU_ADDRESS_CHANGE.md) ·
  [FIRMWARE_READBACK_AND_RECOVERY.md](FIRMWARE_READBACK_AND_RECOVERY.md) ·
  [SYSTEM_BASELINE.yaml](../../baseline/SYSTEM_BASELINE.yaml)
- Binary: `diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware/robot_drive.ino.bin`
- Manifest: `diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware/SHA256SUMS`

## 1. Danh tính artifact

| Trường | Giá trị |
| --- | --- |
| Version / protocol | doan-drive-2.0.3 / v2 |
| Kích thước ảnh | 288.000 byte (0x46500) |
| SHA256 | `4246fec617395466fe6d0cb86355099157828bc1154ca4ba65e3b7809d1d341c` |
| ELF build ID | `1c76c29608c834d929772bc129841ee93639298899887b5f10a28c5be33bc8b0` |
| FQBN / Core / IDF | `esp32:esp32:esp32s3` / Arduino Core 2.0.17 / ESP-IDF 4.4.7 |
| Flash options build | DIO / 80 MHz / 4 MB / partition default |
| Board | ESP32-S3 rev v0.2, MAC 90:70:69:f6:d6:50 (lần xác minh A2) |
| Cổng đích | `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00` (ttyACM0) |
| Cổng cấm chạm | `/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B90000071-if00` (LiDAR, ttyACM1) |
| esptool | `~/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py` (v4.5.1) |

Trước khi ghi phải tính lại SHA256 của binary và đối chiếu manifest; nếu
khác, dừng và điều tra, không ghi.

## 2. Bản đồ phân vùng và phạm vi ghi

Layout lấy từ A2 (`partition_live.csv`), đã khớp 03A:

| Vùng | Offset | Size | Ghi trong kế hoạch này |
| --- | --- | --- | --- |
| bootloader | 0x0 | 0x8000 | **CẤM** |
| partition table | 0x8000 | 0x1000 | **CẤM** |
| nvs | 0x9000 | 0x5000 | **CẤM** (cần backup riêng trước) |
| otadata | 0xe000 | 0x2000 | **CẤM** (giữ boot selection) |
| app0 (ota_0) | 0x10000 | 0x140000 | **GHI** phần ảnh |
| app1 (ota_1) | 0x150000 | 0x140000 | **CẤM** |
| spiffs | 0x290000 | 0x160000 | **CẤM** |
| coredump | 0x3f0000 | 0x10000 | **CẤM** |
| eFuse / security | — | — | **CẤM** |

Phạm vi thực tế bị xóa/ghi:

- Ảnh: `0x10000 .. 0x56500` (288.000 byte).
- Sector bị ảnh hưởng (4 KiB): `[0x10000, 0x57000)` = 71 sector = 290.816 byte.
- Kết thúc vùng ghi `0x57000` < app0 end `0x150000` → không chạm app1.

Không dùng `erase_flash`, không `--erase-all`, không ghi bootloader/partition,
không đổi flash mode/size/scheme, không đổi slot OTA.

## 3. Điều kiện tiên quyết (tất cả phải đạt)

1. Phê duyệt FLASH riêng bằng văn bản của người dùng cho đúng SHA256 trên.
2. NVS đã backup + verify (`0x9000`, `0x5000`), lưu `0600`, không in nội dung.
3. App0 rollback `a2.Ylg7fL/old_app.bin` đã verify lại SHA256
   `19baae5d34f486b41924af5dc642cdeb0041ec2620d52b0d0571acb560f02b87`.
4. Xác minh lại board: MAC, security flags 0, flash 16 MB, partition table,
   otadata đang chọn app0 `0x10000`, khớp bằng chứng A2.
5. Nguồn công suất động cơ đã ngắt vật lý; đúng cổng ESP32 đang rảnh
   (`fuser` sạch); không mở/reset cổng LiDAR.
6. Không tiến trình nào khác giữ cổng; robot kê chắc, bánh rời sàn.
7. Ghi nhận `authorization.txt` (nội dung phê duyệt, thời điểm, người duyệt).

Nếu bất kỳ mục nào không đạt: dừng, không ghi.

## 4. Lệnh dự kiến (chỉ sau khi đủ điều kiện)

```bash
cd ~/DoAn_Robot
set -o pipefail
umask 077
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
bin=diagnostics/results/stage_03B1_hw_test/main_imu_2_0_3/firmware/robot_drive.ino.bin
r=$(mktemp -d "$PWD/diagnostics/results/stage_03B1_hw_test/flash_2_0_3.XXXXXX")

sha256sum "$bin"                       # phải bằng 4246fec6...341c
python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200 \
  --no-stub flash_id                    # xác nhận MAC/flash trước khi ghi

python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200 \
  write_flash --flash_mode dio --flash_freq 80m --flash_size 4MB \
  0x10000 "$bin" 2>&1 | tee "$r/write_flash.log"

python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200 \
  verify_flash --flash_mode dio --flash_freq 80m --flash_size 4MB \
  0x10000 "$bin" 2>&1 | tee "$r/verify_flash.log"

python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200 \
  read_flash 0x10000 0x47000 "$r/app0_region_readback.bin" \
  && sha256sum "$r/app0_region_readback.bin" | tee "$r/readback.sha256"
```

- Không tăng baud trong lần ghi đầu; CH343/WSL có thể không ổn định ở baud cao.
  Nếu cần, chỉ đổi sau khi ghi/verify thành công ở 115200.
- `--no-stub` chỉ dùng cho thao tác đọc/nhận dạng; khi ghi dùng stub mặc định
  của esptool. Không thêm tùy chọn ngoài kế hoạch.
- Lưu đầy đủ log, exit code, `write_flash.log`, `verify_flash.log`,
  `readback.sha256`, `image_info` sau khi ghi.

## 5. Tác động tới IoT và dữ liệu bền

- App0 hiện là `UNKNOWN_IMAGE` (`PROBABLE_SOURCE_MATCH` với source IoT, 10
  marker, descriptor `6671d0b`, ESP-IDF v5.5.5). Ghi 2.0.3 sẽ **xóa ảnh IoT
  khỏi app0**; chỉ khôi phục được bằng backup `a2.Ylg7fL/old_app.bin`.
- **Rủi ro NVS:** `esp32-hal-misc.c` của Arduino Core 2.0.17 gọi
  `nvs_flash_init()`; nếu trả `NO_FREE_PAGES` hoặc `NEW_VERSION_FOUND` thì
  `esp_partition_erase_range()` toàn vùng NVS rồi init lại. NVS hiện do
  app IDF 5.5.5 ghi; app Robot dùng IDF 4.4.7 → có thể format lại NVS ngay
  lần boot đầu. Cấu hình Wi-Fi/provisioning/threshold/calibration trong NVS
  (nếu có) sẽ mất nếu chưa backup.
- app1, SPIFFS, coredump không bị lệnh app-only chạm tới, nhưng nội dung
  thực tế vẫn UNKNOWN và chưa backup.
- Không xác nhận full-system recovery; chỉ có rollback app0.
- `otadata` giữ nguyên → boot vẫn chọn app0; sau khi ghi, app0 là 2.0.3.

## 6. Rollback (khi được duyệt riêng)

1. Xác minh lại MAC/security/flash/partition/otadata và hash backup.
2. `write_flash --flash_mode dio --flash_freq 80m --flash_size 4MB 0x10000`
   với `diagnostics/backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/old_app.bin`
   (1.310.720 byte).
3. `verify_flash` lại toàn slot; so SHA256 toàn slot với
   `19baae5d34f486b41924af5dc642cdeb0041ec2620d52b0d0571acb560f02b87`.
4. Nếu NVS đã bị format và có backup NVS được duyệt, phục hồi riêng vùng
   `0x9000` + `0x5000` + verify; nếu chưa có backup, ghi nhận mất dữ liệu
   NVS là giới hạn đã biết.
5. Ghi log, cập nhật registry/baseline; không tự boot kiểm tra khi chưa có
   phê duyệt.

## 7. Tiêu chí dừng/abort

- MAC, security flags, flash size, partition table hoặc otadata khác A2.
- Cổng bận, `fuser` lỗi, hoặc xuất hiện thiết bị lạ.
- SHA256 binary khác manifest, hoặc backup rollback không verify.
- Bất kỳ lỗi write/verify, reset bất thường, hay nghi ngờ nguồn chưa ngắt.
- Có bất kỳ chuyển động hoặc tiếng động cơ trong lúc thao tác.

Dừng ngay, không thử offset khác, không "flash lại cho chắc".

## 8. Bằng chứng cần lưu sau khi (nếu) thực hiện

- `authorization.txt`, `write_flash.log`, `verify_flash.log`,
  `readback.sha256`, `app0_region_readback.bin`.
- `image_info` sau ghi; xác nhận descriptor/version 2.0.3.
- Cập nhật `FIRMWARE_REGISTRY.md`, `SYSTEM_BASELINE.yaml` (revision mới),
  `CHECKPOINT_B_RESULTS.md`, `ACTUAL_HARDWARE_VERIFICATION.md`.
- Chỉ sau phê duyệt riêng mới chạy HELLO/runtime; ghi firmware runtime thật.

## 9. Khối phê duyệt (để trống)

| Trường | Giá trị |
| --- | --- |
| Người duyệt | — |
| Thời điểm | — |
| SHA256 được duyệt | — |
| Điều kiện kèm theo | — |
| Quyết định | **NOT_AUTHORIZED** |
