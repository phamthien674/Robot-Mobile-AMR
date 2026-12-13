# Chuẩn bị nạp firmware v2 — Checkpoint A

**Build PASS. Upload BLOCKED, chưa có xác nhận Checkpoint A và chưa thấy
cổng ESP32 từ phiên Codex.** Chưa có bản đọc flash của firmware đang chạy.

## Artifact đã xác minh offline

- [App binary](../../results/stage_03/firmware/robot_drive.ino.bin), 286.960 byte.
- SHA256 của app
  `4aee5db6bb4e0e5af4a5e862b0f85e84dadb674b2d1f6b61be5a319b5dcc8e9d`.
- FQBN build đã dùng đúng cấu hình Nhiệm vụ 02 là **esp32:esp32:esp32s3**.
  Defaults trên core đã cài là USB Hardware CDC/JTAG, CDC On Boot Disabled,
  upload UART0/Hardware CDC, CPU 240 MHz, QIO 80 MHz, flash 4 MB và bảng phân
  vùng Default 4 MB with SPIFFS. Đây là cấu hình artifact, chưa xác nhận
  flash vật lý đang lắp. Baud giao tiếp runtime là 115200. Nếu tiến hành
  upload, chọn 115200 cho tốc độ truyền flash, theo lần trước đã thành công.
- Phiên bản công bố `doan-drive-2.0`, protocol v2, cùng giá trị trong bridge.
  Version handshake không thay cho checksum bytes đã flash.
- [SHA256SUMS](../../results/stage_03/firmware/SHA256SUMS) ·
  [Checksum nguồn](../../results/stage_03/firmware_source.sha256) ·
  [Build options](../../results/stage_03/firmware/build.options.json) ·
  [Chi tiết board](../../results/stage_03/board_details.log) ·
  [Log compile](../../results/stage_03/firmware_compile.log) ·
  [Kiểm ảnh esptool](../../results/stage_03/firmware_image.log)

## Điều kiện Checkpoint A

Trước mọi thao tác mở serial, reset hoặc nạp, xác nhận:

1. Cổng ESP32 đã đối chiếu bằng đúng dây và ID `5CF7072537`.
2. Nguồn **công suất động cơ đã ngắt vật lý**.
3. ESP32 còn được cấp nguồn logic phù hợp.
4. Serial Monitor, ROS bridge và công cụ khác đã nhả cổng ESP32.
5. Có firmware cũ để khôi phục hoặc đồng ý bước đọc/sao lưu sau khi ngắt nguồn.
6. Đồng ý rõ ràng với thao tác nạp sau khi xác minh bố cục flash.

## Quy trình sau khi được xác nhận

1. Kiểm SHA256 và lựa chọn phương án khôi phục. Nếu chưa có bản sao firmware
   cũ hoặc chưa biết slot thật, **dừng trước khi ghi**. Sau khi được phép đọc
   ở ROM bootloader, dùng esptool để xác định chip/flash và xác nhận bảng
   phân vùng cùng slot boot từ bằng chứng của board. Đọc lại phạm vi app
   slot đã xác nhận bằng `read_flash <offset> <size> old_app_slot.bin`, ghi
   SHA256 và giữ nguyên bootloader, partition table, otadata và NVS. Nếu
   phát hiện Secure Boot, mã hóa flash hoặc bố cục/slot chưa rõ, dừng để
   chọn quy trình tương thích; không dùng `--force`. Mốc `0x10000` chỉ là
   app0 trong `partitions.csv` của artifact vừa build, chưa phải slot thực tế.
