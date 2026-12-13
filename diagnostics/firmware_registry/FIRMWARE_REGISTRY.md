# Firmware Registry — ESP32-S3

Phiên rà soát 03B.1-HW-TEST lúc 15:36 ngày 2026-12-05. Registry tham
chiếu file đã lưu, không nhân bản ảnh. Lần đối chiếu runtime có HELLO
gần nhất là Robot 2.0 tại 03A. Bằng chứng flash mới nhất là **UNKNOWN_IMAGE**
trong app0 ở A2. Bản readback tại A2 không có handshake runtime.
[Phân vùng và recovery](../reports/stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md) ·
[Đối chiếu image và segment](../results/stage_03B1_hw_test/recovery_review.Vdbegm/image_comparison.json)

| Firmware | Dự án và source | Version, ELF build ID, protocol | Ảnh / byte / SHA256 | Nghiệm thu |
| --- | --- | --- | --- | --- |
| doan-drive-2.0 | Robot, [source lịch sử đã sao lưu](../backups/stage_03B1_fix/firmware/robot_drive/robot_drive.ino) | 2.0, `d3642f4723d63a8f05109ddcdad372afad138a931d7ff1c81e1a067950fce7cb`, v2 | [App](../results/stage_03/firmware/robot_drive.ino.bin), 286.960 B, `4aee5db6bb4e0e5af4a5e862b0f85e84dadb674b2d1f6b61be5a319b5dcc8e9d` | Flash, verify và HELLO ở 03A; hiện không khớp app0, bridge mới chỉ monitor. |
| doan-drive-2.0.1 | Robot, [source lịch sử đã sao lưu](../backups/stage_03B1_verify/firmware/robot_drive/robot_drive.ino) | 2.0.1, `4455a703b8d610d91e71919213d5801e004656fe221dc81900e43cf89bf5b1e8`, v2 | [App](../results/stage_03/03b1_fix/firmware/robot_drive.ino.bin), 287.936 B, `d367801793c4b4e3a5dfab1bf4401ece2df94bdf9762f846b09de5defcecc8c6` | Build offline; khe commit V đã tái hiện, bridge mới chỉ monitor. |
| doan-drive-2.0.2 | Robot, [source hiện tại](../../firmware/robot_drive/robot_drive.ino) | 2.0.2, `4d26e4d35d26530c1166edc1537515183dfc595c2c669370527397039c0226b6`, v2 | [App](../results/stage_03B1_verify/run.YFwjYR/firmware/robot_drive.ino.bin), 287.952 B, `d216d141632074cae0d016ecee7f71808dcb21e98e86bc09db17b3082026d189` | Regression/build PASS_OFFLINE; chưa nạp, STOP timing mô hình FAIL 13/27. |
| UNKNOWN_IMAGE | Dự án và source UNKNOWN; descriptor project `arduino-lib-builder` | Descriptor `6671d0b`, ELF `0373072b4b20a668b0480c74b13f2ca9691b3d098446ecb857267a58b754e`, protocol UNKNOWN | [Backup manifest](../backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/SHA256SUMS), slot 1.310.720 B, `19baae5d34f486b41924af5dc642cdeb0041ec2620d52b0d0571acb560f02b87` | App0 verified với flash, checksum/hash ảnh hợp lệ, nguồn chưa nhận dạng. |

Các build Robot dùng FQBN `esp32:esp32:esp32s3`, Arduino Core 2.0.17
và ESP-IDF 4.4.7, DIO/80 MHz/4 MB, partition default, USB CDC off
theo options và ảnh. Source Robot dùng UART 115200, I²C0 GPIO8/9
100 kHz, MKE-M18 0x40, MPU 0x68, encoder trái GPIO4/5 và phải GPIO6/7.
Đây là mapping source; wiring thực tế vẫn chưa đủ bằng chứng.
UNKNOWN_IMAGE báo ESP-IDF v5.5.5 và header DIO/80 MHz/4 MB; FQBN,
Arduino Core, wiring và toolchain đầy đủ chưa xác nhận.
[Options 2.0](../results/stage_03/firmware/build.options.json) ·
[Options 2.0.1](../results/stage_03/03b1_fix/firmware/build.options.json) ·
[Options 2.0.2](../results/stage_03B1_verify/run.YFwjYR/firmware/build.options.json)

