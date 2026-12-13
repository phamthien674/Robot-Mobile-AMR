# Kết quả triển khai firmware

**NOT READY. Chưa có binary được người dùng phê duyệt ghi trong phiên.**
Ứng viên Robot `doan-drive-2.0.2`, v2, 287.952 byte, SHA256
`d216d141632074cae0d016ecee7f71808dcb21e98e86bc09db17b3082026d189`.
Đã kiểm lại image lưu và board options từ FQBN esp32:esp32:esp32s3. Dung lượng
nằm trong app0 lịch sử, layout hiện tại chưa biết. Sketch ứng viên đã đọc
không chứa workload IoT; việc thay firmware đang chạy có thể làm gián đoạn
IoT nếu board đang nạp sketch IoT.

A2 chưa đạt, chưa có readback hoặc recovery phiên này. Checkpoint FLASH
chưa yêu cầu phê duyệt, không có lệnh ghi/verify trên thiết bị. Firmware
2.0.2 chưa flash hoặc handshake trực tiếp, boot/session, PWM requested,
PWM acknowledged và driver I²C result sau nạp chưa đo. Bridge hiện hành
trong source chỉ cấp quyền phát ARM/V cho 2.0.2, môi trường thật chưa được
phép chạy. Không tạo firmware diagnostic hoặc firmware version mới.
[Kế hoạch ứng viên](../stage_03B1_verify/FIRMWARE_VALIDATION_PLAN.md)

## Sau A2

Layout thật đã khớp 03A. Ảnh 2.0.2 vừa app0 được metadata chọn, nhưng
app0 hiện chứa ảnh hợp lệ chưa nhận dạng. Đã có bản sao app0 khớp
readback, chưa có bảo đảm bảo toàn dữ liệu IoT ngoài slot. Firmware
deployment vẫn NOT READY. Không phê duyệt ghi, không flash, không
handshake ứng dụng, và chưa đo timing.
[Đọc và recovery](FIRMWARE_READBACK_AND_RECOVERY.md)

## Rà soát ứng viên và điều kiện FLASH — giữ NOT READY

| Phương án | Đánh đổi và đề xuất |
| --- | --- |
| A. Luân phiên Robot và IoT | Ít công tích hợp và có thể tiếp tục timing Robot sớm. Giảm xung đột CPU/RAM/bus giữa hai workload chạy luân phiên; vẫn phải xác minh wiring nếu hai sensor cùng nối. Tốn lượt flash và quản lý cả app/data bao gồm NVS khi đổi giữa các Core. Đề xuất ngắn hạn sau khi bảo toàn dữ liệu và có phê duyệt. |
| B. Một firmware chung | Giữ khả năng sử dụng đồng thời, chi phí cao hơn. Cần source IoT, xác minh task priority, budget CPU/RAM, I²C/MPU, contention và ISR/watchdog dưới tải. Recovery phức tạp hơn; chưa triển khai. |
| C. Thiết bị riêng | Nếu có board, cách ly các build và kiểm thử tốt nhất; giảm nguy cơ xung đột timing và dùng chung NVS. Cần thêm thiết bị và nghiệm thu nguồn/wiring, không tự thay phần cứng. Ưu tiên nếu điều kiện đồ án cho phép. |

### Kế hoạch app-only có điều kiện

Ứng viên 2.0.2 chưa được cấp quyền ghi. Ảnh dài 287.952 byte, SHA256
`d216d141632074cae0d016ecee7f71808dcb21e98e86bc09db17b3082026d189`,
vừa app0 được OTA chọn ở lần đọc A2. Ở offset 0x10000, khoảng ảnh
là `[0x10000, 0x564d0)`; phạm vi sector dự kiến với erase 4 KiB là
`[0x10000, 0x57000)`, 71 sector/290.816 byte. Verify dùng exact
binary đã manifest. Boot region, partition table, OTA, NVS, app1,
SPIFFS, coredump và eFuse không được ghi trong thao tác app-only.
Lần boot 2.0.2 có thể xóa NVS theo nhánh Core đã xác minh; trước khi
xét ghi/boot phải bảo toàn NVS và chốt SPIFFS theo dữ liệu IoT.
[Ứng viên và SHA256](../../results/stage_03B1_verify/run.YFwjYR/firmware/SHA256SUMS) ·
[Phạm vi backup và rủi ro NVS](FIRMWARE_READBACK_AND_RECOVERY.md)

