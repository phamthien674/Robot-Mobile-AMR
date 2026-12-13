# Readback và recovery

**BLOCKED tại A2.** Không thực hiện Serial, ROM handshake, đọc flash hoặc
verify trực tiếp trong phiên. Chip model, flash size, Secure Boot/Flash
Encryption, partition table và boot selection hiện tại vẫn UNKNOWN. Không
suy thời điểm boot từ offset app0 lịch sử 0x10000 hay từ tên firmware trong dump.

Bản sao app0 trước 03A và ảnh 2.0/2.0.1/2.0.2 đã đối chiếu checksum lưu.
Không ghi đè, không có backup mới, không gọi app slot là whole-flash backup.
Ảnh firmware IoT và phạm vi cấu hình ngoài app slot chưa biết.
[Kiểm tra file](../../results/stage_03B1_hw_test/run.lbPxag/integrity.log)

Sau A2, sử dụng esptool đã cài và kiểm chip/MAC, bảo mật, kích thước flash,
partition/OTA để xác lập slot thật. Kiểm lại readback đối với board và ghi
SHA256 toàn slot; dùng bộ nhận dạng offline để đối chiếu prefix với app
đã biết. Ghi MATCH_KNOWN_IMAGE khi bytes khớp, UNKNOWN_IMAGE khi không khớp,
INCOMPLETE_DUMP khi thiếu slot, BLOCKED khi chưa có dump. Kết quả prefix
không thay thế xác nhận slot nào đang boot. Lưu backup đã được duyệt trong
`diagnostics/backups/stage_03B1_hw_test/firmware/` theo thư mục phiên mới.
Kế hoạch recovery phải bảo toàn app hiện tại và đánh giá NVS, OTA cùng các
vùng dữ liệu IoT liên quan trước đề xuất đổi firmware. Giữ NOT READY đến
khi chứng minh được cách khôi phục.
[Runbook đọc và backup](../stage_03B1_hw_prep/HARDWARE_READINESS.md) ·
[Công cụ nhận dạng](../stage_03B1_hw_prep/identify_app_readback.py)

## A2 — phiên tiếp theo

**BLOCKED** trước khi mở cổng. Đã xác minh esptool 4.5.1 qua lệnh version
không chạm thiết bị. Với terminal Ubuntu thật, đọc ban đầu theo lệnh dưới
chỉ sau xác nhận A2. Bắt đầu bằng nhận diện ROM/security và flash ID; nếu
chip/MAC khác hồ sơ, security flags không phù hợp hoặc có lỗi, dừng trước
khi đọc partition. Không gửi lệnh ứng dụng khi runtime còn UNKNOWN.
[Sổ kiểm Codex](../../results/stage_03B1_hw_test/a2.ZkeBHJ/integrity.log)

```bash
cd ~/DoAn_Robot
set -o pipefail
umask 077
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
mkdir -p diagnostics/backups/stage_03B1_hw_test/firmware
r=$(mktemp -d "$PWD/diagnostics/backups/stage_03B1_hw_test/firmware/a2.XXXXXX")
if test -c "$esp" && test -r "$esp" && test -w "$esp" &&
   tty=$(readlink -e "$esp"); then
  fuser -v "$tty" >"$r/serial_owner.log" 2>&1
  busy=$?
  if test "$busy" -eq 1 && test ! -s "$r/serial_owner.log"; then
    rom=(python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200)
    "${rom[@]}" --no-stub get_security_info 2>&1 | tee "$r/security.log" &&
      "${rom[@]}" flash_id 2>&1 | tee "$r/flash_id.log"
  else
    printf 'Dừng: cổng đang bận hoặc không thể kiểm tra bằng fuser.\n'
  fi
fi
printf 'Logs: %s\n' "$r"
```

Gửi log trên để xác lập layout/recovery trước khi tiếp tục đọc partition
và giải mã boot selection. Với dump trọn active app slot đã được verify,
dùng công cụ HW-PREP đối chiếu các prefix 2.0/2.0.1/2.0.2; đối chiếu bản
trước 03A bằng cmp hoặc cùng SHA256 toàn slot khi offset và size phù hợp.
Ảnh IoT do người dùng cung cấp cần checksum/nguồn riêng. Không có kết quả
MATCH_KNOWN_IMAGE hay backup mới trong lần kiểm kê này.

## A2 đã xác nhận — chuyển bước đọc sang terminal Ubuntu thật

Người dùng đã xác nhận đúng ESP32, cổng rảnh, nguồn logic phù hợp, không
cấp ngược, nguồn công suất ngắt và chấp thuận thao tác đọc có thể reset.
Đã thử trình đọc trong Codex. Trình đọc dừng trước esptool vì thiếu cổng
by-id. Chạy lệnh dưới trong Ubuntu thật với nguồn công suất vẫn ngắt.

