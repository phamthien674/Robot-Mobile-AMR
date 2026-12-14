# Robot-Mobile-AMR – Robot tự hành 2 bánh vi sai (2WD) dùng LiDAR 2D, Mini PC, ESP32-S3 và ROS 2

![ROS 2](https://img.shields.io/badge/ROS%202-Humble-22314E?logo=ros)
![ESP32-S3](https://img.shields.io/badge/MCU-ESP32--S3-E7352C?logo=espressif&logoColor=white)
![LiDAR](https://img.shields.io/badge/LiDAR-Camsense%20X2-0A7BBB)
![SLAM](https://img.shields.io/badge/SLAM-slam__toolbox-4C9A2A)
![Nav2](https://img.shields.io/badge/Navigation-Nav2%20%2B%20AMCL-6A1B9A)
![GUI](https://img.shields.io/badge/GUI-PyQt6-41CD52?logo=qt&logoColor=white)
![Firmware](https://img.shields.io/badge/firmware-doan--drive--2.0.9-555)

> **Đồ án môn học Đồ án Robot (MET456) – Trường Đại học Công nghệ TP.HCM (HUTECH), ngành Robot và Trí tuệ nhân tạo.**
> Đề tài: *Thiết kế và thi công robot di động tự hành hai bánh chủ động (2WD), ứng dụng LiDAR 2D, Mini PC và ESP32-S3 để xây dựng bản đồ và điều hướng trong nhà.*

Robot gồm **2 tầng xử lý**:

- **ESP32-S3 (tầng thấp):** đọc encoder hai bánh, chạy vòng điều khiển tốc độ PI, gửi lệnh tới driver động cơ **MKE-M18** qua I²C, đọc IMU **MPU6050**, và giữ **máy trạng thái an toàn** (watchdog 200 ms, ESTOP, phát hiện kẹt bánh).
- **Mini PC chạy ROS 2 Humble (tầng cao):** nhận dữ liệu qua **giao thức USB-Serial có phiên bản v2**, tính **wheel odometry**, lọc IMU bằng **Madgwick**, hợp nhất bằng **EKF** (`robot_localization`), lập bản đồ bằng **SLAM Toolbox** với **LiDAR Camsense X2**, định vị **AMCL** và điều hướng **Nav2**. Kèm **GUI PyQt6** để giám sát, ARM/DISARM, dừng khẩn, quản lý bản đồ và đặt đích.

---

## 📑 Mục lục

1. [Video demo](#-video-demo)
2. [Sinh viên thực hiện](#-sinh-viên-thực-hiện)
3. [Sơ đồ khối hệ thống](#-sơ-đồ-khối-hệ-thống)
4. [Phần cứng & thông số đã đo](#-phần-cứng--thông-số-đã-đo)
5. [Cấu trúc repo](#-cấu-trúc-repo)
6. [Dữ liệu cảm biến & tiền xử lý](#-dữ-liệu-cảm-biến--tiền-xử-lý)
7. [Đầu vào → đầu ra của từng tầng](#-đầu-vào--đầu-ra-của-từng-tầng)
8. [Kết quả thực nghiệm](#-kết-quả-thực-nghiệm)
9. [Cài đặt & chạy nhanh](#️-cài-đặt--chạy-nhanh)
10. [Ưu điểm](#-ưu-điểm)
11. [Nhược điểm](#️-nhược-điểm)
12. [Lỗ hổng còn sót & cách khắc phục](#-lỗ-hổng-còn-sót--cách-khắc-phục)
13. [Hướng phát triển](#️-hướng-phát-triển)
14. [Tài liệu](#-tài-liệu)

---

## 🎬 Video demo

[![Video robot tự hành – bản đồ SLAM và robot chạy thật](docs/images/video_tuhanh_thumb.jpg)](https://github.com/phamthien674/Robot-Mobile-AMR/releases/download/1.0.0/Video_TuHanh.mp4)

Video nằm trong **[Release 1.0.0](https://github.com/phamthien674/Robot-Mobile-AMR/releases/tag/1.0.0)**. Bấm link để **tải file `.mp4` về**, rồi mở bằng trình xem video (GitHub không phát video ngay trên trang).

| Video | Thời lượng | Dung lượng | Tải về |
|---|:-:|:-:|---|
| Bản đồ SLAM + robot chạy trong phòng | 44 giây (quay dọc 720×1280) | 11,8 MB | **[▶ Video_TuHanh.mp4](https://github.com/phamthien674/Robot-Mobile-AMR/releases/download/1.0.0/Video_TuHanh.mp4)** |
| Video thực nghiệm đầy đủ | 2 phút 03 giây (quay dọc 720×1280) | 32,3 MB | **[▶ VideoThucNghiem.mp4](https://github.com/phamthien674/Robot-Mobile-AMR/releases/download/1.0.0/VideoThucNghiem.mp4)** |

**Nội dung `Video_TuHanh.mp4`:**

| Thời điểm | Nội dung |
|---|---|
| 0:00 – 0:22 | Màn hình laptop hiển thị **bản đồ lưới 2D** đang được dựng: vùng trống màu trắng, tường và vật cản màu đen, điểm quét LiDAR màu xanh quanh robot. |
| 0:22 – 0:44 | **Robot thật** chạy trên sàn trong phòng, đi qua giữa bình chữa cháy và thùng carton dùng làm vật cản; trên robot thấy Mini PC, LiDAR và chassis hai tầng. |

`VideoThucNghiem.mp4` xen kẽ hai loại cảnh trên: màn hình bản đồ trên laptop, thao tác điều khiển trên laptop, và robot chạy quanh các vật cản trong phòng.

> Video không cho biết robot đang được lái tay hay đang chạy theo Nav2. Theo báo cáo, **điều hướng tự hành tới đích chưa được nghiệm thu** (xem [Kết quả](#-kết-quả-thực-nghiệm)).

---

## 👥 Sinh viên thực hiện

| STT | Họ và tên | GitHub | Vai trò |
|:-:|---|---|---|
| 1 | Lê Phạm Duy Khôi | – | Sinh viên thực hiện (theo báo cáo) |
| 2 | Phạm Thành Thiện | [@phamthien674](https://github.com/phamthien674) | Sinh viên thực hiện (theo báo cáo), chủ repo |
| 3 | Lại Đỗ Minh Quân | [@MinhQuan1411](https://github.com/MinhQuan1411) | Đồng tác giả repo |

- **Giảng viên hướng dẫn:** Nguyễn Trọng Hải
- **Lớp:** 23DRTA1. Giao đề 28/09/2026, nộp báo cáo 06/12/2026.
- **Báo cáo đầy đủ:** [`BaocaoDoanRobot_theo_cau_truc_PDF.docx`](BaocaoDoanRobot_theo_cau_truc_PDF.docx) (5 chương, 38 bảng, phụ lục A–G).

---

## 🧩 Sơ đồ khối hệ thống

### 1. Kiến trúc phần cứng – phần mềm 2 tầng

```mermaid
flowchart LR
    subgraph PC["💻 Mini PC · Ubuntu + ROS 2 Humble"]
        direction TB
        GUI["🖥️ GUI PyQt6<br/>app.py · ARM / DISARM / DỪNG KHẨN<br/>quản lý bản đồ · đặt đích"]
        BR["🔌 usb_bridge<br/>serial_protocol v2<br/>session · challenge · kiểm tra tuổi mẫu"]
        EST["🧮 Ước lượng trạng thái<br/>wheel odometry · Madgwick · EKF"]
        SLAM["🗺️ SLAM Toolbox<br/>bản đồ 0,05 m/ô"]
        NAV["🧭 AMCL + Nav2<br/>costmap · planner · controller"]
        RVIZ["📺 RViz2<br/>RobotModel · TF · scan · map"]
    end

    subgraph MCU["⚙️ ESP32-S3 · firmware doan-drive-2.0.9"]
        direction TB
        SAFE["🛡️ Máy trạng thái an toàn<br/>watchdog 200 ms · ESTOP · stall"]
        PI["🎛️ PI tốc độ 2 bánh<br/>kp 0,08 · ki 0,5"]
        ENC["🔢 Đọc encoder<br/>GPIO 4/5 trái · 6/7 phải"]
    end

    LID["📡 LiDAR 2D<br/>Camsense X2"]
    DRV["🔋 Driver MKE-M18<br/>I²C 0x40"]
    MOT["🛞 2 × GA25-370<br/>12 V · 280 RPM · encoder"]
    IMU["🧭 MPU6050<br/>I²C 0x69"]

    LID -- "USB-UART · /scan" --> SLAM
    LID -.-> RVIZ
    GUI <--> BR
    BR <-- "USB-Serial 115200<br/>khung tin v2" --> SAFE
    SAFE --> PI
    PI -- "I²C 100 kHz<br/>SDA 8 · SCL 9" --> DRV
    DRV --> MOT
    MOT -- "xung A/B" --> ENC
    ENC --> PI
    IMU -- "I²C" --> SAFE
    BR --> EST
    EST --> SLAM
    SLAM --> NAV
    NAV -- "cmd_vel" --> BR
    EST -.-> RVIZ
    SLAM -.-> RVIZ

    classDef input fill:#E3F2FD,stroke:#1E88E5,stroke-width:2px,color:#0D47A1
    classDef ctrl fill:#E8F5E9,stroke:#43A047,stroke-width:2px,color:#1B5E20
    classDef comm fill:#FFF8E1,stroke:#F9A825,stroke-width:2px,color:#E65100
    classDef proc fill:#EDE7F6,stroke:#5E35B1,stroke-width:2px,color:#311B92
    classDef out fill:#FFEBEE,stroke:#E53935,stroke-width:2px,color:#B71C1C
    class LID,IMU,ENC input
    class SAFE,PI,GUI ctrl
    class BR comm
    class EST,SLAM,NAV proc
    class DRV,MOT,RVIZ out
    style PC fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
    style MCU fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
```

> 🔵 Cảm biến · 🟢 Điều khiển · 🟡 Truyền thông · 🟣 Xử lý ROS 2 · 🔴 Chấp hành / hiển thị

### 2. Luồng ước lượng vị trí, lập bản đồ và điều hướng

```mermaid
flowchart LR
    E["🔢 Encoder trái/phải<br/>451,75 / 450,95 xung/vòng"] --> WO["📐 Wheel odometry<br/>/wheel/odometry<br/>bánh 65 mm · vệt 208 mm"]
    I["🧭 MPU6050<br/>/imu/data_raw"] --> MG["🌀 Madgwick<br/>use_mag = false<br/>/imu/data"]
    WO --> EKF["🧮 EKF robot_localization<br/>2D · 30 Hz<br/>vx, vy, ω_z"]
    MG -. "ω_z (chỉ khi IMU đã xác minh)" .-> EKF
    EKF -- "TF odom → base_link" --> ST["🗺️ SLAM Toolbox<br/>mapping · 0,05 m/ô"]
    L["📡 /scan Camsense X2<br/>0,12 – 8 m"] --> ST
    ST -- "lưu map" --> MAP[("💾 phong.yaml / .pgm")]
    MAP --> AM["📍 AMCL<br/>TF map → odom"]
    L --> AM
    AM --> N2["🧭 Nav2<br/>global + local costmap<br/>inflation 0,30 m"]
    G["🎯 Đích từ GUI / RViz"] --> N2
    N2 -- "/cmd_vel" --> B["🔌 usb_bridge<br/>kẹp vx −0,40…0,50 m/s · ω ±3 rad/s"]
    B -- "lệnh tốc độ bánh" --> F["⚙️ ESP32-S3"]

    classDef input fill:#E3F2FD,stroke:#1E88E5,stroke-width:2px,color:#0D47A1
    classDef proc fill:#EDE7F6,stroke:#5E35B1,stroke-width:2px,color:#311B92
    classDef store fill:#E0F2F1,stroke:#00897B,stroke-width:2px,color:#004D40
    classDef comm fill:#FFF8E1,stroke:#F9A825,stroke-width:2px,color:#E65100
    classDef out fill:#FFEBEE,stroke:#E53935,stroke-width:2px,color:#B71C1C
    class E,I,L,G input
    class WO,MG,EKF,ST,AM,N2 proc
    class MAP store
    class B comm
    class F out
```

### 3. Máy trạng thái an toàn trong firmware

```mermaid
stateDiagram-v2
    [*] --> DISARMED: khởi động (BOOT)
    DISARMED --> ARMED: ARM tay / ARM ROS<br/>có phiên USB hợp lệ
    ARMED --> RUNNING: lệnh tốc độ mới
    RUNNING --> ARMED: lệnh dừng
    ARMED --> DISARMED: DISARM (MANUAL)
    RUNNING --> DISARMED: mất lệnh > 200 ms (WATCHDOG)
    DISARMED --> ESTOP: DỪNG KHẨN
    ARMED --> ESTOP: DỪNG KHẨN
    RUNNING --> ESTOP: DỪNG KHẨN
    RUNNING --> FAULT: MOTOR_I2C · kẹt bánh<br/>CONTROL_TIMING
    ESTOP --> DISARMED: xác nhận xoá lỗi (CLEARED)
    FAULT --> DISARMED: xác nhận xoá lỗi (CLEARED)
```

> Lệnh tới driver là **xung có thời hạn 40 ms**: nếu ESP32-S3 không gửi lệnh mới, driver tự ngừng cấp điện cho động cơ. Robot **không tự ARM lại** sau ESTOP hoặc FAULT.

---

## 🔩 Phần cứng & thông số đã đo

| Thành phần | SL | Ghi chú |
|---|:-:|---|
| Mini PC | 1 | Ubuntu, ROS 2 Humble, GUI, RViz2 |
| ESP32-S3 + đế mở rộng | 1 + 1 | Điều khiển cấp thấp; board **dùng chung với dự án IoT** đo rung động cơ |
| Động cơ GA25-370 có encoder | 2 | 12 V, 280 RPM danh định |
| Driver MKE-M18 | 1 | Giao tiếp I²C, địa chỉ `0x40` |
| MPU6050 | 1 | IMU của robot, địa chỉ `0x69` (AD0 = HIGH). Báo cáo ghi MPU6050; firmware nhận cả MPU6050 và MPU6500, log ngày 06/12 đọc ra MPU6500 |
| LiDAR 2D Camsense X2 | 1 | Khoảng 7 Hz, tầm dùng 0,12 – 8 m |
| Bánh chủ động Ø65 mm / bánh caster | 2 / 1 | Chassis 2 tầng, thiết kế trên SolidWorks |
| Pin, BMS, DC-DC, dây, bảo vệ | – | Báo cáo ghi "cần xác nhận" |
| Dừng khẩn vật lý | – | **Chưa có minh chứng** |

**Thông số trong [`src/robot_bringup/config/robot.yaml`](src/robot_bringup/config/robot.yaml)** (ghi là đo thực tế ngày 03–06/12/2026):

| Thông số | Giá trị | Nguồn |
|---|---|---|
| Đường kính bánh trái / phải | 0,065 / 0,065 m | Đo tay |
| Vệt bánh (track) | 0,208 m | Đo tay; CAD 208,613 mm; chưa chạy UMBmark |
| Xung encoder mỗi vòng bánh | trái 451,75 (SD 1 đếm) · phải 450,95 (SD 29 đếm) | Quay tay 10 vòng × nhiều lượt |
| PI tốc độ | kp 0,08 · ki 0,5 | Thử trên giá 0,15–0,7 m/s |
| Footprint [trước, sau, trái, phải] | 0,235 / 0,100 / 0,131 / 0,131 m | Bao ngoài CAD |
| Kích thước CAD (D × R × C) | 333 × 260 × 254 mm | RobotUDRF |
| `imu_pose`, `lidar_pose`, `gyro_bias`, `mass_kg` | `null` | **Chưa đo** |

**Giới hạn chuyển động của firmware 2.0.9** ([`FIRMWARE_2_0_9.md`](diagnostics/reports/fw_2_0_9/FIRMWARE_2_0_9.md)):

| | 2.0.8 | **2.0.9 (hiện tại)** |
|---|:-:|:-:|
| Tốc độ tối đa mỗi bánh | 0,25 m/s | **0,60 m/s** |
| Gia tốc (slew) | 0,45 m/s² | **1,0 m/s²** |
| Báo kẹt bánh: PWM tối thiểu | 25 % | **90 %** |
| Báo kẹt bánh: thời gian | 0,3 s | **1,0 s** |

Watchdog 200 ms, tuổi lệnh 150 ms, ESTOP và xung 40 ms giữ nguyên. Lái tay qua GUI: tiến 0,50 m/s, lùi 0,35 m/s, quay ±2,5 rad/s.

---

## 📁 Cấu trúc repo

| Đường dẫn | Nội dung |
|---|---|
| `firmware/robot_drive/` | Firmware ESP32-S3 chính: `robot_drive.ino`, `drive_safety.h` (giới hạn, watchdog, stall) |
| `firmware/robot_io_check/` | Sketch kiểm tra I/O và bus I²C |
| `firmware/robot_iot/` | Phần IoT đo rung (Wi-Fi AP, HTTP); bí mật nằm trong `iot_secrets.h` (đã `.gitignore`) |
| `src/robot_bringup/` | Package ROS 2: launch (`robot`, `slam`, `navigation`…), `config/` (EKF, SLAM, RViz, `robot.yaml`), `scripts/` (`usb_bridge`, `serial_protocol.py`, `scan_filter`…), URDF và mesh STL xuất từ SolidWorks |
| `src/lidar_viewer/` | Launch và cấu hình RViz cho Camsense X2 |
| `gui/` | GUI PyQt6 (`qt_robot_panel.py`, `navigation_panel.py`, `map_panel.py`) và Map Editor web (`editor_server.py`, chỉ nghe `127.0.0.1:8765`) |
| `tools/` | Thử động cơ trên giá, hiệu chuẩn encoder/IMU, chuyển firmware, teleop bàn phím |
| `diagnostics/` | Baseline hệ thống, 30 bản lịch sử, 50 báo cáo preflight, báo cáo từng firmware và test offline |
| `app.py`, `dieu_khien.sh`, `monitor_launcher.py` | Mở GUI ở chế độ **chỉ giám sát** (`app.py`) hoặc **điều khiển** (`dieu_khien.sh` = `app.py --control`) |
| `FPS_.csv` | Log thô 119.634 dòng × 9 cột, không có header, dấu thời gian Unix từ 03/12/2026 |
| `BaocaoDoanRobot_theo_cau_truc_PDF.docx` | Báo cáo đồ án |
| `docs/HUONG_DAN_VAN_HANH.md` | Hướng dẫn vận hành chi tiết (README cũ của nhóm) |

---

## 📊 Dữ liệu cảm biến & tiền xử lý

```mermaid
flowchart TB
    subgraph FW["⚙️ Trên ESP32-S3"]
        A1["Đếm xung A/B"] --> A2["Nhân dấu encoder<br/>trái −1 · phải +1"]
        A2 --> A3["Tốc độ = Δxung × 10⁶ / Δt(µs)"]
        A3 --> A4{"Δt hợp lệ?<br/>tốc độ ≤ giới hạn?"}
        A4 -- "không" --> A5["FAULT<br/>CONTROL_TIMING / ENCODER"]
        A4 -- "có" --> A6["PI + slew 1,0 m/s²<br/>kẹp PWM ±100 %"]
        A7["Đọc MPU6050 thô"] --> A8["Gói telemetry v2<br/>us · session · boot"]
        A3 --> A8
    end
    subgraph HOST["💻 Trên Mini PC"]
        B1["serial_protocol.parse<br/>kiểm tra version, kiểu, khoảng giá trị"] --> B2{"Mẫu cũ hơn 120 ms<br/>hoặc RTT > 80 ms?"}
        B2 -- "có" --> B3["Bỏ mẫu · mất link → DISARM"]
        B2 -- "không" --> B4["xung/s → m/s<br/>π·D / xung_mỗi_vòng"]
        B4 --> B5["/wheel/odometry + joint_states"]
        B1 --> B6["/imu/data_raw<br/>covariance gia tốc 0,25"]
        B6 --> B7["Madgwick → /imu/data"]
        C1["/scan Camsense X2"] --> C2["scan_filter (tuỳ chọn)<br/>Kalman từng tia khi đứng yên<br/>→ /scan/filtered"]
        C1 --> C3["SLAM Toolbox<br/>chỉ dùng 0,12 – 8 m"]
    end
    A8 -- "USB-Serial" --> B1

    classDef input fill:#E3F2FD,stroke:#1E88E5,stroke-width:2px,color:#0D47A1
    classDef proc fill:#EDE7F6,stroke:#5E35B1,stroke-width:2px,color:#311B92
    classDef out fill:#FFEBEE,stroke:#E53935,stroke-width:2px,color:#B71C1C
    class A1,A7,C1 input
    class A2,A3,A6,A8,B1,B4,B5,B6,B7,C2,C3 proc
    class A5,B3 out
    style FW fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
    style HOST fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
```

| # | Bước | Ở đâu | Chi tiết | Lý do |
|:-:|---|---|---|---|
| 1 | Chuẩn hoá dấu encoder | `robot_drive.ino` | `kLeftEncoderSign = −1`, `kRightEncoderSign = +1` | Hai động cơ lắp ngược chiều; tiến phải ra tốc độ dương ở cả hai bánh |
| 2 | Tính tốc độ bánh | `robot_drive.ino` | Δxung × 10⁶ / Δt (xung/s), dùng phép trừ có dấu để chịu được tràn bộ đếm | Không phụ thuộc chu kỳ cố định |
| 3 | Kiểm tra hợp lệ | `drive_safety.h` | Δt quá lớn → `CONTROL_TIMING`; tốc độ đo vượt ngưỡng hoặc kẹt bánh → `ENCODER_OR_STALL` | Không đưa số đo sai vào PI |
| 4 | Giới hạn gia tốc (slew) | `drive_safety.h` | 1,0 m/s² | Tránh giật, tránh trượt bánh |
| 5 | Đóng gói telemetry | firmware → `serial_protocol.py` | Khung v2 tối đa 768 byte, có `session`, `boot`, `us` | Phát hiện ESP32 reset và mẫu cũ |
| 6 | Kiểm tra độ tươi | `serial_protocol.py` | Tuổi mẫu ≤ 120 ms, RTT ≤ 80 ms, đồng bộ đồng hồ mỗi 2 s | Lệnh và odometry chỉ dùng dữ liệu mới |
| 7 | Xung → mét | `usb_bridge` | v = xung/s × π·0,065 / 451 | Ra `/wheel/odometry` và `joint_states` |
| 8 | Lọc IMU | `imu_filter_madgwick` | `use_mag = false`, `orientation_stddev = 0,17` | Có roll/pitch/yaw tương đối từ gyro + gia tốc |
| 9 | Hợp nhất EKF | `ekf.yaml`, `robot.launch.py` | 2D, 30 Hz; odometry: vx, vy, ω_z. IMU (ω_z) **chỉ được thêm** khi có `gyro_bias`, TF của IMU và `main_imu_verified:=true`; nếu không, EKF chạy chỉ với encoder. Thiếu `track` thì tắt hẳn odometry/EKF | Không đưa cảm biến chưa xác minh vào ước lượng |
| 10 | Lọc LiDAR | `slam.yaml`; `scan_filter` (tuỳ chọn, không có trong launch) | SLAM chỉ dùng tia 0,12 – 8,0 m. `scan_filter` làm mượt từng tia bằng Kalman 1 chiều khi robot **đứng yên ≥ 0,5 s**, reset khi robot chạy hoặc khoảng cách nhảy > 0,10 m, xuất `/scan/filtered` | Bỏ điểm quá gần (thân robot) và quá xa; giảm nhiễu khi đứng yên mà không làm nhoè khi chạy |
| 11 | Lập bản đồ | `slam.yaml` | 0,05 m/ô; chỉ cập nhật khi đi được **0,20 m hoặc quay 0,20 rad** | Mỗi lần khớp scan của X2 (khoảng 7 Hz, thưa) lệch 1–2°; cập nhật dày quá sẽ cộng dồn sai số |

---

## 🎯 Đầu vào → đầu ra của từng tầng

| Tầng | Đầu vào | Đầu ra | Vì sao chọn |
|---|---|---|---|
| ESP32-S3 | Lệnh tốc độ 2 bánh (m/s) qua USB; xung encoder; MPU6050 | PWM tới MKE-M18; telemetry (tốc độ, xung, IMU, trạng thái, lý do lỗi) | Vòng PI cần thời gian thực, không để tải SLAM trên PC làm trễ |
| `usb_bridge` | `/cmd_vel` (vx, ω_z); telemetry | Lệnh tốc độ bánh theo động học vi sai; `/wheel/odometry`, `/imu/data_raw`, `joint_states` | Một điểm duy nhất kẹp giới hạn và giữ phiên an toàn |
| EKF | `/wheel/odometry`, `/imu/data` | TF `odom → base_link` | Encoder tốt khi đi thẳng, gyro tốt khi quay |
| SLAM Toolbox | `/scan`, TF odom | `/map`, TF `map → odom`, file `phong.yaml/.pgm` | Thư viện chuẩn của ROS 2, có loop closing |
| AMCL + Nav2 | Bản đồ đã lưu, `/scan`, TF; đích từ GUI/RViz | `/cmd_vel` | Định vị trên bản đồ cố định và lập đường tránh vật cản |
| GUI | Telemetry, trạng thái Nav2 | ARM/DISARM, dừng khẩn, đặt đích, lưu bản đồ | Người vận hành luôn có quyền dừng |

**Động học vi sai dùng trong bridge:** v_trái = vx − ω·b/2, v_phải = vx + ω·b/2 với b = 0,208 m. Ngược lại vx = (v_phải + v_trái)/2, ω = (v_phải − v_trái)/b.

---

## 📈 Kết quả thực nghiệm

Báo cáo phân loại minh chứng thành 4 mức: **Quan sát trực tiếp** (ảnh/video) · **Nhóm xác nhận** · **Đã tích hợp** (có giao diện/dữ liệu) · **Đã nghiệm thu** (có phép thử, log, đối chiếu). README giữ đúng cách phân loại đó.

| Hạng mục | Kết quả | Mức minh chứng |
|---|---|---|
| Thiết kế & thi công | CAD SolidWorks chassis 2 tầng, URDF + mesh STL; robot thật trong video | Quan sát trực tiếp |
| Điều khiển tay | Robot tiến/lùi/quay được; GUI ngày 07/12 ở trạng thái DISARMED, quãng đường hiển thị 1,272 m | Nhóm xác nhận |
| PI tốc độ trên giá | Sai số tốc độ 0,0–0,7 %, lệch giữa 2 bánh 0,0–0,6 % ở 0,15–0,7 m/s (ghi trong `robot.yaml`, 03/12) | Thử trên giá, chưa có đồ thị đáp ứng |
| An toàn trên giá (fw 2.0.7) | Watchdog, STOP, DISARM, ESTOP, khoá ESTOP: PASS khi thử trên giá | Có log trong `diagnostics/` |
| Encoder / IMU / LiDAR | Hiển thị trên GUI và RViz2; GUI 06/12: gia tốc Z = 1,01 g, yaw 150,55° | Đã tích hợp |
| Madgwick / EKF | Có đầu ra trên GUI; EKF x/y = −0,16/−0,02 m tại thời điểm chụp | Đã tích hợp, **chưa đánh giá sai số** |
| SLAM | Bản đồ phòng `phong.yaml` ngày 07/12, 0,050 m/ô, thấy rõ đường biên và vật cản | Có bản đồ bước đầu |
| Độ trôi SLAM | map → odom lệch **1–2° mỗi lần cập nhật** khi chạy (khoảng 100° trong 100 s) trước khi chỉnh `slam.yaml` | Đo ngày 07/12 |
| AMCL / Nav2 | Có lớp hạt AMCL, Nav2 Goal, costmap; nhưng Navigation/Localization vẫn "unknown", costmap còn cảnh báo | **Chưa nghiệm thu** |
| PID, hiệu chuẩn bánh, điều hướng N01–N03 | Báo cáo đã soạn sẵn phương pháp đo và bảng ghi | **Chưa đo** |

---

## ⚙️ Cài đặt & chạy nhanh

> Hướng dẫn đầy đủ (Camsense X2, RViz, GUI, SLAM, thử bánh trên giá, URDF): **[docs/HUONG_DAN_VAN_HANH.md](docs/HUONG_DAN_VAN_HANH.md)**.

**Yêu cầu:** Ubuntu 22.04 + ROS 2 Humble; Python 3 + PyQt6; Arduino IDE / arduino-cli với core ESP32 2.0.17 (FQBN `esp32:esp32:esp32s3`); driver ROS 2 cho Camsense X2 (`hclidar_driver_ros2`, **không có sẵn trong repo**).

```bash
# 1. Cài phụ thuộc và build
sudo apt install ros-humble-nav2-bringup ros-humble-navigation2 ros-humble-slam-toolbox \
                 ros-humble-robot-localization ros-humble-imu-filter-madgwick \
                 python3-pil python3-numpy python3-scipy
source /opt/ros/humble/setup.bash
colcon build --packages-up-to robot_bringup lidar_viewer
source install/setup.bash

# 2. GUI: mặc định chỉ giám sát; dieu_khien.sh mới cho phép ARM động cơ
python3 app.py
./dieu_khien.sh            # = python3 app.py --control

# 3. Lập bản đồ, lưu bản đồ, rồi điều hướng
ros2 launch robot_bringup slam.launch.py
ros2 run nav2_map_server map_saver_cli -f ~/maps/phong
ros2 launch robot_bringup navigation.launch.py map:=$HOME/maps/phong.yaml
```

**Checklist trước khi cho robot chạy trên sàn:**

- [ ] Firmware trên board đúng `doan-drive-2.0.9` (chỉ bản này được bridge cho phép lái).
- [ ] Kê bánh lên giá, thử DỪNG KHẨN và DISARM trước.
- [ ] Có người giám sát và có cách **ngắt nguồn động cơ bằng tay**.
- [ ] Bắt đầu ở tốc độ thấp, khu vực không có người và vật dễ vỡ.
- [ ] `main_imu_verified` chỉ đặt `true` khi đã xác minh module, vị trí và hướng trục IMU.

---

## ✅ Ưu điểm

- **Tách 2 tầng rõ ràng:** tải SLAM/Nav2 trên Mini PC không làm trễ vòng PI và watchdog trên ESP32-S3.
- **Giao thức USB có phiên bản v2:** challenge khi bắt tay, `session`/`boot` để phát hiện ESP32 reset, loại mẫu cũ hơn 120 ms hoặc RTT trên 80 ms, giới hạn khung 768 byte.
- **Firmware an toàn nhiều lớp:** máy trạng thái DISARMED / ARMED / RUNNING / ESTOP / FAULT, watchdog 200 ms, xung driver có hạn 40 ms, phát hiện kẹt bánh, không tự ARM lại.
- **Danh sách firmware được phép lái:** bridge chỉ cho lái với `doan-drive-2.0.9`; bản khác chỉ được giám sát.
- **GUI mặc định chỉ giám sát:** phải chạy `--control` mới ARM được động cơ.
- **Map Editor an toàn:** chỉ nghe `127.0.0.1:8765` và kiểm tra `Host`/`Origin`.
- **Thông số đo thật** (bánh, vệt, xung encoder, footprint) và **URDF từ CAD**, khớp giữa RViz2 và robot thật.
- **Bí mật IoT không lên repo:** chỉ có `iot_secrets.example.h` với giá trị `CHANGE_ME`.
- **Hồ sơ truy vết rất chi tiết:** baseline, 30 bản lịch sử, báo cáo từng firmware kèm SHA256 và regression offline.

---

## ⚠️ Nhược điểm

| # | Nhược điểm | Ảnh hưởng |
|:-:|---|---|
| 1 | **Chưa có số liệu định lượng:** bảng PID, hiệu chuẩn bánh, AMCL và điều hướng trong báo cáo đều ghi "Chưa đo" | Chưa chứng minh được độ chính xác và tỷ lệ tới đích |
| 2 | **AMCL/Nav2 chưa nghiệm thu:** Navigation/Localization "unknown", costmap còn cảnh báo | Chưa kết luận robot tự hành tới đích |
| 3 | **SLAM trôi góc** 1–2° mỗi lần khớp scan do Camsense X2 thưa (khoảng 7 Hz) | Bản đồ dài bị cong; đã giảm tần suất cập nhật nhưng chưa đo lại |
| 4 | **IMU chưa xác minh:** `main_imu_verified=false`; `imu_pose`, `gyro_bias`, `gyro_variance` đều `null` | EKF thực chất dựa chủ yếu vào encoder |
| 5 | **Encoder phải nhiễu:** SD 29 đếm/10 vòng so với 1 đếm của bánh trái | Odometry lệch khi quay |
| 6 | **Lỗi MOTOR_I2C** (06/12) chưa có log chứng minh đã hết; driver và IMU dùng chung bus I²C | Robot có thể khoá động cơ giữa chừng |
| 7 | **Vệt bánh 0,208 m chỉ đo tay**, chưa chạy UMBmark | Sai số góc tích luỹ |
| 8 | **ESP32-S3 dùng chung với dự án IoT** | Task Wi-Fi/HTTP của IoT có thể làm trễ vòng điều khiển |
| 9 | `FPS_.csv` **không có header hay mô tả cột** | Người khác không dùng lại được |
| 10 | **Repo nặng khoảng 37 MB file nhị phân** (mesh STL 15,7 MB, video 11,8 MB, báo cáo .docx) | Clone chậm; video đã có trong Release |
| 11 | **Hồ sơ `diagnostics/` rất nhiều** (50 file preflight) | Khó tìm kết quả hiện hành |
| 12 | **Driver Camsense X2 không có trong repo**; chưa có `LICENSE` | Không build lại được trọn bộ; chưa rõ quyền sử dụng |

---

## 🔐 Lỗ hổng còn sót & cách khắc phục

> Dành cho người **tải repo về để dùng hoặc phát triển tiếp**. Robot là thiết bị có động cơ: ưu tiên an toàn người và thiết bị trước.

| Mức | Lỗ hổng | Rủi ro | Cách khắc phục |
|:-:|---|---|---|
| 🔴 Cao | **Không có nút dừng khẩn vật lý / ngắt nguồn động cơ độc lập** (báo cáo: "chưa có minh chứng"; preflight ghi đây là điều kiện chặn khi chạy trên sàn) | Nếu USB, Mini PC hoặc firmware treo, chỉ còn dựa vào watchdog phần mềm | Lắp nút nấm E-stop cắt trực tiếp nguồn động cơ (relay/contactor); thử định kỳ |
| 🔴 Cao | **Firmware 2.0.9 nới giới hạn:** 0,60 m/s, chỉ báo kẹt bánh khi PWM ≥ 90 % trong 1 s; tài liệu ghi stall và ESTOP "chưa xác minh" trên sàn | Bánh bị kẹt có thể bị ép gần hết công suất trong 1 s → nóng động cơ/driver, kẹp tay | Thử stall có kiểm soát trên giá; dùng 2.0.8 (0,25 m/s) khi thử nghiệm; thêm cầu chì/giới hạn dòng |
| 🟠 TB | **Cổng USB-Serial không xác thực người gửi:** challenge chỉ chống lệnh cũ, không chặn chương trình khác trên Mini PC mở cổng và gửi lệnh ARM | Phần mềm lạ trên PC có thể điều khiển robot | Chỉ cho user của bridge truy cập `/dev/ttyACM*` (udev group); khoá cổng độc quyền; có thể thêm HMAC với khoá riêng |
| 🟠 TB | **Teleop qua SSH** (`tools/teleop_ssh.sh`, hướng dẫn dùng cổng 2222 trên máy Windows) | Nếu SSH lộ ra Internet hoặc mật khẩu yếu, người ngoài có thể lái robot | Chỉ dùng trong LAN, đăng nhập bằng SSH key, tắt chuyển tiếp cổng khi không dùng |
| 🟠 TB | **Firmware IoT mở Wi-Fi AP `WiFi_Controller_CAR` và gửi HTTP không mã hoá** tới máy chủ trong LAN, kèm token trong header | Người cùng mạng đọc được token; AP mật khẩu yếu cho người lạ vào mạng robot | Mật khẩu AP mạnh (≥ 12 ký tự), dùng HTTPS hoặc mạng riêng, token ≥ 16 ký tự ngẫu nhiên (code đã chặn token mặc định) |
| 🟡 Thấp | **Ghi thông tin máy cá nhân trong repo public:** IP LAN `192.168.200.166` trong file ví dụ, đường dẫn `C:\Users\Admin\...` trong `AGENTS.md` và log | Lộ cấu trúc mạng / máy của nhóm | Thay bằng giá trị giả (`<IOT_SERVER_IP>`, `<WORKSPACE>`) |
| 🟡 Thấp | **Chưa có giấy phép (LICENSE)** | Người khác không biết được phép dùng lại tới đâu | Thêm `LICENSE` (ví dụ MIT cho code, ghi rõ quyền với báo cáo và video) |

---

## 🛠️ Hướng phát triển

Theo chương 5 của báo cáo, kèm các bước cụ thể:

1. **An toàn trước tiên:** lắp dừng khẩn vật lý, xác minh nguồn/BMS, đo dòng–áp–nhiệt khi chạy tải; tìm và xử lý triệt để lỗi `MOTOR_I2C` (tách bus I²C cho IMU, thêm điện trở kéo lên, ghi log số lỗi).
2. **Hiệu chuẩn:** thu 60 s IMU đứng yên để tính `gyro_bias`/`gyro_variance`, xác minh hướng trục rồi bật `main_imu_verified`; chạy **UMBmark** để hiệu chỉnh vệt bánh và tỉ lệ hai bánh; xử lý nhiễu encoder phải.
3. **Đo định lượng:** ghi `rosbag` cho PID (bước tốc độ hai bánh), đi thẳng 1 m/2 m, quay 90°/180° (5 lượt mỗi chiều), báo cáo trung bình, độ lệch chuẩn và giá trị lớn nhất.
4. **Bản đồ:** so kích thước trên `phong.yaml` với thước đo thật; cân nhắc LiDAR dày hơn (khoảng 10 Hz, 360°) để giảm trôi góc.
5. **AMCL + Nav2:** kiểm tra AMCL hội tụ tại các mốc, sửa cảnh báo costmap, chạy ma trận N01–N03 (≥ 5 lượt mỗi kịch bản) và tính tỷ lệ tới đích.
6. **Tách board IoT** khỏi ESP32-S3 điều khiển động cơ, hoặc chứng minh bằng đo jitter rằng hai phần không ảnh hưởng nhau.
7. **Repo:** thêm header cho `FPS_.csv`, đưa driver Camsense X2 vào dạng submodule, chuyển file lớn sang Release/Git LFS, thêm `LICENSE`.

---

## 📚 Tài liệu

- Báo cáo đồ án: [`BaocaoDoanRobot_theo_cau_truc_PDF.docx`](BaocaoDoanRobot_theo_cau_truc_PDF.docx)
- Hướng dẫn vận hành chi tiết: [`docs/HUONG_DAN_VAN_HANH.md`](docs/HUONG_DAN_VAN_HANH.md)
- Firmware 2.0.9: [`diagnostics/reports/fw_2_0_9/FIRMWARE_2_0_9.md`](diagnostics/reports/fw_2_0_9/FIRMWARE_2_0_9.md) · danh sách firmware: [`FIRMWARE_REGISTRY.md`](diagnostics/firmware_registry/FIRMWARE_REGISTRY.md)
- Kiểm tra hệ thống hiện hành: [`SYSTEM_CONSISTENCY_CHECK.md`](diagnostics/reports/preflight/SYSTEM_CONSISTENCY_CHECK.md)
- ROS 2 Humble · SLAM Toolbox · Navigation2 · robot_localization · imu_filter_madgwick (tài liệu chính thức của từng package)

> Repo chưa có file `LICENSE`. Liên hệ chủ repo [@phamthien674](https://github.com/phamthien674) trước khi dùng lại mã nguồn, báo cáo hoặc video.
