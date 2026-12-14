# Hiển thị LiDAR 2D trong RViz

## Trạng thái triển khai Nhiệm vụ 02

Mã nguồn điều khiển chuyển sang giao thức USB v2 và yêu cầu firmware xác nhận
ARM. Firmware v2 đã được chuẩn bị cho bước kiểm tra phần cứng riêng. Các lệnh
thử PWM/PI ở phần lịch sử bên dưới thuộc giao thức cũ. Bản v2 của
`bench_wheels` và `tune_speed` chỉ ghi CSV từ telemetry, không mở serial
và không điều khiển motor. Xem [báo cáo triển khai](../diagnostics/reports/stage_02/IMPLEMENTATION_REPORT.md)
và [kế hoạch kiểm thử phần cứng](../diagnostics/reports/stage_02/HARDWARE_TEST_PLAN.md).

Gói `lidar_viewer` hiển thị dữ liệu `sensor_msgs/msg/LaserScan` do driver của LiDAR phát. Chạy driver tương ứng với model LiDAR trong một terminal trên mini PC trước khi mở RViz.

## Camsense X2 trên ROS 2 Humble

Launch tích hợp dùng driver ROS 2 của Camsense. Cấu hình mặc định lấy theo
model `X2M` trong tài liệu của hãng, qua cổng serial với baud rate `115200`.

```bash
cd ~/DoAn_Robot
source /opt/ros/humble/setup.bash
git clone https://github.com/camsense/hclidar_driver_ros2.git src/hclidar_driver_ros2
colcon build --packages-select hclidar_driver_ros2 lidar_viewer
source install/setup.bash
```

Tìm cổng trên mini PC sau khi cắm LiDAR:

```bash
ls -l /dev/serial/by-id/ /dev/ttyUSB* /dev/ttyACM* 2>/dev/null
```

Chạy từ terminal trong phiên Ubuntu có giao diện đồ họa. Thay `/dev/ttyUSB0`
bằng cổng thực tế. Nếu có đường dẫn trong `/dev/serial/by-id/`, ưu tiên dùng
đường dẫn đó để giữ đúng thiết bị khi số cổng USB thay đổi.

```bash
ros2 launch lidar_viewer camsense_x2.launch.py port:=/dev/ttyUSB0
```

Driver phát `/scan` với frame `laser_frame`. Để kiểm tra dữ liệu, mở terminal
thứ hai, chạy `source /opt/ros/humble/setup.bash`, rồi chạy:

```bash
ros2 topic echo /scan --once --field header --qos-reliability best_effort
```

Nếu driver báo thiếu quyền mở cổng và cổng thuộc nhóm `dialout`, chạy
`sudo usermod -aG dialout "$USER"` rồi đăng xuất và đăng nhập lại.

## Dùng RViz riêng với driver đã chạy

## Build trên Ubuntu với ROS 2 Humble

```bash
cd ~/DoAn_Robot
source /opt/ros/humble/setup.bash
colcon build --packages-select lidar_viewer
source install/setup.bash
```

## Xác định topic và frame

Sau khi chạy driver, dùng các lệnh sau trong terminal trên mini PC. Thay `/scan` bằng topic có kiểu `sensor_msgs/msg/LaserScan` nếu driver dùng tên khác.

```bash
ros2 topic list -t
ros2 topic echo /scan --once --field header --qos-reliability best_effort
```

## Mở RViz

```bash
ros2 launch lidar_viewer view_lidar.launch.py scan_topic:=/scan fixed_frame:=laser
```

Đặt `fixed_frame` bằng giá trị `frame_id` từ bản tin ở trên. Với cấu hình mặc định, RViz mở góc nhìn từ trên xuống và nhận dữ liệu với QoS Best Effort.

## GUI điều khiển ESP32-S3 qua USB

1. Trong Arduino IDE, chọn board ESP32-S3 và cổng USB của ESP32, rồi nạp
   `firmware/robot_drive/robot_drive.ino`. Chọn chế độ USB/Serial giống lần
   nạp trước. Đóng Serial Monitor trước khi kết nối GUI.
2. Trên Ubuntu, cài `python3-tk` và `python3-serial` nếu chưa có, rồi chạy:

   ```bash
   cd ~/DoAn_Robot
   python3 gui/robot_control.py
   ```

3. Chọn cổng ESP32 và bấm **Kết nối**. Chờ GUI hiện dữ liệu rồi nhấn giữ
   nút hướng để di chuyển. Nhả nút hoặc bấm **Dừng** để dừng.