Phần ảnh UNKNOWN_IMAGE có checksum/hash xác thực đến cuối digest là
**957.904 byte**, SHA256 phần ảnh
`437be492af9ade703a3061baec8cf4404f20c9f11540666b36c6b8cb4e4df0ed`.
SHA256 toàn slot ở bảng giữ nguyên. Bản backup trước 03A có SHA256
toàn slot `882184a9184c318c4a2194b45a85430a3724cb9272a310a26dd7158c59451255`;
chỉ một trong sáu segment có hash trùng và toàn ảnh khác. Không xác lập
MATCH_KNOWN_IOT_IMAGE hoặc PROBABLE_SOURCE_MATCH từ một segment, descriptor
hoặc IDF. Chưa cung cấp đường dẫn IoT để đối chiếu source, binary hay build.

Metadata chọn app0 tại 0x10000, size 0x140000. Khôi phục ảnh trước lần đổi
tiếp theo dùng **backup a2.Ylg7fL**, trong phạm vi app0 và sau phê duyệt
riêng. Backup trước 03A là mốc lịch sử khác. Xem bảng vùng dữ liệu/NVS và
điều kiện trước lần boot Robot trong hồ sơ recovery.

## Cập nhật sau khi nhận source IoT · 2026-12-05

| Dấu nhận dạng | Bằng chứng |
| --- | --- |
| Tên đăng ký chính thức | UNKNOWN_IMAGE, exact chưa khớp artifact gốc |
| Dự án có khả năng | IoT Robot Left, PROBABLE_SOURCE_MATCH với 10 marker thuộc phần ảnh A2 |
| Source | `/mnt/c/Users/Admin/Downloads/iot/ESP32_Robot_Left_IoT/ESP32_Robot_Left_IoT.ino` |
| Build | Descriptor `6671d0b`, ESP-IDF v5.5.5 trên ảnh; không tìm thấy IoT app bin/ELF hoặc build options. Core IoT UNKNOWN. |
| Mapping source | ESP32-S3, GPIO8/9 100 kHz, MKE 0x40, MPU6500 0x68, encoder GPIO4/5 và 6/7, ESTOP tùy chọn GPIO10 |
| Khôi phục | Backup A2 app0 đã verify, kế hoạch app-only; bảo toàn NVS trước lần chuyển app. Không xác nhận full-system recovery. |

Firmware hiện đang chạy vẫn UNKNOWN; readback và marker là bằng chứng
ảnh trên flash. Ba ảnh Robot ở bảng trên giữ nguyên.
[Phân tích IoT](../reports/stage_03B1_hw_test/ROBOT_IOT_SOURCE_ANALYSIS.md).

## Robot doan-drive-2.0.3 · 2026-12-05

- Source `firmware/robot_drive/robot_drive.ino`, MPU chính 0x69, protocol v2.
  Toolchain giữ Arduino Core 2.0.17, ESP-IDF 4.4.7 và FQBN
  `esp32:esp32:esp32s3` DIO/80 MHz/4 MB, default partition.
- 288.000 byte, SHA256 `4246fec617395466fe6d0cb86355099157828bc1154ca4ba65e3b7809d1d341c`.
  ELF build ID `1c76c29608c834d929772bc129841ee93639298899887b5f10a28c5be33bc8b0`.
- Mở monitor, ARM/V khóa ở bridge. PASS_OFFLINE cho build và kiểm thử
  MPU/protocol. STOP thời hạn vẫn FAIL 13/27. Chưa nạp, NOT READY.
- Readback A2 vẫn UNKNOWN_IMAGE exact. Backup app0 và phạm vi đọc NVS
  riêng giữ nguyên. Bản 2.0.2 ở mục lịch sử.
  [Binary](../results/stage_03B1_hw_test/main_imu_2_0_3/firmware/robot_drive.ino.bin) ·
  [Manifest](../results/stage_03B1_hw_test/main_imu_2_0_3/firmware/SHA256SUMS) ·
  [Báo cáo](../reports/stage_03B1_hw_test/MAIN_IMU_ADDRESS_CHANGE.md).

## Đối chiếu Pha A · 2026-12-05T16:25+07:00

Không có artifact mới, không có lần nạp nào. Đối chiếu lại read-only:
binary 2.0.3 288.000 B vẫn SHA256 `4246fec6…341c`, ELF build ID
`1c76c296…3bc8b0`; app0 `UNKNOWN_IMAGE` vẫn SHA256 slot `19baae5d…2f02b87`;
manifest backup và partition layout không đổi. Firmware runtime vẫn
**UNKNOWN**; 2.0.3 chưa nạp, NOT READY. Overlay ROS mặc định không khớp
source 2.0.3 (bridge cũ, thiếu parser) nên không dùng.
[Báo cáo Pha A](../reports/stage_03B1_hw_test/PHASE_A_OFFLINE_READINESS.md) ·
[Kế hoạch FLASH nháp](../reports/stage_03B1_hw_test/FLASH_PLAN_2_0_3_DRAFT.md)