```bash
cd ~/DoAn_Robot
bash diagnostics/reports/stage_03B1_hw_test/read_a2_backup.sh \
  --a2-read-approved-power-off
```

Trình đọc kiểm lại cổng và fuser trước từng thao tác. Script đọc ROM,
bảng phân vùng và OTA. Chỉ đọc trọn app0 nếu chip/MAC, bảo mật, flash
và bytes bảng phân vùng, boot region, OTA đều khớp bằng chứng 03A.
Điều kiện này xác lập app0 **được chọn theo metadata**, chưa chứng minh
firmware đang chạy. Script gọi verify_flash trên bản dump, lưu SHA256
cùng metadata, kiểm descriptor, rồi so sánh bản trước 03A và các ảnh
Robot. Nếu metadata khác, giữ dữ liệu đã thu và dừng để phân tích slot
thật. Không đọc app ở offset lịch sử khi layout khác, không gửi lệnh
ứng dụng và không ghi flash. App dump chưa bao gồm NVS hay dữ liệu
ngoài các vùng đã thu; chưa xác định phương án khôi phục IoT nếu cần.

Gửi đường dẫn `Logs:` in ra, `status.log` và `identity.log` nếu có.
Không gửi nội dung thô của binary vào chat. Chỉ xác nhận backup thật
sau khi đã thấy `app_verify.log`, manifest và trạng thái đọc thành công.
[Phê duyệt](../../results/stage_03B1_hw_test/a2_read.4bpNaF/authorization.txt) ·
[Kiểm tra Codex](../../results/stage_03B1_hw_test/a2_read.4bpNaF/reader_check.log)

## Kết quả đọc thật sau A2 — a2.Ylg7fL

**PASS_HARDWARE cho bản sao app0. Nhận dạng: UNKNOWN_IMAGE.**
ESP32-S3 rev v0.2, MAC 90:70:69:f6:d6:50 khớp board lịch sử.
ROM trả Flags 0x00000000 và Flash_Crypt_Cnt 0, phù hợp trạng thái
Secure Boot và Flash Encryption tắt. Flash vật lý 16 MB. Boot
region, bảng phân vùng và otadata đọc lại khớp byte với 03A;
metadata chọn app0 tại 0x10000. Bản app0 đủ 1.310.720 byte, đã
verify_flash khớp digest và kiểm lại toàn bộ SHA256SUMS trong
workspace. SHA256 slot
`19baae5d34f486b41924af5dc642cdeb0041ec2620d52b0d0571acb560f02b87`.

Image checksum và validation hash hợp lệ. Descriptor báo App version
`6671d0b`, ELF SHA256
`0373072b4b20a668b0480c74b13b43f2ca9691b3d098446ecb857267a58b754e`,
ESP-IDF v5.5.5 và DIO/80 MHz/4 MB. So file cho thấy không trùng backup
trước 03A hoặc ảnh Robot 2.0/2.0.1/2.0.2. Mã thoát 1 ở identity
là UNKNOWN_IMAGE; app_read/app_verify trả 0. Descriptor xác định
bản build của ảnh lưu trên flash. Nguồn source, vai trò IoT và
protocol/runtime chưa xác minh. Không gửi HELLO hay lệnh ứng dụng.

Khôi phục app-only có bản sao đã kiểm chứng của đúng board/slot, kèm
metadata, boot region, OTA và partition. Bản sao không bao gồm toàn bộ
flash, NVS, app1 hoặc SPIFFS. Nếu chuyển qua firmware khác có thể đụng dữ
liệu IoT, cần xác định các vùng sử dụng và cách bảo toàn trước khi xin
ghi. Khi có phê duyệt rollback riêng, kiểm lại MAC, bảo mật, partition,
active slot và hash rồi khôi phục đúng app0 từ backup này và verify.
Chưa thử ghi khôi phục. Không ghi bootloader/partition/OTA/NVS/eFuse
theo phương án app-only. Giữ NOT READY cho đến khi chốt tác động IoT và
phạm vi recovery, rồi mới trình Checkpoint FLASH.
[Manifest](../../backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/SHA256SUMS) ·
[Verify flash](../../backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/app_verify.log) ·
[Đối chiếu ảnh](../../results/stage_03B1_hw_test/a2_read.4bpNaF/readback_audit.json)

## Đánh giá recovery trước Checkpoint FLASH

**App0 backup VERIFIED · App0 rollback plan chuẩn bị offline ·
Full-system recovery UNVERIFIED.** Bản a2.Ylg7fL là backup phù hợp cho
ảnh đang có; backup trước 03A là ảnh khác. Đối chiếu lại checksum thực
và segment bằng esptool loader offline. UNKNOWN_IMAGE chứa ảnh hợp lệ
957.904 byte tới hết digest; bản sao cả slot 1.310.720 byte được giữ để
rollback. Không có mã nguồn/binary IoT được cung cấp để định danh.