Kê bánh lên khi thử lần đầu. MA được giả định là bánh trái, MB là bánh phải.
Kiểm tra chiều thực tế và chỉnh dấu `kLeftForwardSign` / `kRightForwardSign`
trong firmware nếu cần. Xoay từng bánh để kiểm tra số đếm tương ứng và nghiêng
board để kiểm tra gia tốc ba trục. GUI dùng cổng USB riêng của ESP32.

## GUI, Madgwick, EKF và LiDAR

Firmware Robot 2.0.3 dùng protocol v2 qua USB Serial. Giữ nguồn công suất
động cơ ngắt cho phiên giám sát và đóng Serial Monitor, GUI USB cũ hoặc
launch khác đang dùng thiết bị. Checkpoint B hiện NO-GO.

Chuẩn bị overlay giám sát một lần (hoặc sau khi thay đổi source), rồi mở
dashboard, ESP32, LiDAR, TF, EKF và một cửa sổ RViz 2D (nhìn từ trên xuống):

```bash
cd ~/DoAn_Robot
python3 app.py --build-monitor
python3 app.py
```

Overlay ở `~/.cache/doan_robot/monitor` dùng ROS 2 Humble, các package LiDAR
đã cài từ workspace và Python PyQt6 theo mục bên dưới. Lệnh mở app dùng
`ROBOT_ESP_PORT` và `ROBOT_LIDAR_PORT` với đúng hai serial ID đã đăng ký
trong `/dev/serial/by-id/`. Dashboard vẫn mở khi cảm biến chưa có dữ liệu.
EKF chỉ dùng encoder, và chế độ giám sát khóa ARM và điều khiển chuyển động
(SLAM, AMCL và Nav2 chạy thử vẫn dùng được, xem bên dưới). Đóng dashboard hoặc
nhấn Ctrl+C để dừng phiên.

### Giao diện điều khiển

Mở dashboard có điều khiển động cơ (cùng overlay, cổng và kiểm tra như trên):

```bash
cd ~/DoAn_Robot
./dieu_khien.sh          # tương đương: python3 app.py --control
```

Chỉ lái được khi ESP32 chạy firmware có trong `MOTION_APPROVED_FIRMWARE`
(hiện là `doan-drive-2.0.9`) và sau khi bấm **ARM tay**. Kê bánh khi thử lần đầu,
chọn chỗ rộng và luôn sẵn sàng ngắt nguồn động cơ. Đóng dashboard là dừng cả
phiên (bridge, LiDAR, EKF). Sau khi sửa source, chạy lại `python3 app.py --build-monitor`.

Chế độ giám sát không mở RViz 3D (`rviz_view:=none`). Dashboard tự quản lý **một**
cửa sổ RViz 2D (`config/slam_nav_2d.rviz`): robot, LiDAR, bản đồ, hạt AMCL,
costmap, đường đi, công cụ **2D Pose Estimate** và **Nav2 Goal**. Khi chỉ giám sát,
fixed frame là `odom`; khi **SLAM** hoặc **AMCL** chạy, cửa sổ tự mở lại với frame
`map` (AMCL chỉ nhận pose ở frame `map`). Nếu lỡ đóng cửa sổ, bấm **Mở lại RViz 2D**
trong tab bản đồ. Chạy `robot.launch.py` thủ công vẫn dùng được `rviz_view:=2d/3d`.

Khi hệ ROS đã chạy sẵn, mở riêng dashboard giám sát bằng:

```bash
source /opt/ros/humble/setup.bash
source ~/DoAn_Robot/install/local_setup.bash
source ~/.cache/doan_robot/monitor/install/local_setup.bash
~/.venvs/doan-qt/bin/python ~/DoAn_Robot/app.py --dashboard-only --ros-args -p monitor_only:=true
```

Để hiệu chuẩn, sao chép `src/robot_bringup/config/robot.yaml` sang một tệp cấu
hình riêng và thêm `calibration:=/đường/dẫn/tệp.yaml` khi launch.
Đo đường kính từng bánh và khoảng cách tâm hai bánh theo mét. Quay từng bánh
đúng một vòng và lấy trị tuyệt đối của chênh lệch số đếm. Chọn dấu sao cho
bánh tiến làm tăng số đếm đã đổi dấu. Nhập tư thế IMU/LiDAR so với
`base_link` theo thứ tự x, y, z, roll, pitch, yaw (mét và radian).
Khi chưa nhập tư thế IMU, EKF chạy với encoder. Khi chưa nhập tư thế LiDAR,
RViz dùng `laser_frame`. Launch chính dùng /scan trực tiếp cho RViz và SLAM theo báo cáo.