## NVS backup · 2026-12-05T16:45+07:00

NVS `0x9000 + 0x5000` (20.480 B) đã đọc hai lần, giống nhau, SHA256
`9b863da233130b8004033d771d280379a0fe3815c80033d5e6149956f316486b`,
`verify_flash` OK; backup tại
`diagnostics/backups/stage_03B1_hw_test/firmware/nvs.20261205_164546/`
(quyền 0600). app0 recheck vẫn `19baae5d…2b87` → không ghi flash.
Không có artifact firmware mới; 2.0.3 vẫn chưa nạp, runtime UNKNOWN.
[Chi tiết](../reports/stage_03B1_hw_test/FIRMWARE_READBACK_AND_RECOVERY.md)

## Robot 2.0.4 và sketch chẩn đoán MPU

- App0 đã ghi và xác minh là `robot-io-check-mpu-v1`, người dùng đã boot
  và thu ACK/WHO_AM_I. Backup Robot 2.0.3 và NVS giữ tại
  `pre_mpu_fixture.2azJ84`. [Binary chẩn đoán](../results/stage_03B1_hw_test/mpu_fixture.2uw3RM/firmware/robot_io_check.ino.bin).
- Robot 2.0.4 hỗ trợ WHO_AM_I 0x70 tại địa chỉ Robot 0x69, giữ v2 và
  motion allowlist rỗng. Build 288.000 byte bằng Core 2.0.17,
  FQBN esp32:esp32:esp32s3, DIO/80 MHz/4 MB; ELF ID `305ed421b1670243472b4ee047d289f69095ab29e196475c98df38cb5ed2b159`.
  SHA256 `9b06fc0718afca8d9cca9d5ad336ef861f0962ae9063c4ec6c3d2f7086b5af9d`. PASS_OFFLINE, chưa được duyệt ghi hay nghiệm thu
  runtime. [Bản sửa](../reports/stage_03B1_hw_test/MPU6500_ROBOT_FIX.md) ·
  [Binary 2.0.4](../results/stage_03B1_hw_test/mpu6500_fix.seFVA2/firmware/robot_drive.ino.bin).

### Robot 2.0.4 — cập nhật hardware

Robot 2.0.4 được ghi và verify tại app0 trên ESP32-S3. Probe người dùng sau
boot báo v2, DISARMED 165/165, có mẫu IMU 165/165, không imu:null.
Giữ ngắt công suất và main_imu_verified=false trong giai đoạn kiểm trục
và hiệu chuẩn. [Log và probe](../results/stage_03B1_hw_test/flash_2_0_4.FdGXv9/).

## Runtime 21:40 và công cụ chuyển firmware

Probe người dùng nhận log văn bản của sketch IoT `ESP32_Robot_Left_IoT`
thay vì HELLO v2 của Robot 2.0.4; app0 đã bị nạp lại từ sau 19:46, hash ảnh
chưa readback. `tools/switch_firmware.py` lưu mỗi lần chuyển vào
`diagnostics/backups/firmware_switch/` (app0, NVS, layout, SHA256SUMS, metadata)
và chỉ ghi Robot 2.0.4 SHA256 `9b06fc07…af9d` hoặc bản IoT đã sao lưu.
[Bằng chứng](../results/firmware_switch.20261205_214800/).

## Robot+IoT gộp — doan-drive-2.1.0-iot (20261205_222614)

Một firmware cho board dùng chung: mã Robot 2.0.4 biên dịch nguyên vẹn (USB v2, chủ động cơ
duy nhất) + IoT rung trái (SoftAP 192.168.200.165, MPU6500 0x68 FIFO 200 Hz, cửa sổ 400 mẫu,
một POST /api/raw). Bỏ lái HTTP, thư viện MKE, encoder x4 và mọi Serial của IoT. I²C rung chỉ
chạy khi state ≠ RUNNING; task HTTP ghim core 0. Build Core 2.0.17, FQBN esp32:esp32:esp32s3,
DIO/80 MHz/4 MB, `-I firmware`. 754.960 byte; SHA256 `638a75c7b30850c783a73293268b49cd472fee8407f43eea912a5c4cb15c6318`;
ELF `0b563d00702b0fe3e180beaed2c56824c0c416a6414c7d0b2acccd05f8bffd62`. Bản Robot thuần rebuild chỉ khác 64 byte descriptor/hash so với 2.0.4.
PASS_OFFLINE; chưa ghi lên board tại thời điểm lập mục này. Motion allowlist vẫn rỗng.
[Bằng chứng](../results/robot_iot.20261205_222614/).
Cập nhật 23:25: đã ghi + verify trên ESP32-S3 (MAC 90:70:69:f6:d6:50); probe DISARMED PASS, 248/248 mẫu IMU, 24,8 Hz.