2. Chỉ khi slot khởi động và độ tương thích đã xác minh, nạp **một** ảnh app
   ghi vào offset của slot đó. Không dùng Upload mặc định của IDE nếu thao
   tác đó sẽ ghi kèm bootloader, partition table hoặc otadata. Toolchain
   đang có esptool 4.5.1. [Lệnh esptool](https://docs.espressif.com/projects/esptool/en/release-v4/esp32s3/esptool/basic-commands.html) ·
   [Bố cục và slot khởi động](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/partition-tables.html)

   Lệnh tham chiếu **chưa chạy**, dùng sau khi xác nhận slot và rollback.
   Biến `confirmed_app_offset` phải lấy từ xác minh ở bước trên.

   ```bash
   cd ~/DoAn_Robot
   run="$PWD/diagnostics/results/stage_03"
   port=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
   tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
   set -o pipefail
   : "${confirmed_app_offset:?Chưa xác nhận offset slot đang boot}"
   (cd "$run/firmware" && sha256sum -c SHA256SUMS) &&
   test -c "$port" &&
   test ! -e "$run/upload.log" &&
   python3 "$tool" --chip esp32s3 --port "$port" --baud 115200 \
     write_flash "$confirmed_app_offset" "$run/firmware/robot_drive.ino.bin" \
     2>&1 | tee "$run/upload.log"
   ```

3. Ghi kết quả upload, xác nhận vùng app bằng lệnh `verify_flash` trên đúng
   offset nếu board và chế độ nạp cho phép, rồi boot lại. Giữ nguồn công
   suất ngắt. Nếu không boot, thu log/bootstrap trước khi cân nhắc khôi
   phục app cũ từ bản sao đã xác minh ở cùng slot. Bất kỳ lần ghi lại nào
   cũng cần xác nhận riêng. Không xóa toàn flash.
4. Khi được phép mở **đúng cổng ESP32** và nguồn công suất vẫn ngắt, chạy
   probe sau để lưu HELLO/SYNC, boot/session, tick, seq, tuổi và trạng thái.
   Công cụ không phát ARM, vận tốc hoặc CLEAR. Cần thoát probe trước khi
   mở bridge. Probe và driver LiDAR không dùng chung cổng.

   ```bash
   cd ~/DoAn_Robot
   set -o pipefail
   PYTHONDONTWRITEBYTECODE=1 python3 diagnostics/reports/stage_03/probe_esp32.py \
     --motor-power-off | tee "diagnostics/results/stage_03/handshake_$(date +%Y%m%d_%H%M%S).jsonl"
   ```

   Nếu probe nhận `FAULT/MOTOR_I2C`, ghi nhận handshake riêng nhưng
   **chưa đạt DISARMED**. Kiểm tra liệu việc ngắt nguồn motor có đồng thời
   ngắt logic MKE-M18 theo sơ đồ. Không cấp nguồn motor hoặc đổi dây chỉ
   để qua probe. Nếu probe không có phản hồi v2, không coi đó là chỉ báo
   duy nhất của firmware cũ; xác minh đúng cổng, port owner, reset/serial
   mode và boot output.

**Giá trị nghiệm thu hiện tại:** upload/verify on-board BLOCKED; handshake
thực, độ mới mẫu, sequence, trạng thái boot và ACK I²C BLOCKED. Probe mock PASS.

## Nhiệm vụ 03A — Checkpoint A chưa được mở

Kết quả kiểm lại ngày 05-12-2026: esptool **4.5.1** có sẵn, SHA256 binary,
build options, partition CSV và nguồn firmware khớp manifest. Sandbox vẫn
báo libusb -99, không có /dev/serial/by-id, ttyACM hay ttyUSB. Chưa nhận
được kết quả kiểm kê từ terminal thật hoặc xác nhận đã ngắt nguồn công suất
động cơ. [Log 03A](../../results/stage_03/checkpoint_03a_environment.log)

### Sau xác nhận ngắt công suất và cho phép mở/reset ESP32 — chỉ đọc

Dùng Ubuntu thật. Kiểm tra cổng Stable ID và tiến trình giữ cổng như trong
[HARDWARE_INVENTORY.md](HARDWARE_INVENTORY.md). Hai lệnh sau có thể reset
ESP32 vào ROM bootloader. Chỉ chạy khi đã xác nhận đúng cổng, nguồn logic
ESP32 vẫn cấp, nguồn công suất động cơ ngắt vật lý và cổng đã nhả.

```bash
cd ~/DoAn_Robot
set -o pipefail
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
r=$(mktemp -d "$PWD/diagnostics/results/stage_03/rom_03a.XXXXXX")
test -c "$esp" &&
PYTHONDONTWRITEBYTECODE=1 python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200 \
  --no-stub get_security_info 2>&1 | tee "$r/security.log"
```

Gửi nội dung `security.log` để xác nhận Secure Boot, Flash Encryption và
Secure Download trước khi đọc ứng dụng. Với esptool 4.5.1, ROM trả Flags
và Flash_Crypt_Cnt. Không xem lệnh trả về thành công là bằng chứng các chế
độ bảo mật đã tắt. Nếu bảo vệ đang bật, số liệu mâu thuẫn hoặc chưa diễn giải
được, dừng và không dùng lệnh ép. [Lệnh đọc thông tin bảo mật của Espressif](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/advanced-commands.html) ·
[Ý nghĩa Flash Encryption trên ESP32-S3](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/security/flash-encryption.html)

Sau khi xác nhận đủ điều kiện đọc, dùng cùng terminal và biến ở trên:

```bash
rom=(python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200)
"${rom[@]}" flash_id 2>&1 | tee "$r/flash_id.log"
```

Nếu log thiết bị và manifest cũ xác nhận bố cục Arduino với partition
table ở 0x8000, đọc 4 KiB của **bảng phân vùng**, rồi giải mã offline:

```bash
decoder="$HOME/.arduino15/packages/esp32/hardware/esp32/2.0.17/tools/gen_esp32part.py"
test ! -e "$r/partition_table.bin" &&
"${rom[@]}" read_flash 0x8000 0x1000 "$r/partition_table.bin" \
  2>&1 | tee "$r/partition_read.log" &&
python3 "$decoder" "$r/partition_table.bin" "$r/partition_live.csv"
```

Đối chiếu flash size với bảng đã đọc và xác định slot thực đang được
bootloader chọn từ boot log hoặc dữ liệu OTA đã xác minh. Chỉ có danh sách
app0/app1 chưa đủ để kết luận slot hoạt động. Nếu không xác định được,
dừng trước khi ghi. Không dựa riêng vào offset 0x10000 của ảnh build.

### Sao lưu sau khi xác nhận slot và kích thước từ board

Nhập `confirmed_app_offset` và `confirmed_app_size` từ bằng chứng vừa
xác minh. Các lệnh dưới đây chỉ đọc và xác minh bản sao, chưa được chạy.

```bash
: "${confirmed_app_offset:?Chưa xác nhận địa chỉ ứng dụng đang chạy}"
: "${confirmed_app_size:?Chưa xác nhận kích thước slot từ bảng thật}"
umask 077
backup=$(mktemp -d "$PWD/diagnostics/backups/stage_03/firmware/app.XXXXXX")
"${rom[@]}" read_flash "$confirmed_app_offset" "$confirmed_app_size" "$backup/old_app.bin" \
  2>&1 | tee "$r/app_backup.log" &&
test "$(stat -c %s "$backup/old_app.bin")" -eq "$((confirmed_app_size))" &&
"${rom[@]}" verify_flash "$confirmed_app_offset" "$backup/old_app.bin" \
  2>&1 | tee "$r/app_backup_verify.log" &&
cp "$r/partition_live.csv" "$r/flash_id.log" "$r/security.log" "$backup/" &&
{
  date -Is
  printf 'port=%s\noffset=%s\nsize=%s\n' "$esp" "$confirmed_app_offset" "$confirmed_app_size"
  stat -c 'bytes=%s' "$backup/old_app.bin"
} > "$backup/metadata.txt" &&
(cd "$backup" && sha256sum old_app.bin partition_live.csv flash_id.log security.log metadata.txt > SHA256SUMS)
```

Phương án khôi phục dự kiến là ghi lại riêng ảnh cũ vào đúng slot đã sao
lưu, sau phê duyệt riêng, rồi đọc lại để xác minh. Giữ bootloader, bảng
phân vùng, otadata, NVS và eFuse. Chưa có ảnh cũ và chưa thể xác nhận khôi
phục được cho board thật. Chỉ khi sao lưu và kiểm chứng đạt mới trình
**lệnh ghi có offset thực**, kích thước và checksum cụ thể để xin xác nhận
lần cuối. Không chạy lệnh upload tham chiếu của phần trước khi còn blocker.

### Sau upload đã được duyệt — probe 60 giây, không ARM

Khi verify xong ảnh ghi, đã boot lại và vẫn ngắt công suất, dùng:

```bash
set -o pipefail
PYTHONDONTWRITEBYTECODE=1 python3 diagnostics/reports/stage_03/probe_esp32.py \
  --port "$esp" --motor-power-off --seconds 60 \
  2> "$r/handshake_60s.stderr" | tee "$r/handshake_60s.jsonl"
```

Probe chỉ gửi HELLO và SYNC. Summary ghi tần số theo tick và theo
monotonic nhận, max gap hai miền thời gian, frame không hợp lệ/quá cỡ,
trùng, sai thứ tự, lỗi timestamp, frame quá tuổi hoặc ở tương lai, gap
sequence, boot/session và phân bố trạng thái. Nếu nhận FAULT hoặc PWM khác
0 thì ghi mẫu và summary rồi dừng. Nếu cần so reconnect, đóng probe đầu,
giữ nguồn công suất ngắt và dùng thêm `--previous-boot` và
`--previous-session` lấy từ log đầu vào thư mục log mới. Nếu port open
làm đổi boot, ghi là **reset + phiên mới**, không tính là reconnect cùng
boot. Không gửi firmware hay frame sai chủ đích lên board. Từ chối build
không tương thích đã được kiểm offline ở Stage 03; phép thử trên board thật
còn BLOCKED.

**Log 03A:** [Probe mock 60 giây, reconnect và FAULT](../../results/stage_03/probe_03a_mock.log).
Chưa đứng ở Checkpoint B. Điều kiện trước B gồm backup/rollback đã xác minh,
upload và verify thành công, handshake v2 thật, DISARMED với PWM 0 và
không tự ARM khi reconnect, ghi lại điều kiện nguồn logic MKE-M18, và chuẩn
bị ngắt công suất độc lập trên giá thử.

### Xác nhận đọc 03A

Người dùng đã xác nhận ngắt công suất, ESP32 vẫn cấp USB, cổng rảnh và cho phép mở/reset để đọc và sao lưu. Phiên Codex vẫn không thấy cổng; chưa chạy lệnh có kết nối thiết bị. Phép ghi flash chưa được cấp. [Bằng chứng](../../results/stage_03/checkpoint_03a_read_authorized.T7A0du)

### Kết quả đọc bảo mật trên ESP32 thật

Esptool 4.5.1 kết nối qua USB ID `5CF7072537` và nhận **ESP32-S3 rev v0.2**,
thạch anh 40 MHz, ROM Chip_ID 9. ROM trả **Flags 0**, **Flash_Crypt_Cnt 0**,
không báo Secure Boot hay Flash Encryption đang bật. Lệnh đọc kết thúc
bằng reset qua RTS. Bước tiếp theo là đọc flash ID và bảng phân vùng để
xác định dung lượng/slot thực tế. Chưa có bản sao lưu hoặc thao tác ghi.
[Log ROM thực](../../results/stage_03/rom_03a.hpX8WZ/security.log)

### Flash vật lý và bảng phân vùng thật

`flash_id` phát hiện **16 MB, quad SPI**. Bảng tại 0x8000 đã được đọc đủ
4096 byte và kiểm tra, khớp về offset, kích thước và subtype với manifest
build. `otadata` ở 0xe000, kích thước 8 KiB; `app0` ở 0x10000 và
`app1` ở 0x150000, mỗi slot 0x140000 byte. Bố cục đang dùng kết thúc tại
0x400000. Dung lượng vật lý khác mức build mặc định 4 MB; không đổi thông
số flash/bootloader chỉ dựa vào flash ID. Chưa xác định slot boot.
[Flash ID](../../results/stage_03/rom_03a.hpX8WZ/flash_id.log) ·
[Bảng phân vùng thật](../../results/stage_03/rom_03a.hpX8WZ/partition_live.csv)

### Chọn slot theo bản ghi OTA thật

Đã đọc đủ 8192 byte tại 0xe000. CRC của bản ghi đầu `seq=1` khớp
`0x4743989a`, trạng thái `0xffffffff` (UNDEFINED). Bản ghi thứ hai có
`seq=0`, nên khi chọn sequence lớn nhất, bootloader ưu tiên **app0 (ota_0)
tại 0x10000**. Cần xác nhận ảnh tại slot này hợp lệ trước khi xem đây là
phương án rollback. Sao lưu trọn 0x140000 byte app0, đối chiếu flash bằng
verify_flash và giữ bản đọc partition/otadata kèm metadata. Chưa ghi flash.
[Log OTA](../../results/stage_03/rom_03a.hpX8WZ/otadata_summary.log) ·
[Quy tắc bootloader ESP-IDF](https://raw.githubusercontent.com/espressif/esp-idf/v4.4.7/components/bootloader_support/src/bootloader_utility.c)

### Bản sao app0 đã xác minh — chờ duyệt ghi v2

Bản sao lúc 2026-12-05 01:17:16 +07:00 từ cổng ESP32 ID `5CF7072537`,
app0 0x10000, kích thước đủ 1.310.720 byte. `verify_flash` báo digest
matched; image checksum và validation hash hợp lệ. SHA256 old_app.bin là
`882184a9184c318c4a2194b45a85430a3724cb9272a310a26dd7158c59451255`.
Manifest backup và artifact v2 đã được kiểm lại trong workspace. Header
ảnh cũ và mới cùng Chip ID 9, DIO/80 MHz/4 MB. Board vật lý 16 MB và bảng
đang dùng nằm trong 4 MB đầu, giữ nguyên header và bootloader đang có.

Ảnh v2 286.960 byte vào app0 nhỏ hơn 0x140000. Lệnh dự kiến là esptool
4.5.1 trên cổng ESP32 đã xác nhận, baud 115200,
`write_flash 0x10000 diagnostics/results/stage_03/firmware/robot_drive.ino.bin`.
Chỉ ghi các sector thuộc ảnh app trong app0. Nếu cần rollback được duyệt,
khôi phục `old_app.bin` vào cùng app0 và verify, không ghi otadata.
Chưa có phê duyệt cuối để ghi v2. Upload và handshake thật vẫn chưa chạy.
[Manifest backup](../../backups/stage_03/firmware/app0.cPLdnG/SHA256SUMS) ·
[Verify backup](../../backups/stage_03/firmware/app0.cPLdnG/verify.log)

### 03A — Ghi app0 đã được duyệt, truy cập phần cứng BLOCKED

Người dùng xác nhận đã ngắt nguồn công suất, ESP32-S3 có nguồn logic,
cổng rảnh và cho phép ghi `doan-drive-2.0` vào app0 tại `0x10000`.
V2 dài 286.960 byte, SHA256
`4aee5db6bb4e0e5af4a5e862b0f85e84dadb674b2d1f6b61be5a319b5dcc8e9d`.
Bản sao app0 dài 1.310.720 byte vẫn khớp manifest và đã đối chiếu với
flash thật trong bước sao lưu. Phiên Codex hiện thiếu cổng ESP32 và
`lsusb` trả lỗi libusb -99. **Upload, verify, handshake, telemetry và
reconnect thật đều BLOCKED trong phiên này.** 8/8 test offline đạt.
[Bằng chứng kiểm tra](../../results/stage_03/preflight_03a_offline.pTvCJf)
Script đã chạy đến hết kiểm tra ảnh cục bộ và dừng tại kiểm tra cổng.
[Mã thoát theo bước](../../results/stage_03/upload_03a.dcdA4Z/exits.tsv) ·
[Lý do dừng](../../results/stage_03/upload_03a.dcdA4Z/status.log)

Chạy lệnh sau trong terminal Ubuntu có USB, với nguồn công suất vẫn ngắt.
Script kiểm tra quyền truy cập và tiến trình chiếm cổng, checksum và
header ảnh mới, chip/MAC, bảo mật, dung lượng flash, bootloader cài sẵn,
bảng phân vùng, OTA và bản sao app0. Kiểm tra OTA dùng phép so khớp byte
với bản ghi đã xác minh chọn app0. Sau preflight, script chỉ ghi và verify
ảnh app tại `0x10000`. Mỗi lần chạy tạo thư mục `upload_03a.*` mới, gồm
`write_app0.log`, `verify_app0.log` và `exits.tsv` với mã thoát của esptool
và của tee cho các lệnh đã chạy. Khi có lỗi, giữ nguyên nguồn công suất ở
trạng thái ngắt và giữ lại log để chẩn đoán trước mọi lần ghi tiếp theo.

```bash
cd ~/DoAn_Robot
bash diagnostics/reports/stage_03/upload_v2_03a.sh --app0-write-approved-power-off
```

Sau khi script báo `PASS app0 write and verify`, giữ nguồn công suất
ngắt và chạy probe. Probe chỉ gửi HELLO/SYNC, yêu cầu dữ liệu mới,
trạng thái DISARMED và PWM hai bánh bằng 0. Mỗi mẫu hợp lệ được ghi
kèm tick, encoder, IMU, trạng thái và mã lỗi. Báo cáo tổng hợp gồm
tổng frame, mẫu hợp lệ, tỷ lệ theo tick và monotonic, các cửa sổ 10 giây,
MaxGap, frame lỗi/trùng/sai thứ tự/ngoài cửa sổ freshness, lỗi tick và
thay đổi session hoặc boot. `imu_available` biểu thị firmware đọc được
dữ liệu IMU, chưa xác minh cảm biến vật lý nào đã trả dữ liệu. Nếu gặp
`FAULT/MOTOR_I2C`, dừng probe và đối chiếu điều kiện cấp nguồn logic
MKE-M18. Telemetry hiện chưa cung cấp trạng thái ACK riêng của MKE-M18
khi DISARMED, nên trạng thái này một mình chưa xác minh bus motor.

```bash
cd ~/DoAn_Robot
set -o pipefail
capture=$(mktemp -d "$PWD/diagnostics/results/stage_03/telemetry_03a.XXXXXX")
python3 -B diagnostics/reports/stage_03/probe_esp32.py --motor-power-off --seconds 60 \
  2>"$capture/probe.stderr" | tee "$capture/probe.jsonl"
probe_codes=("${PIPESTATUS[@]}")
printf 'probe\t%s\ntee\t%s\n' "${probe_codes[@]}" > "$capture/exits.tsv"
printf 'Logs: %s\n' "$capture"
tail -n 1 "$capture/probe.jsonl"
cat "$capture/probe.stderr"
```

Sau khi probe 60 giây báo PASS, chạy đoạn sau trong cùng terminal để
mở lại serial và xác minh DISARMED cùng PWM 0 trong phiên mới. Nếu boot
ID đổi, log ghi nhận reset kèm reconnect. Kết quả này được phân biệt với
reconnect trong cùng boot.

```bash
if identity=$(python3 -c '
import json, sys
with open(sys.argv[1]) as log:
    row = json.loads(list(log)[-1])
if row.get("check") != "handshake_and_disarmed_telemetry" or row.get("outcome") != "PASS":
    sys.exit("Cần probe 60 giây PASS trước khi kiểm tra reconnect")
print(row["boot"], row["session"])
' "$capture/probe.jsonl") && read -r prev_boot prev_session <<< "$identity"; then
  python3 -B diagnostics/reports/stage_03/probe_esp32.py --motor-power-off --seconds 5 \
    --previous-boot "$prev_boot" --previous-session "$prev_session" \
    2>"$capture/reconnect.stderr" | tee "$capture/reconnect.jsonl"
  reconnect_codes=("${PIPESTATUS[@]}")
  printf 'reconnect\t%s\ntee\t%s\n' "${reconnect_codes[@]}" >> "$capture/exits.tsv"
  tail -n 1 "$capture/reconnect.jsonl"
  cat "$capture/reconnect.stderr"
fi
```

### 03A — Ghi và verify trên ESP32 thật PASS

Terminal Ubuntu của người dùng đã chạy xong preflight trên ESP32-S3
rev v0.2. Flash vật lý 16 MB, bootloader đang dùng có checksum và
validation hash hợp lệ, header DIO/80 MHz/4 MB khớp với ảnh app.
Bảng phân vùng, OTA chọn app0 và app0 cũ khớp byte với bản sao trước
khi ghi. `write_flash` ghi 286.960 byte tại `0x10000` trong 14,4 giây.
Các sector erase nằm trong khoảng `0x10000–0x56fff` của app0.
`verify_flash` đối chiếu digest thành công sau ghi. Hai lệnh và hai
lượt ghi log đều trả mã 0.
[Write log](../../results/stage_03/upload_03a.zUu9NE/write_app0.log) ·
[Verify log](../../results/stage_03/upload_03a.zUu9NE/verify_app0.log) ·
[Mã thoát](../../results/stage_03/upload_03a.zUu9NE/exits.tsv)

Ảnh đã nằm trên flash. Việc xác minh phiên bản firmware lúc chạy,
handshake v2, telemetry và reconnect còn BLOCKED trong Codex vì
thiếu cổng ESP32. Dùng lệnh probe ở mục trên từ terminal Ubuntu
có thiết bị, giữ nguồn công suất ngắt. Checkpoint B còn đóng.
[Log probe tại cổng bị giới hạn](../../results/stage_03/probe_access_03a.bw0trp/probe.stderr)

### 03A — HELLO/SYNC và telemetry 60 giây PASS

Người dùng chạy probe trên ESP32 thật khi nguồn công suất ngắt. Probe
trả mã 0, stderr rỗng. HELLO xác nhận `doan-drive-2.0`, protocol 2,
boot `3639627258`, session `345376492` và challenge khớp. Tổng cộng
1 HELLO và 29 SYNC hợp lệ, RTT 15,983–37,286 ms.

| Chỉ số | Kết quả |
| --- | --- |
| Frame tổng / mẫu hợp lệ | 2.032 / 1.980 |
| Tần số theo tick ESP32 / monotonic host | 32,998 / 32,998 Hz |
| Sáu cửa sổ 10 giây | 33,1 / 32,9 / 32,9 / 33,0 / 33,0 / 33,1 Hz |
| MaxGap tick ESP32 / host | 60,617 / 67,911 ms |
| Frame lỗi / mẫu thiếu theo sequence | 22 / 22 |
| Quá cỡ, trùng, sai thứ tự, quá hạn hoặc tương lai, lỗi tick | 0 mỗi loại |
| Sai phiên, đổi phiên, đổi boot, reply bị từ chối | 0 mỗi loại |
| Trạng thái và PWM | 1.980 mẫu DISARMED, PWM [0, 0], target [0, 0], arm_seq 0, reason SESSION |
| Encoder và IMU | Hai count đều 0 suốt phép thử. 1.980 mẫu có IMU |

Cả 22 khoảng thiếu sequence đều chứa tick SYNC. Điều này phù hợp với
`reply()` cắt telemetry đang gửi để ưu tiên trả lời SYNC. Log không giữ
byte của frame bị loại, nên chưa xác định nguyên nhân từng frame.
Nhãn SESSION là lý do trạng thái, không phải FAULT. Dữ liệu nhận từ
`0x68` vẫn chờ nhận diện MPU chính/phụ. Telemetry firmware không xác
minh ACK MKE-M18 hay đầu ra vật lý trong phép thử này.

Reconnect phần cứng còn chờ. Giữ công suất ngắt và dùng boot/session
trên để đối chiếu phiên mới. Checkpoint B chưa mở.
[Capture](../../results/stage_03/telemetry_03a.ZUAocX/probe.jsonl) ·
[Kiểm tra lại log](../../results/stage_03/telemetry_03a.ZUAocX/postcheck.log)

### 03A — Reconnect không reset PASS, dừng tại Checkpoint B

Probe mở lại cổng ESP32 với nguồn công suất ngắt, trả mã 0 và stderr
rỗng. Boot ID giữ `3639627258`, session đổi từ `345376492` sang
`1474304345`. Đây là reconnect cùng boot. Cả 165 mẫu hợp lệ đều
DISARMED, arm_seq 0, PWM và target [0, 0]. Probe chỉ dùng HELLO/SYNC.
Tần số phía host 33,02 Hz, MaxGap phía host 58,00 ms và phía ESP32
60,03 ms. Có 4/172 frame bị loại và 2 khoảng thiếu sequence, cả hai
khoảng chứa tick SYNC. Không có frame trùng, sai thứ tự, ngoài cửa sổ
freshness, sai phiên hoặc lỗi timestamp. Log không lưu raw frame đã loại.

Các phép kiểm tra thuộc 03A đã đạt. Chờ xác nhận riêng tại Checkpoint B
trước khi cấp công suất. Kết quả chỉ xác minh telemetry và trạng thái
firmware khi công suất ngắt. ACK và đầu ra MKE-M18, phản ứng watchdog,
ESTOP và việc nhận diện MPU chính/phụ vẫn chờ xác minh phần cứng.
[Capture](../../results/stage_03/reconnect_03a.I2sIMh/probe.jsonl) ·
[Kiểm tra lại log](../../results/stage_03/reconnect_03a.I2sIMh/postcheck.log)