Các topic kiểm tra: `/robot/telemetry`, `/imu/data_raw`, `/imu/data`,
`/wheel/odometry`, `/odometry/filtered`, `/scan` và `/map`.
Hiệu chỉnh covariance EKF sau khi đo dữ liệu thực tế.

### GUI PyQt6

Cài PyQt6 bằng Python hệ thống trong một môi trường riêng có thể dùng ROS 2:

```bash
sudo apt install python3-venv
/usr/bin/python3 -m venv --system-site-packages ~/.venvs/doan-qt
~/.venvs/doan-qt/bin/python -m pip install PyQt6
```

Launcher giám sát tự dùng môi trường Python này. GUI USB cũ dùng giao
thức legacy và nằm ngoài quy trình giám sát 2.0.3.

Động cơ JGA25-370 có tốc độ danh định 280 RPM. Đo số đếm trên một vòng bánh
bằng nút **Hiệu chuẩn encoder** trong GUI rồi nhập vào tệp hiệu chuẩn. Có thể
đo RPM trước khi khai báo đường kính bánh và khoảng cách hai bánh cho EKF.

### Đế vi sai và bản đồ SLAM

Cài thêm `ros-humble-slam-toolbox` và `ros-humble-nav2-map-server` trên Ubuntu.
Nạp lại firmware sau khi build vì bản này có giao thức điều khiển tốc độ hai
bánh mới. Đường kính hai bánh mặc định 0,065 m. Đo track và encoder của từng
bánh theo hướng dẫn hiệu chuẩn. Đo trung bình gyro khi robot đứng yên (độ/s)
để điền `gyro_bias` và cấu hình tư thế lắp IMU/LiDAR theo thực tế.

Mặc định `speed_ki: 0.0` giữ chế độ GUI thử PWM thấp. Chỉ đặt PI khác 0 sau
khi kê bánh, xác nhận đúng chiều encoder/motor và chỉnh gain trên robot.
Đơn vị gain được ghi trong cấu hình. Chế độ PI nhận `/cmd_vel` với
`linear.x` và `angular.z`; lệnh dọc/ngang khác không được dùng để điều khiển.
Các giới hạn đầu là 0,20 m/s tiến, 0,10 m/s lùi, 0,70 rad/s quay và 0,25
m/s mỗi bánh. Kiểm tra timeout, dừng và chiều quay trước khi chạy trên sàn.

Khi RViz thấy scan và GUI có odometry EKF, bấm **Bắt đầu SLAM**, lái robot
vòng quanh khu vực rồi bấm **Lưu bản đồ** khi bản đồ đã hiện. Chọn tên mới;
GUI lưu cặp PGM/YAML. Giữ bản gốc để chỉnh sửa trên bản sao.

### Map Editor, AMCL và Navigation

Launch chính mở `app.py`. Cài thêm trên Ubuntu (PyQt6 dùng môi trường ở trên):

```bash
sudo apt install ros-humble-nav2-bringup ros-humble-navigation2 python3-pil python3-numpy python3-scipy
colcon build --packages-up-to robot_bringup
source install/setup.bash
```

- Lưu bản đồ SLAM vào `~/maps`. Mở **Map Editor** trong GUI, chỉnh bản sao và
  xem trước costmap. **Lưu và chọn bản đồ** gửi lựa chọn về GUI, còn **Chỉ lưu
  bản sao** không đổi lựa chọn. Vùng cấm được xuất thành ô occupied; muốn bỏ
  vùng cấm, mở project đã lưu trong editor rồi lưu phiên bản mới.
- Trong tệp truyền qua `calibration:=...`, điền `footprint_m` theo thứ tự
  `[trước, sau, trái, phải]` tính bằng mét từ `base_link`. Cả bốn giá trị là
  khoảng cách dương, bao cả bánh và caster. Kiểm tra inflation trong RViz.
- Dừng SLAM, chọn bản đồ rồi bấm **Bật AMCL**. Dùng **2D Pose Estimate** trong
  cửa sổ RViz Navigation để đặt pose. Bật **Nav2** từ `app.py` khi định vị ổn
  định và PI đã hiệu chuẩn. Gửi đích bằng nút **Nav2 Goal** của RViz.