## Robot doan-drive-2.0.5 · 2026-12-06 (20261206_124441)

| Version | Source | App | Trạng thái |
| --- | --- | --- | --- |
| doan-drive-2.0.5 | [robot_drive.ino](../../firmware/robot_drive/robot_drive.ino), `03b8fd454298a4950f68563dd0037f21e4bfcb85b67bca05d56e7435ab5fd85f`, v2 | [App](../results/fw_2_0_5.20261206_124441/firmware/robot_drive.ino.bin), 288000 B, `62f207283e4fa99f1880a2ef83bfb25eb00f06de69763477ddc4d77054822698` | Build + regression 13/13 PASS_OFFLINE. CPR 451,75/450,95; xung 40 ms. **Đã nạp 12:56 06-12** qua switch_firmware (verify SHA256); probe DISARMED PASS 33 Hz, imu_null 0 sau khi rút/cắm USB ([bằng chứng](../results/fw_2_0_5.20261206_124441/hardware/operator_probe_after_power_cycle.json)). Chuyển động NO-GO. [Báo cáo](../reports/fw_2_0_5/FIRMWARE_2_0_5.md) |

## Robot doan-drive-2.0.6 · 2026-12-06 (20261206_145114)

| Version | Source | App | Trạng thái |
| --- | --- | --- | --- |
| doan-drive-2.0.6 | [robot_drive.ino](../../firmware/robot_drive/robot_drive.ino), `bc959afb6b67df40b03e8a2d2c64e87d941c003bd39d40b62392f0dd4fb3eb08`, v2 | [App](../results/fw_2_0_6.20261206_145114/firmware/robot_drive.ino.bin), 288192 B, `007ec98884b141776ed18d28b653357a4ccbc19bdf795ffad38b3f9b9d975c70` | PWM % → MKE-M18 0–255 + chẩn đoán CONTROL_TIMING (`ct`, `i2c_max_us`, `imu_max_us`). Build + regression 13/13 PASS_OFFLINE. **Đã nạp ~15:00**; bench 15:01: bánh quay đúng chiều, FAULT ct=3 (race Serial) ⇒ thay bằng 2.0.7. Chuyển động NO-GO. [Báo cáo](../reports/fw_2_0_6/FIRMWARE_2_0_6.md) |

## Robot doan-drive-2.0.7 · 2026-12-06 (20261206_150312)

| Version | Source | App | Trạng thái |
| --- | --- | --- | --- |
| doan-drive-2.0.7 | [robot_drive.ino](../../firmware/robot_drive/robot_drive.ino), `8f183be512f57141bf6c1195839ed2368a8d8533621d250660dd5a1ee8688142`, v2 | [App](../results/fw_2_0_7.20261206_150312/firmware/robot_drive.ino.bin), 288192 B, `1532c414a5e92d399a75b6e6d2a18823aebe5c9c8bc3a1b7a1ad04b3e2e46569` | 2.0.6 + sửa race backlog Serial (chỉ FAULT khi đọc đủ 96 B mà còn dữ liệu). Runner 14/14 PASS_OFFLINE. Chưa nạp. Chuyển động NO-GO. [Báo cáo](../reports/fw_2_0_7/FIRMWARE_2_0_7.md) |

## doan-drive-2.0.8 · 2026-12-06 15:33 · PASS_OFFLINE, chưa nạp
- Artifact `diagnostics/results/fw_2_0_8.20261206_153009/firmware/robot_drive.ino.bin` 297856 B, SHA256 464e68fd0e2f714856e549979be22ef49c6c7a7f0636fcfb2d951e4c89bd88f5
- Hàng đợi 4 dòng lệnh + telemetry `drop`; khôi phục bus I²C lúc boot + telemetry `bus`. drive_safety.h không đổi.
- Báo cáo `diagnostics/reports/fw_2_0_8/FIRMWARE_2_0_8.md`. Đăng ký trong tools/switch_firmware.py (robot-2.0.7 chuyển vào ROBOT_PREVIOUS).
