# 03B.1-HW-PREP — Kiểm kê triển khai và đo timing

**GO_OFFLINE · BLOCKED_HARDWARE · FIRMWARE NOT READY · CHECKPOINT B NO-GO.**
Đã thực hiện Bước 0 và kiểm xác thực hồ sơ lại. Không sửa firmware, bridge,
giao thức hoặc cấu hình. Không mở USB Serial, không flash, không phát ARM,
không cấp công suất. Không chạy lại full suite vì source không đổi. Chạy lại
nhóm probe liên quan và bài xác minh công cụ mới.
[Preflight](../preflight/SYSTEM_CONSISTENCY_CHECK.md) ·
[Bằng chứng phiên](../../results/stage_03B1_hw_prep/run.d3Iu1i)

| Điều cần xác nhận | Bằng chứng và trạng thái |
| --- | --- |
| Source, binary, overlay | Source manifest PASS. SHA256 các ảnh 2.0/2.0.1/2.0.2 và backup trước 03A khớp. Overlay lưu khớp source và bốn executable điều khiển legacy mặc định vẫn không có quyền chạy. Overlay chỉ được so file, chưa chạy với thiết bị. |
| Ứng viên | `doan-drive-2.0.2`, v2, 287.952 byte, SHA256 `d216d141632074cae0d016ecee7f71808dcb21e98e86bc09db17b3082026d189`. DIO/80 MHz/4 MB, FQBN `esp32:esp32:esp32s3`. Vừa app0 lịch sử, chưa xác minh partition và active OTA slot hiện tại. |
| Board và runtime | Cổng by-id vắng, libusb -99. Runtime UNKNOWN. Lần quan sát thật 03A là 2.0. Chưa xác nhận cổng, nguồn logic/công suất, mức I²C và phương tiện cutoff của lần thử này. |
| Robot và IoT | Source IoT vẫn UNKNOWN. Kiến trúc luân phiên/cùng chạy chưa xác minh. Cần đối chiếu I²C0 GPIO8/9, MKE-M18 0x40 và hai MPU. Nếu cùng bus và cùng địa chỉ 0x68, ACK không định danh cảm biến. Giữ IMU chưa xác minh ngoài EKF. |
| Dừng vật lý | Chưa có trace timing thật, ACK ngừng cấp công suất hoặc thời gian dừng cơ học. Ma trận mô phỏng cũ ghi 13/27 vi phạm STOP deadline; vẫn cần chứng cứ I²C WCET và ngắt độc lập. |

## Chốt theo từng phép xác minh

1. **Kiểm kê không mở thiết bị.** Dùng terminal Ubuntu nơi thấy USB.
   Xác nhận đúng adapter ESP32 theo by-id lịch sử 5CF7072537, tránh LiDAR
   5B90000071. Phải kiểm với dây/thiết bị thực tế vì ID lịch sử không thay thế
   nhận diện lần này. Thu log quyền, process giữ cổng và đường dẫn IoT/sơ đồ
   hiện hành.

   ```bash
   cd ~/DoAn_Robot
   lsusb
   ls -l /dev/serial/by-id/
   esp=/dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00
   if test -c "$esp"; then
     tty=$(readlink -e "$esp")
     stat -c '%A %U:%G %n' "$tty"
     fuser -v "$tty"
   fi
   ```

2. **Đọc và sao lưu trước khi xét ghi.** Chỉ thực hiện trong phiên được
   duyệt riêng sau khi người dùng xác nhận công suất đã ngắt vật lý và cổng
   rảnh. Xác minh chip/MAC, security, flash ID, partition, OTA active slot.
   Đọc và verify đủ app của slot đang được boot, lưu SHA256, vị trí, thời
   gian và thông tin khôi phục. Giữ cả bản sao trước 03A và bản sao firmware
   thực hiện tại; cần thêm sơ đồ vùng dữ liệu IoT nếu phụ thuộc NVS hay OTA.
   Chạy bộ nhận dạng **chỉ đọc file** sau khi có dump. Tool đối chiếu bytes
   của ảnh app bắt đầu từ đầu slot và báo SHA256 trọn slot. Match không
   xác định slot boot. UNKNOWN_IMAGE cũng không chứng minh đó là IoT.

   ```bash
   # Chỉ với file và độ dài slot đã xác minh từ lần đọc được phê duyệt.
   python3 -B diagnostics/reports/stage_03B1_hw_prep/identify_app_readback.py \
     "$readback/old_app.bin" --slot-size "$verified_slot_size"
   ```