- **Dừng Navigation** hoặc nút **Dừng** trong GUI ngắt quyền gửi lệnh Nav2 và
  dừng robot. Khi chỉ thử bằng tay, không cần bật Nav2.

#### SLAM, AMCL và Nav2 chạy thử trong chế độ giám sát

`python3 app.py` chạy chế độ giám sát: động cơ luôn bị khóa (Checkpoint B NO-GO).
Trong chế độ này vẫn dùng được:

- **Bắt đầu SLAM**: đẩy xe bằng tay (nguồn động cơ ngắt) để encoder tạo odometry,
  xem bản đồ lớn dần trong RViz rồi **Lưu bản đồ** vào `~/maps`. Nếu ô Encoder
  không đếm khi đẩy xe, SLAM sẽ thiếu odom.
- **Bật AMCL**: chọn bản đồ, đặt **2D Pose Estimate** trong cùng cửa sổ RViz 2D
  (đã ở frame `map`); đám hạt AMCL màu đỏ co lại quanh xe khi định vị đúng.
- **Bật Nav2 (chạy thử, không lái)**: đặt **Nav2 Goal** để xem đường `/plan` và
  costmap. GUI không bao giờ cấp lease `/robot/navigation_enabled`, và bridge từ
  chối `/cmd_vel` vì firmware chưa được duyệt chuyển động, nên bánh không quay.
  Nav2 sẽ báo không tiến triển rồi hủy goal sau khoảng 10 s; đó là hành vi đúng.

Chạy bằng dòng lệnh, song song với `app.py` đang chạy (không mở thêm cổng
ESP32/LiDAR). Mỗi lệnh dùng một terminal mới và phải source **overlay giám sát**;
overlay mặc định `install/` đã cũ và không có các launch này:

```bash
source /opt/ros/humble/setup.bash
source ~/DoAn_Robot/install/local_setup.bash
source ~/.cache/doan_robot/monitor/install/local_setup.bash

ros2 launch robot_bringup slam.launch.py            # terminal 1: lập bản đồ, đẩy xe bằng tay
mkdir -p ~/maps
ros2 run nav2_map_server map_saver_cli -f ~/maps/phong   # terminal 2: khi SLAM đang chạy và đã có /map
ros2 launch robot_bringup navigation.launch.py map:=$HOME/maps/phong.yaml   # sau khi dừng SLAM
```

`map_saver_cli` báo `Failed to spin map subscription` nghĩa là chưa có `/map`
(SLAM chưa chạy hoặc chưa nhận scan + odom).

Dashboard `app.py` có bốn tab. Dùng **Thông số xe** để lưu bản hiệu chuẩn
riêng rồi chạy lại launch với `calibration:=...`. Dùng RViz để đặt pose/gửi
đích. Tab **Bản đồ & Điều hướng** theo dõi map, robot và tuyến đường.

Trong Map Editor, chọn công cụ **Kéo bản đồ** để kéo khung nhìn; dùng nút phóng
to/thu nhỏ hoặc vừa khung. Đa giác được vẽ bằng cách đánh dấu các đỉnh rồi
bấm **Khép đa giác**. Ctrl+Z/Ctrl+Y để hoàn tác/làm lại và Ctrl+S để lưu và
chọn bản đồ. Bấm **Khác biệt** để xem các ô thay đổi.

### MPU6050 và so sánh EKF khi làm SLAM

Mặc định `ekf_profile:=gyro` dùng vận tốc bánh và gyro Z đã bù bias sau khi
đã điền `gyro_bias` và `imu_pose`. Madgwick vẫn phát góc tương đối cho GUI.
Thiếu hai thông số trên thì EKF chỉ dùng bánh. `ekf_profile:=wheel` dùng
encoder-only; `ekf_profile:=baseline` dùng cấu hình hợp nhất trước thay đổi.

Khi robot đứng yên, IMU đã ổn định nhiệt và chương trình đang chạy, mở terminal
thứ hai có source ROS/workspace và chạy:

```bash
ros2 run robot_bringup measure_gyro
```

Sao chép hai trường kết quả vào tệp hiệu chuẩn riêng. `gyro_bias` theo độ/s;
`gyro_variance` theo (rad/s)². Xác nhận quay ngược kim đồng hồ cho tốc độ
quay dương theo trục Z của thân robot sau biến đổi TF. Không dùng bản đo
khi bánh hoặc thân xe bị tác động trong lúc lấy mẫu.

Ghi một lượt đứng yên, đi thẳng, quay đủ một vòng và quay trở về điểm xuất phát:

