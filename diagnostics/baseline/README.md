# Baseline hệ thống

`SYSTEM_BASELINE.yaml` là bản ghi hiện hành. Đường dẫn bằng chứng trong YAML
tính từ gốc workspace. Bản YAML trong `history/` lưu nguyên trạng mỗi revision.
`CHANGELOG.md` ghi lý do, trường thay đổi, quyết định và nguồn xác minh.

Mỗi nhiệm vụ đọc AGENTS.md, baseline và preflight mới nhất trước, sau đó so sánh
với source, artifact, ROS overlay và phần cứng có thể quan sát an toàn. Không
dùng YAML làm cấu hình runtime, lệnh upload, nguồn tham số calibration tự động
hoặc cơ sở để khôi phục thay đổi. `null` là chưa có số liệu. `UNKNOWN` là trạng
thái chưa xác minh, `BLOCKED` là kiểm tra cụ thể chưa thể thực hiện. Một trường
`last_verified` lưu quan sát có bằng chứng ở thời điểm trước.

Khi có kết quả có thể kiểm tra lại, lưu log/checksum, cập nhật đúng trường
được xác minh, tạo revision mới, chép nguyên snapshot vào `history/`, rồi
thêm một mục changelog. Giữ các snapshot trước. Phân biệt source khai báo,
artifact đã lưu, runtime thật, cùng build lại và kết quả test offline. Không
thăng trạng thái phần cứng từ kết quả mock. Nếu audit thấy thay đổi hợp lệ,
ghi nhận và đối chiếu tác động với người dùng.