3. **Chọn binary và rollback trước khi xin ghi.** Nếu muốn đổi firmware
   Robot, chốt đúng ảnh SHA256 ở trên và chỉ ghi app slot đã xác minh.
   Nếu board đang chạy IoT, dừng để chọn giữ firmware, chuyển có rollback
   hay tích hợp sau khi có mã nguồn. Không dùng uploader cũ cho 2.0.2.
   Xem trình tự esptool, verify và rollback đã chuẩn bị trong nhiệm vụ
   trước. Sau khi ghi được duyệt riêng, kiểm readback và HELLO v2 cùng
   version 2.0.2 trước khi lấy mẫu. Không coi việc ghi thành công là
   bằng chứng được phép cấp công suất.
   [Quy trình readback/ghi/rollback](../stage_03B1_verify/FIRMWARE_VALIDATION_PLAN.md)

## Đo thời gian thực theo hai lớp

- **Lớp giao thức, độ dài 120 giây.** Sau duyệt mở cổng, giữ công suất ngắt,
  dùng probe HELLO/SYNC với bridge/GUI đóng. Xác minh summary đúng version
  thực tế được kỳ vọng, protocol v2, một boot/session, PWM [0,0] và
  DISARMED. Bridge có thể đọc telemetry từ 2.0/2.0.1, nên PASS của probe
  không tự động chứng minh đang chạy 2.0.2. Dừng và lưu log nếu có FAULT,
  boot/session đổi hoặc thiết bị sai. Tạo riêng capture cho mỗi chế độ.

  ```bash
  # Chỉ thực hiện sau checkpoint cho phép mở ESP32, vẫn giữ công suất ngắt.
  r=$(mktemp -d "$PWD/diagnostics/results/stage_03B1_hw_prep/live.XXXXXX")
  python3 -B diagnostics/reports/stage_03/probe_esp32.py \
    --motor-power-off --seconds 120 >"$r/probe.jsonl" 2>"$r/probe.stderr"
  rc=$?
  printf 'probe\t%s\n' "$rc" >"$r/exits.tsv"
  if test "$rc" -eq 0; then
    tail -n 1 "$r/probe.jsonl"
    python3 -B diagnostics/reports/stage_03/analyze_telemetry.py \
      "$r/probe.jsonl" "$r/samples.csv" >"$r/metrics.json"
  fi
  ```

  Chốt version/boot/session và khoảng thời gian quan sát trước khi xếp
  loại capture. Báo rate, spacing host/MCU, mean/median/P95/P99/max,
  invalid frames, lỗi timestamp và sequence gaps. Số sequence thiếu
  không phải tổng lượt telemetry bị bỏ ngay trước khi được xếp UART.
  Không suy tần số PI, thời gian mutex hoặc latency điện từ số liệu này.

- **Lớp target timing.** Mỗi profile hợp lệ đo tối thiểu 120 giây.
  Bắt đầu DISARMED Robot-only, sau đó DISARMED Robot+IoT nếu nguồn chương
  trình và topology cho thấy chạy đồng thời. Diagnostic PI/watchdog cần
  fixture có đường phát output được xác minh cách ly trước, cùng nguồn
  công suất ngắt. Đo tick MCU và logic analyzer riêng cho loop period,
  watchdog check, entry STOP/API return theo từng bánh và khung I²C
  START/STOP/ACK. Phân biệt thời gian chờ lock với độ dài khung điện.
  Dùng trace RAM hữu hạn và đọc log sau lượt đo, ghi drop/overrun; không
  block bằng UART log. Đo overhead bật/tắt instrumentation và tránh
  dùng percentile làm trần WCET. Nếu hai MPU cùng bus chưa kiểm, đánh
  dấu tải kết hợp BLOCKED. Chưa build/flash firmware chẩn đoán hoặc
  làm fault injection trên bus thật.
  [Phương pháp đo](../stage_03B1_verify/TIMING_INSTRUMENTATION.md)

Ngắt tay cho bench và ngắt tự động độc lập là hai yêu cầu khác nhau.
Ghi lại đường công suất và phản ứng fail-safe thực tế trước khi xét
chuyển động. ACK của MKE-M18 chỉ xác nhận giao dịch trên bus. Mốc ngừng
cấp điện và mốc bánh dừng cần thiết bị đo phù hợp và checkpoint riêng.
[Yêu cầu cutoff](../stage_03B1_verify/INDEPENDENT_MOTOR_CUTOFF_REQUIREMENTS.md)

## Đã kiểm thử trong phiên

- Đối chiếu dump lịch sử trước 03A đúng checksum đầy đủ nhưng không khớp
  ba ảnh ứng viên. Không suy ra phiên bản từ dump đó.
- Fixture nhân tạo từ ảnh 2.0.2 khớp đúng prefix. Fixture bị cắt còn
  512 byte bị từ chối dù cùng header. Cả hai phép thử không truy cập USB.
- Pipeline probe/analyzer hoàn thành 120 giây **mô phỏng** với 5.972 mẫu,
  chỉ phát HELLO/SYNC vào mock. Đọc lại thành công capture 03A 60 giây
  của 2.0. Không có phép đo mới trên ESP32 thật.