| Vùng thực tế | Type/subtype | Offset | Size | Dữ liệu và mức bảo toàn |
| --- | --- | --- | --- | --- |
| nvs | data/nvs | 0x9000 | 20 KiB, 0x5000 | **Đã backup `nvs.20261205_164546`** (20.480 B, SHA256 `9b863da2…6486b`, đọc 2 lần giống nhau, `verify_flash` OK, quyền 0600). Ảnh điểm-thời-điểm; app IoT đang chạy có thể ghi NVS nếu boot lại trước khi flash. |
| otadata | data/ota | 0xe000 | 8 KiB, 0x2000 | Đã backup/đối chiếu. Boot selection hiện chọn app0. Giữ nguyên khi ghi app-only. |
| app0 | app/ota_0 | 0x10000 | 1280 KiB, 0x140000 | Đã backup và verify với board. Vùng sẽ bị thay nếu ghi app-only. |
| app1 | app/ota_1 | 0x150000 | 1280 KiB, 0x140000 | Chưa backup. Có thể chứa ảnh khác hoặc slot fallback. App-only không chạm; chỉ cân nhắc backup nếu source/OTA cho thấy phụ thuộc hoặc trước thao tác thay đổi slot. |
| spiffs | data/spiffs | 0x290000 | 1408 KiB, 0x160000 | Chưa backup. Có thể chứa file cấu hình, log hoặc model nếu app dùng. Source Robot không thấy mount SPIFFS. Đề xuất backup có giới hạn khi chưa có source IoT để phân định. |
| coredump | data/coredump | 0x3f0000 | 64 KiB, 0x10000 | Chưa backup. Có thể chứa dữ liệu chẩn đoán; không cần cho rollback app0 theo bằng chứng hiện có. |
| Boot region / partition | trước app | 0x0 / 0x8000 | 0x8000 / 0x1000 | Đã lưu và khớp 03A. Giữ nguyên. |

**Rủi ro khi boot Robot 2.0.2:** sketch không gọi Preferences/SPIFFS,
nhưng `app_main()` của Arduino Core 2.0.17 gọi `initArduino()` trước
setup. `esp32-hal-misc.c` dòng 249–255 gọi `nvs_flash_init()` và
`esp_partition_erase_range()` trên NVS nếu trả
`ESP_ERR_NVS_NO_FREE_PAGES` hoặc `ESP_ERR_NVS_NEW_VERSION_FOUND`.
Build map có liên kết NVS. Phạm vi erase lúc ghi app của esptool không
bao gồm NVS; lần boot vẫn có thể thay đổi hoặc xóa vùng này. Chưa thấy
bằng chứng hai lỗi sẽ xảy ra trên NVS hiện tại và chưa biết nội dung dữ
liệu IoT. Wi-Fi provisioning, MQTT, calibration, ML, threshold, file
cấu hình và logging đều UNKNOWN.
[Core có nhánh xóa NVS](</home/thienkhoi/.arduino15/packages/esp32/hardware/esp32/2.0.17/cores/esp32/esp32-hal-misc.c:249>) ·
[Đường boot](</home/thienkhoi/.arduino15/packages/esp32/hardware/esp32/2.0.17/cores/esp32/main.cpp:70>)

**Yêu cầu phê duyệt đọc riêng:** đề xuất **chỉ NVS 0x9000 + 0x5000**
để giữ dữ liệu bền qua lần boot Robot, và **SPIFFS 0x290000 + 0x160000**
để giữ dữ liệu file có thể thuộc IoT khi chưa có source. Nếu source và
yêu cầu người dùng xác nhận SPIFFS không cần, chỉ đọc NVS. Sau phê duyệt,
xác minh lại đúng board/slot và layout, nguồn công suất ngắt/cổng rảnh,
lưu dump với quyền 0600 trong thư mục phiên riêng, ghi SHA256 và
verify_flash. Không in nội dung NVS/SPIFFS ra báo cáo. Phạm vi này không
bao gồm app1, coredump hoặc toàn bộ flash. **Cập nhật 16:45 +07:00:**
người dùng đã phê duyệt **chỉ đọc NVS** và thao tác đã hoàn tất — xem
mục *NVS backup hoàn tất* bên dưới.