```bash
ros2 bag record /scan /wheel/odometry /imu/data_raw /imu/data /tf_static
```

So sánh ba cấu hình EKF trên cùng bag, từng lượt riêng. Trong lượt phát lại,
tắt launch phần cứng; khởi động EKF và SLAM riêng với use_sim_time=true, phát bag
với `--clock`. EKF cần tham số `imu0:=/imu/data_raw` cho cấu hình mới,
`imu0:=/imu/data` cho bản baseline; không đặt imu0 khi thử wheel-only.
Phát lại /tf_static với QoS transient-local nếu trình phát không chọn đúng.
So sánh độ trôi khi đứng yên, góc quay và mức lệch vệt tường sau khép vòng
trước khi quyết định dùng gyro cho bản đồ thực tế.

### Thử bánh trên giá kê và bộ đếm quãng đường

Nạp bản firmware mới có giao thức BENCH_1. Đóng launch và Serial Monitor.
Kê chắc robot, để bánh quay tự do và kiểm tra điện áp nguồn phù hợp với
động cơ. Chạy từ terminal Ubuntu có quyền mở cổng ESP32:

```bash
source /opt/ros/humble/setup.bash
source ~/DoAn_Robot/install/setup.bash
ros2 run robot_bringup bench_wheels   --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00   --csv "$HOME/wheel_bench.csv"
```

Công cụ yêu cầu gõ GO trước mỗi lượt. Các mức 64, 100 và 160 chạy 3 giây
mỗi hướng kiểm tra; ở mức 255, mỗi hướng chạy 10 giây. Để chỉ chạy đúng
PWM tối đa 4 hướng × 10 giây và không hỏi GO:

```bash
ros2 run robot_bringup bench_wheels   --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00   --csv "$HOME/wheel_bench_255.csv"   --calibration "$HOME/robot_calibration.yaml"   --pwm 255 --duration 10 --yes
```

Sau khi có dữ liệu, hiệu chỉnh PI tốc độ hai bánh:

```bash
ros2 run robot_bringup tune_speed   --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5CF7072537-if00   --csv "$HOME/wheel_speed_tune.csv"   --calibration "$HOME/robot_calibration.yaml"   --speed 0.15 --duration 6 --kp 0.08 --ki 0.5   --directions tien,lui,trai,phai --yes
```

Công cụ in sai số RPM và độ lệch hai bánh; mục tiêu là sai số dưới 2–3%.
Với bộ bánh hiện tại, PI đã đạt 0.0–0.2% ở 0.15–0.6 m/s và dưới 0.7% ở
0.7 m/s. Trên 0.7 m/s, PWM có thể bão hòa khi pin yếu nên sai số tăng; sạc
pin đầy trước khi thử mức cao. Dùng Ctrl+C để dừng. Sau mỗi lượt, kiểm tra
dấu, RPM và quãng đường quy đổi. Không dùng chung cổng với USB bridge.

Tệp `robot.yaml` dùng khoảng cách hai tâm bánh từ RobotUDRF
(`track: 0.208613076` m) và đường kính lăn 65 mm cho quy đổi encoder.
Nếu đo được khoảng cách thực tế khác, cập nhật `wheels.track` trong tệp
hiệu chuẩn. Bộ đếm lượt chạy trong GUI tính tổng
độ lớn dịch chuyển tâm xe và từng bánh từ encoder. Phép thử trên giá chỉ cho
quãng đường quy đổi từ bánh. Kiểm chứng bằng chạy thẳng 2 m trên sàn sau khi
chỉnh PI.

Nếu chạy trên sàn mà xe vẫn lệch dù hai bánh đã đều tốc độ, nguyên nhân còn
lại là đường kính hiệu dụng hoặc ma sát hai bên khác nhau. Hiệu chỉnh bằng
cách tăng nhẹ đường kính hiệu dụng của bánh phía xe lệch về, hoặc giảm nhẹ
bánh còn lại, rồi chạy lại 2 m. Chỉ chỉnh vài phần trăm mỗi lần.

### Tiến tay PWM tối đa

Khi giữ phím lên, bridge gửi lệnh UART `F` và firmware cấp PWM 255/255 theo
chiều tiến. Nạp firmware mới hỗ trợ `F` trước khi dùng. Nhả phím để dừng.
Các hướng lái còn lại và Nav2 tiếp tục dùng PI khi đã bật. Kê chắc xe để thử trước khi đặt bánh xuống sàn. Ở cùng PWM tối đa, tốc độ hai bánh có thể khác nhau.

