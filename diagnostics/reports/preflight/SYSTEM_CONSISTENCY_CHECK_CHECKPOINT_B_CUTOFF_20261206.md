# Checkpoint B · Rà soát trước phép đo dừng điện · 2026-12-06

Dữ liệu ROS phiên trước được kiểm SHA256. 276 mẫu, một boot và một session, khoảng mẫu trung vị 40.038 ms, lớn nhất 80.095 ms, thiếu 5 số thứ tự trong bản ghi. Chưa xác định thiếu tại bridge, DDS hay subscriber. ACK là giá trị gần nhất được firmware lưu. Không suy ra timing dừng điện hoặc thời gian phản ứng khi đang lái từ mẫu đứng yên.

Source, artifact 2.0.7/2.0.8 và overlay theo báo cáo trước. Phiên sandbox không thấy serial. Thông tin nguồn ngắt do người dùng xác nhận. Không mở cổng hay đổi firmware, ROS, mapping GPIO, wiring/calibration hoặc cấu hình Robot–IoT. Không có bằng chứng chạy đồng thời mới. Chỉ phân tích dữ liệu, không có regression mới.

Checkpoint B NO-GO. Hồ sơ giá thử chỉ xác nhận cơ chế rút giắc 3S. Chờ xác định ngắt độc lập hiện có trên xe và thiết bị đo đầu ra điện theo thời gian. Kiểm tra phần cứng tiếp theo với pin motor vẫn rút: đối chiếu đường ngắt công suất hiện có và dụng cụ đo. Các bài cấp điện/ARM/chuyển động cần xác nhận riêng sau khi điều kiện tương ứng đạt.

[Bằng chứng phân tích](../../results/checkpoint_b_monitor_20261206/intervals.log)