Trong lần rollback được duyệt riêng, kiểm MAC, bảo mật, layout,
OTA, SHA256SUMS, công suất ngắt và cổng rảnh trước khi ghi
`a2.Ylg7fL/old_app.bin` về 0x10000 và verify. Full-slot backup dùng
1.310.720 byte cho app0. Nếu sau một lượt boot có thay đổi dữ liệu nhạy
cảm, đối chiếu bản backup riêng và phục hồi chỉ vùng cần, sau phê duyệt,
trước khi boot app cũ; giữ bootloader, partition và OTA ngoài lệnh app-only.
Không thử ghi rollback trong nhiệm vụ này.

[Partition CSV](../../backups/stage_03B1_hw_test/firmware/a2.Ylg7fL/partition_live.csv) ·
[Registry](../../firmware_registry/FIRMWARE_REGISTRY.md)

## Cập nhật phạm vi backup sau audit source IoT · 2026-12-05

Bản A2 có dấu vết source IoT, binary exact và runtime chưa xác minh.
Sketch được cung cấp không dùng API mount SPIFFS, Preferences hoặc OTA
trực tiếp; dữ liệu phân tích và model lưu trên host. SDK Wi-Fi có thể
sử dụng NVS. Phần Robot Core có nhánh erase NVS như đã ghi ở trên. Vì vậy
phạm vi đọc bổ sung đề xuất hiện tại là **chỉ NVS tại 0x9000, dài 0x5000**.
Không cần SPIFFS/app1/coredump theo code cung cấp và phạm vi app-only; xét
lại nếu xuất hiện bằng chứng build khác dùng chúng. Chờ phê duyệt riêng,
không đọc trong lượt này. Giữ SHA256, quyền 0600 và verify flash, không
xuất nội dung dữ liệu. Rollback app0 dùng bản a2.Ylg7fL; full-system
recovery UNVERIFIED.
[Audit source](ROBOT_IOT_SOURCE_ANALYSIS.md).

## NVS backup hoàn tất — nvs.20261205_164546

**PASS_HARDWARE cho phép đọc NVS (read-only). Không ghi flash.**

Người dùng phê duyệt chỉ đọc NVS trong phiên OpenCode (16:45 +07:00), sau
khi xác nhận đủ điều kiện: nguồn công suất động cơ ngắt vật lý, đúng cổng
ESP32, không chạm LiDAR, hiểu thao tác có thể reset board. Thực hiện từ
WSL2 qua `wsl.exe`, dùng `esptool.py` 4.5.1 có sẵn trong Arduino Core
2.0.17 (không cài thêm gói).

| Bước | Kết quả |
| --- | --- |
| Nhận dạng | ESP32-S3 rev v0.2, MAC `90:70:69:f6:d6:50` khớp hồ sơ 03A, flash 16 MB, quad |
| Ánh xạ cổng lúc đọc | by-id `5CF7072537` → `ttyACM1` (re-enumerate; LiDAR `5B90000071` → `ttyACM0`). Luôn dùng by-id |
| `fuser` | Không tiến trình nào giữ cổng |
| NVS đọc #1 | `0x9000`, `0x5000` → 20.480 B |
| NVS đọc #2 | 20.480 B, **giống hệt** #1 (`cmp`) |
| `verify_flash` | `-- verify OK (digest matched)` |
| SHA256 | `9b863da233130b8004033d771d280379a0fe3815c80033d5e6149956f316486b` |
| app0 recheck | 1.310.720 B, SHA256 `19baae5d…2b87` **không đổi** → thao tác đọc không ghi flash |
| Quyền file | 0600, thư mục phiên riêng |

Lưu tại
`diagnostics/backups/stage_03B1_hw_test/firmware/nvs.20261205_164546/`
(`nvs_0x9000_0x5000_read1.bin`, `read2.bin`, `SHA256SUMS`). Log phiên:
`diagnostics/results/stage_03B1_hw_test/nvs.20261205_164546/run.log`; thống
kê metadata (không nội dung) bằng `nvs_metadata.py`: 5 page × 4 KiB,
**4 page có dữ liệu, 1 page trống hoàn toàn**, tỷ lệ byte khác 0xFF 62,1%.

**Giới hạn:** đây là ảnh điểm-thời-điểm. App IoT (IDF 5.5.5) đang boot có
thể ghi NVS ở lần khởi động sau. Trước khi flash Robot 2.0.3 phải
re-verify SHA256 vùng NVS với bản backup này; nếu khác, đọc lại và đánh
giá trước khi ghi app. Backup bảo toàn dữ liệu để phục hồi nhưng **không**
chứng minh nội dung NVS thuộc IoT, không chứng minh rollback đã thử, và
không mở Checkpoint FLASH.

[Bằng chứng đọc](../../results/stage_03B1_hw_test/nvs.20261205_164546/run.log) ·
[Manifest backup](../../backups/stage_03B1_hw_test/firmware/nvs.20261205_164546/SHA256SUMS) ·
[Checkpoint B](../stage_03/CHECKPOINT_B_RESULTS.md)