### SolidWorks URDF trong RViz

Để chuyển bản lắp `RobotUDRF.STEP`, chạy từ thư mục dự án trong Ubuntu:

```bash
/usr/bin/python3 -m venv --system-site-packages ~/.venvs/doan-cad
~/.venvs/doan-cad/bin/python -m pip install cadquery-ocp
~/.venvs/doan-cad/bin/python tools/convert_robot_step.py \
  /mnt/c/Users/Admin/Downloads/RobotUDRF.STEP
source /opt/ros/humble/setup.bash
colcon build --packages-up-to robot_bringup
source install/setup.bash
```

Launch chính tự nạp URDF đã tạo. Khi `wheels.track` bằng 0, launch tự lấy
khoảng cách ngang giữa hai tâm bánh trong mô hình đóng gói. Giá trị dương
trong tệp hiệu chuẩn có ưu tiên cao hơn. Nếu đã đo tâm quét LiDAR hoặc
tâm chip IMU trong hệ CAD, truyền lần lượt `--laser-center-mm X Y Z` hoặc
`--imu-center-mm X Y Z` khi chuyển đổi. Nếu bỏ qua, bộ chuyển đổi lấy tâm
hộp bao của đế LiDAR và module IMU làm mốc ban đầu. Trục +X hướng về phía
LiDAR, +Y sang trái xe, +Z hướng lên. Launch chính phát góc quay hai bánh chủ
động từ encoder và ước lượng góc xoay càng, góc lăn của bánh tự do.

`robot.yaml` lưu kích thước bao, tâm bánh và mốc cảm biến trong
`geometry_cad`. Đường kính CAD 68 mm dùng để tham chiếu hình học.
Footprint Nav2 lấy từ kích thước bao CAD và làm tròn ra ngoài từ
`base_link`. Điền `mass_kg` theo số cân thực tế khi có.

Để dùng một bản URDF xuất sẵn từ SolidWorks:

Xuất cụm SolidWorks thành URDF cùng thư mục mesh; giải nén và giữ nguyên cấu
trúc bản xuất. Chuẩn hóa URDF trước khi chạy: gốc `base_link` trên mặt sàn
ngay dưới trung điểm hai bánh chủ động; X tiến, Y trái, Z lên. Tâm khớp từng
bánh nằm ở tâm trục. Cho hai khớp chủ động loại `continuous` và trục +Y
theo hệ thân xe. Giữ bánh tự do ở tư thế CAD. Giữ hai chuỗi khớp cố định từ
`base_link` tới `laser_frame` và `imu_link` theo tâm đo và hướng thực tế.
Khai báo mọi kích thước theo mét, hoặc khai báo scale mesh nếu tệp mesh dùng mm.

Thêm vào lệnh launch:

```bash
model_urdf:=/đường/dẫn/robot.urdf rviz_view:=3d
```

Dùng `rviz_view:=2d` để xem từ trên xuống. Nếu khớp bánh mang tên khác,
thêm `left_wheel_joint:=...` và `right_wheel_joint:=...`. Với URDF, TF cảm biến
lấy từ mô hình; /scan và /imu vẫn lấy từ thiết bị thật. Đo `track` theo tâm hai
bánh và `footprint_m` bao quanh xe rồi cập nhật tệp hiệu chuẩn riêng trước
khi bật odometry/Navigation. Kiểm tra một vật cản phía trước và một vật cản
bên trái để đối chiếu vị trí scan trong RViz.

Trong RViz 3D, chọn **Move Camera** ở thanh công cụ và **Orbit** ở bảng
**Views**. Kéo chuột trái để xoay góc nhìn quanh robot, kéo chuột giữa
để dịch góc nhìn và cuộn để zoom. Dùng **Focus Camera** rồi bấm vào vị trí
muốn lấy làm tâm, hoặc **Select** để kiểm tra đối tượng và **Measure**
để đo khoảng cách. **Displays** cho phép bật/tắt RobotModel, TF, LiDAR
và lưới. Các thao tác camera chỉ thay đổi góc nhìn.

### Xem mô hình riêng trong RViz

Dừng launch robot thật trước khi mở bản xem trước để tránh trùng TF.
Sau khi chuyển STEP và build, chạy `ros2 launch robot_bringup robot_preview.launch.py`.
Thêm `rviz_view:=2d` để xem từ trên xuống hoặc `model:=schematic` để xem bản
minh họa. Launch xem trước chỉ khởi động RViz và robot_state_publisher.