Lệnh dự kiến bên dưới **chỉ là nội dung trình duyệt cho Checkpoint FLASH**.
Chưa chạy. Trước khi dùng cần riêng phê duyệt ghi 2.0.2, kiểm đúng MAC,
security, board/layout/OTA, checksum, backup data và app hiện tại, đóng
ứng dụng dùng cổng và xác nhận công suất ngắt. Tách bước verify khỏi
bước boot. `--after no_reset` tránh chủ động reset vào app mới sau lệnh.
Giữ boot sau verify là một bước riêng và vẫn giữ công suất ngắt.

```bash
cd ~/DoAn_Robot
esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
tool="$HOME/.arduino15/packages/esp32/tools/esptool_py/4.5.1/esptool.py"
img=diagnostics/results/stage_03B1_verify/run.YFwjYR/firmware/robot_drive.ino.bin
rom=(python3 "$tool" --chip esp32s3 --port "$esp" --baud 115200 --after no_reset)
"${rom[@]}" write_flash 0x10000 "$img" &&
  "${rom[@]}" verify_flash 0x10000 "$img"
```

Rollback sau phê duyệt riêng dùng lại `write_flash 0x10000` và
`verify_flash 0x10000` với `a2.Ylg7fL/old_app.bin` toàn slot,
không dùng ảnh trước 03A. Nếu NVS/SPIFFS bị thay đổi, việc phục hồi các
vùng đó phải được duyệt và kiểm tra riêng trước boot. Không tự ghi
rollback. Sau khi đủ điều kiện boot 2.0.2, tái dùng probe 120 s chỉ
HELLO/SYNC, xác nhận v2/DISARMED/PWM 0 và boot/session rồi đo rate/jitter;
PI và watchdog cần fixture cách ly. Chưa có phép timing mới.
[Pipeline 120 giây](../stage_03B1_hw_prep/HARDWARE_READINESS.md)

## Rà soát sau khi có source IoT · 2026-12-05

Ứng viên 2.0.2 vẫn **NOT READY**. Bản A2 có liên hệ mạnh với sketch IoT
(PROBABLE_SOURCE_MATCH); nếu chuyển sang Robot, dịch vụ HTTP IoT và gửi
rung trên ESP32 tạm ngừng. Việc ghi app-only không sửa file host. Cần
phê duyệt đọc riêng NVS, sao lưu/verify trước boot Robot, xác minh lại
board/layout/slot, cổng rảnh và công suất ngắt, báo hash cùng phạm vi ghi
rồi xin duyệt binary cụ thể. Trong mục app-only phía trên, điều kiện
SPIFFS đã được rà soát từ source và không cần mở rộng backup mặc định.
Không có phiên flash, rollback, handshake hoặc timing mới.
[Audit và recovery](ROBOT_IOT_SOURCE_ANALYSIS.md).

## Ứng viên Robot 2.0.3 thay thế đề xuất 2.0.2

**NOT READY.** Ảnh application 288.000 byte, SHA256 `4246fec617395466fe6d0cb86355099157828bc1154ca4ba65e3b7809d1d341c`,
vừa app0 A2 và partition build khớp A2. Bridge tiếp tục khóa ARM/V và
Checkpoint B NO-GO. Bước kế tiếp cần xác nhận công suất ngắt và phê duyệt
riêng việc đọc đúng NVS 0x9000/0x5000. Giữ app0 A2 làm ảnh rollback.
Sau backup NVS và xác nhận cấu hình phần cứng, trình duyệt chính binary
2.0.3 trước ghi; block lệnh ở mục cũ là hồ sơ của 2.0.2. Lượt này không
có lần flash, handshake hay thử phần cứng mới.
[Báo cáo build](MAIN_IMU_ADDRESS_CHANGE.md).
