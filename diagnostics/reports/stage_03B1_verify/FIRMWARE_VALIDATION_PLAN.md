# Xác minh firmware và quy trình triển khai sau phê duyệt

**NOT READY** cho ghi flash trên thiết bị hiện tại. Ứng viên 2.0.2 đã
build nhưng runtime, flash layout/OTA, bản sao IoT hiện tại và điều kiện
vật lý chưa được xác minh. Không dùng uploader 03A cho ảnh 2.0.2 vì
uploader đó ghim ảnh, slot và backup cũ.

| Phiên bản | Bằng chứng | SHA256 ảnh app |
| --- | --- | --- |
| 2.0 (v2) | Lần flash và HELLO thật gần nhất tại 03A. Runtime hiện tại UNKNOWN. | `4aee5db6bb4e0e5af4a5e862b0f85e84dadb674b2d1f6b61be5a319b5dcc8e9d` |
| 2.0.1 (v2) | Bản lịch sử 287.936 byte. Khe commit V tái hiện offline. | `d367801793c4b4e3a5dfab1bf4401ece2df94bdf9762f846b09de5defcecc8c6` |
| 2.0.2 (v2) | Ứng viên 287.952 byte, chưa flash. ELF build ID `4d26e4d35d26530c1166edc1537515183dfc595c2c669370527397039c0226b6`. | `d216d141632074cae0d016ecee7f71808dcb21e98e86bc09db17b3082026d189` |
| IoT | Source, binary, build ID, firmware đang chạy và OTA hiện tại | UNKNOWN |

Arduino CLI 1.6.0, Core 2.0.17, Wire đi kèm phiên bản thư viện 2.0.0,
ESP-IDF 4.4.7, FreeRTOS 10.4.3. FQBN `esp32:esp32:esp32s3`,
options giống build 2.0.1 theo cmp, DIO 80 MHz/4 MB theo ảnh,
USB CDC off, phân vùng mặc định. App0 lịch sử tại `0x10000`, size
1.310.720 byte, flash vật lý lịch sử 16 MB. Ảnh mới fit theo dữ liệu lịch sử.
Image info đã xác minh checksum và validation hash. ROS build overlay
riêng và so byte executable/protocol. Allowlist v2 chỉ cho ARM/V với
2.0.2, bản 2.0/2.0.1 chỉ quan sát, bản lạ bị từ chối.
[App binary](../../results/stage_03B1_verify/run.YFwjYR/firmware/robot_drive.ino.bin) ·
[Manifest](../../results/stage_03B1_verify/run.YFwjYR/firmware/SHA256SUMS) ·
[Options](../../results/stage_03B1_verify/run.YFwjYR/firmware/build.options.json) ·
[Image info](../../results/stage_03B1_verify/run.YFwjYR/image_info.log) ·
[Overlay](../../results/stage_03B1_verify/run.YFwjYR/ros_prefix.log)

## Lệnh đề xuất cho phiên sau

Chỉ inventory ở bước chưa có phê duyệt mở thiết bị. USB by-id lịch sử
ESP32 kết thúc 5CF7072537-if00, LiDAR 5B90000071-if00. Đối chiếu
thiết bị thật, serial adapter và cổng rảnh.

```bash
cd ~/DoAn_Robot
lsusb
ls -l /dev/serial/by-id/
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tty=$(readlink -e "$esp")
stat -c '%A %U:%G %n' "$tty"
fuser -v "$tty"
(cd diagnostics/results/stage_03B1_verify/run.YFwjYR/firmware && sha256sum -c SHA256SUMS)
```

Chỉ sau duyệt riêng và xác nhận nguồn công suất đã ngắt vật lý, đúng
ESP32 và cổng rảnh, dùng ROM esptool để xác minh MAC, chip, flash,
security. Địa chỉ đọc bên dưới là locator lịch sử. Dừng nếu layout
khác, bảo mật bật hoặc app boot từ slot khác. Giải mã partition, CRC/OTA
và xác định offset/size trước backup. Tạo kho lưu mới có quyền hạn chế;
giữ bản gốc 03A vì backup mới có thể thuộc IoT.

```bash
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
rom=(python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200)
umask 077
readback=$(mktemp -d "$PWD/diagnostics/backups/stage_03B1_verify/board.XXXXXX")
"${rom[@]}" --no-stub get_security_info
"${rom[@]}" flash_id
"${rom[@]}" read_flash 0x8000 0x1000 "$readback/partition.bin"
python3 "$HOME/.arduino15/packages/esp32/hardware/esp32/2.0.17/tools/gen_esp32part.py" \
  "$readback/partition.bin" "$readback/partition.csv"
# Chỉ khi xác minh otadata tại 0xe000, size 0x2000.
"${rom[@]}" read_flash 0xe000 0x2000 "$readback/ota.bin"
```

Sau khi xác định boot slot thật, backup đúng offset và size, kiểm stat,
SHA256, image_info và verify_flash. Mẫu dưới chỉ dùng khi **đã tái xác
minh** app0. Nếu IoT đang ở app0, cần thống nhất bảo toàn vùng dữ liệu
liên quan và rollback hoặc giữ firmware IoT trước khi quyết định ghi.

```bash
"${rom[@]}" read_flash 0x10000 0x140000 "$readback/old_app.bin"
test "$(stat -c %s "$readback/old_app.bin")" -eq 1310720
"${rom[@]}" verify_flash 0x10000 "$readback/old_app.bin"
(cd "$readback" && sha256sum old_app.bin partition.bin ota.bin >SHA256SUMS)
```

```bash
# Chỉ sau duyệt ghi riêng, app0 và khả năng boot/rollback đã xác nhận.
img=diagnostics/results/stage_03B1_verify/run.YFwjYR/firmware/robot_drive.ino.bin
"${rom[@]}" write_flash 0x10000 "$img"
"${rom[@]}" verify_flash 0x10000 "$img"
python3 -B diagnostics/reports/stage_03/probe_esp32.py --motor-power-off --seconds 120 >"$readback/verify_probe.jsonl"
```

Probe chỉ gửi HELLO/SYNC. Kiểm JSONL có đúng 2.0.2/v2, challenge
khớp và DISARMED/PWM 0, lưu exit code và log riêng. Nếu điều kiện
khác, dừng. Khôi phục chỉ khi được duyệt riêng, với ảnh backup đúng
board, đúng slot đã verify và kiểm lại digest. Không erase toàn bộ,
ghi bootloader/partition/OTA/NVS/eFuse hoặc bỏ qua kiểm tra bảo mật.
Verify/handshake chưa đủ để cấp công suất ở Checkpoint B.
[Backup 03A](../../backups/stage_03/firmware/app0.cPLdnG/SHA256SUMS)
