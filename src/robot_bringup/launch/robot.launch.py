import math
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory

import yaml
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, EmitEvent, IncludeLaunchDescription,
                            LogInfo, OpaqueFunction, RegisterEventHandler)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def load_robot_model(path, wheel_joints):
    robot = ET.parse(path).getroot()
    if robot.tag != "robot":
        raise ValueError("model_urdf must be an exported URDF robot")
    links = {link.attrib["name"] for link in robot.findall("link")}
    joints = {joint.attrib["name"]: joint for joint in robot.findall("joint")}
    parents = {joint.find("child").attrib["link"]: joint for joint in joints.values()}
    if links - parents.keys() != {"base_link"}:
        raise ValueError("URDF root must be base_link")

    def fixed_to_base(link):
        seen = set()
        while link != "base_link":
            joint = parents.get(link)
            if link in seen or joint is None or joint.get("type") != "fixed":
                raise ValueError(f"{link} requires a fixed TF chain to base_link")
            seen.add(link)
            link = joint.find("parent").attrib["link"]

    for frame in ("laser_frame", "imu_link"):
        if frame not in links:
            raise ValueError(f"URDF is missing {frame}")
        fixed_to_base(frame)
    for name in wheel_joints:
        joint = joints.get(name)
        if joint is None or joint.get("type") != "continuous":
            raise ValueError(f"URDF is missing continuous wheel joint {name}")
        fixed_to_base(joint.find("parent").attrib["link"])
    if len(set(wheel_joints)) != 2:
        raise ValueError("Wheel joints must have distinct names")

    for mesh in robot.iter("mesh"):
        filename = mesh.attrib["filename"]
        uri = urlsplit(filename)
        if uri.scheme == "package":
            resource = unquote(uri.path.lstrip("/"))
            # Exported package may be outside the ROS workspace.
            roots = [path.parent, path.parent.parent]
            try:
                roots.append(Path(get_package_share_directory(uri.netloc)))
            except PackageNotFoundError:
                pass
            candidates = [root / resource for root in roots]
        elif uri.scheme in ("", "file") and not uri.netloc:
            candidates = [path.parent / unquote(uri.path)]
        else:
            raise ValueError(f"Use a local mesh file: {filename}")
        match = next((candidate for candidate in candidates if candidate.is_file()), None)
        if match is None:
            raise ValueError(f"Mesh not found: {filename}")
        mesh.set("filename", match.resolve().as_uri())
    return ET.tostring(robot, encoding="unicode")


def nodes(context):
    config = yaml.safe_load(Path(LaunchConfiguration("calibration").perform(context)).read_text())
    wheels = config["wheels"]
    for key in ("left_diameter", "right_diameter", "track", "left_counts", "right_counts"):
        wheels[key] = float(wheels[key])
        if not math.isfinite(wheels[key]) or wheels[key] < 0:
            raise ValueError(f"Invalid calibration: {key}")
    for key in ("left_sign", "right_sign"):
        if type(wheels[key]) is not int or wheels[key] not in (-1, 1):
            raise ValueError(f"{key} must be 1 or -1")

    monitor_only = LaunchConfiguration("monitor_only", default="false").perform(context) == "true"
    main_imu_verified = (not monitor_only and
                         LaunchConfiguration("main_imu_verified").perform(context) == "true")
    bias = config.get("gyro_bias")
    if bias is not None and (len(bias) != 3 or not all(math.isfinite(v) for v in bias)):
        raise ValueError("gyro_bias must contain three finite values")
    variance = config.get("gyro_variance")
    if variance is not None and (len(variance) != 3 or not all(math.isfinite(v) and v > 0 for v in variance)):
        raise ValueError("gyro_variance must contain three positive values in (rad/s)^2")
    profile = "wheel" if monitor_only else LaunchConfiguration("ekf_profile").perform(context)
    if profile not in ("gyro", "wheel", "baseline"):
        raise ValueError("ekf_profile must be gyro, wheel, or baseline")
    gains = {name: float(config.get(name, 0.0)) for name in ("speed_kp", "speed_ki")}
    if any(not math.isfinite(value) or value < 0 for value in gains.values()):
        raise ValueError("PI gains must be finite and nonnegative")

    model = LaunchConfiguration("model_urdf").perform(context)
    bundled = Path(get_package_share_directory("robot_bringup")) / "urdf/robot_udrf/robot_udrf.urdf"
    using_bundled = model == "auto" and bundled.is_file()
    if model == "auto":
        model = str(bundled) if using_bundled else ""
    wheel_joints = [LaunchConfiguration(key).perform(context)
                    for key in ("left_wheel_joint", "right_wheel_joint")] if model else []
    description = load_robot_model(Path(model).expanduser().resolve(), wheel_joints) if model else None
    if using_bundled:
        model_joints = {joint.get("name"): joint for joint in ET.fromstring(description).findall("joint")}
        left, right = (float(model_joints[name].find("origin").get("xyz").split()[1])
                       for name in wheel_joints)
        if not 0.1 < left - right < 0.4:
            raise ValueError("Invalid CAD wheel track")
        if wheels["track"] == 0:
            wheels["track"] = left - right
    caster_params = {}
    if using_bundled and {"caster_swivel_joint", "caster_joint"} <= model_joints.keys():
        pivot, offset = ([float(value) for value in model_joints[name].find("origin").get("xyz").split()]
                         for name in ("caster_swivel_joint", "caster_joint"))
        if abs(offset[0]) < 0.001:
            raise ValueError("CAD caster axle requires a longitudinal offset from its swivel")
        caster_params["caster_geometry"] = [*pivot[:2], *offset[:2], 0.020]
    view = LaunchConfiguration("rviz_view").perform(context)
    if view not in ("2d", "3d", "none"):
        raise ValueError("rviz_view must be 2d, 3d or none")

    dashboard = Node(package="robot_bringup", executable="app.py",
                     arguments=["--dashboard-only"], prefix=LaunchConfiguration("gui_python"),
                     parameters=[{"calibration_file": LaunchConfiguration("calibration"),
                                  "monitor_only": monitor_only,
                                  # rviz_view none: the dashboard owns one 2D RViz (odom/map).
                                  "manage_rviz": view == "none"}])
    # Closing the dashboard ends the whole session in both modes, so the bridge never keeps
    # the ESP32 (and, in control mode, motor authority) after the window is gone.
    actions = [RegisterEventHandler(OnProcessExit(
        target_action=dashboard, on_exit=[EmitEvent(event=Shutdown(reason="Dashboard closed"))]))]
    actions.extend([
        Node(package="robot_bringup", executable="usb_bridge",
             parameters=[wheels, gains, caster_params, {"port": LaunchConfiguration("esp_port"),
                                         "gyro_bias": [float(v) for v in (bias or [0, 0, 0])],
                                         "gyro_variance": [float(v) for v in (variance or [0.01] * 3)],
                                         "main_imu_verified": main_imu_verified,
                                         "monitor_only": monitor_only},
                         {"publish_wheel_joints": True, "left_model_joint": wheel_joints[0],
                          "right_model_joint": wheel_joints[1]} if model else {}]),
        Node(package="imu_filter_madgwick", executable="imu_filter_madgwick_node",
             parameters=[{"use_mag": False, "publish_tf": False, "world_frame": "enu",
                          "orientation_stddev": 0.17}]),
        # Display only: arrows and readout of the Robot MPU in RViz.
        Node(package="robot_bringup", executable="imu_markers"),
        dashboard,
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution(
                [FindPackageShare("robot_bringup"), "launch", "robot_lidar.launch.py"])),
            launch_arguments={"lidar_port": LaunchConfiguration("lidar_port")}.items(),
        ),
    ])
    speed_calibrated = all(wheels[key] > 0 for key in
                           ("left_diameter", "right_diameter", "left_counts", "right_counts"))
    odom_calibrated = speed_calibrated and wheels["track"] > 0
    poses = {"imu_link": config["imu_pose"], "laser_frame": config["lidar_pose"]}
    if description is not None:
        actions.append(Node(package="robot_state_publisher", executable="robot_state_publisher",
                            parameters=[{"robot_description": ParameterValue(description, value_type=str)}]))
        actions.append(Node(package="robot_bringup", executable="tf_markers",
                            parameters=[{"robot_description": ParameterValue(description, value_type=str)}]))
    for frame, pose in poses.items():
        if model:
            break
        if pose is None:
            continue
        if len(pose) != 6 or not all(math.isfinite(value) for value in pose):
            raise ValueError(f"Invalid pose for {frame}")
        args = []
        for name, value in zip(("x", "y", "z", "roll", "pitch", "yaw"), pose):
            args.extend((f"--{name}", str(value)))
        actions.append(Node(package="tf2_ros", executable="static_transform_publisher",
                            arguments=args + ["--frame-id", "base_link", "--child-frame-id", frame]))
    if speed_calibrated and not odom_calibrated:
        actions.append(LogInfo(
            msg="Track chưa đo: PI và quãng đường vẫn chạy; odometry/EKF tắt"))
    if odom_calibrated:
        imu_topic = {}
        if profile != "wheel" and (model or poses["imu_link"] is not None) and bias is not None and main_imu_verified:
            imu_topic["imu0"] = "/imu/data" if profile == "baseline" else "/imu/data_raw"
        elif profile != "wheel":
            actions.append(LogInfo(msg="EKF: encoder-only until main IMU identity, gyro bias and IMU TF are confirmed"))
        ekf_config = "ekf_baseline.yaml" if profile == "baseline" else "ekf.yaml"
        actions.append(Node(
            package="robot_localization", executable="ekf_node", name="ekf_filter_node",
            parameters=[PathJoinSubstitution([FindPackageShare("robot_bringup"), "config", ekf_config]),
                        imu_topic],
        ))
    viewer_args = {"scan_topic": "/scan", "fixed_frame": "laser_frame"}
    if model:
        # Monitoring must display body-relative scans even before wheel odometry is available.
        viewer_args["fixed_frame"] = "odom" if odom_calibrated and not monitor_only else "base_link"
        viewer_args["rviz_config"] = PathJoinSubstitution(
            [FindPackageShare("robot_bringup"), "config", f"robot_model_{view}.rviz"]
        )
    elif odom_calibrated and poses["laser_frame"] is not None:
        viewer_args["fixed_frame"] = "base_link" if monitor_only else "odom"
        viewer_args["rviz_config"] = PathJoinSubstitution(
            [FindPackageShare("robot_bringup"), "config", "robot.rviz"]
        )
    if view != "none":
        actions.append(IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution(
                [FindPackageShare("lidar_viewer"), "launch", "view_lidar.launch.py"])),
            launch_arguments=viewer_args.items(),
        ))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("monitor_only", default_value="false", choices=["false", "true"]),
        DeclareLaunchArgument("main_imu_verified", default_value="false", choices=["false", "true"]),
        DeclareLaunchArgument("gui_python", default_value="python3"),
        DeclareLaunchArgument("ekf_profile", default_value="gyro"),
        DeclareLaunchArgument("model_urdf", default_value="auto",
                              description="Bundled CAD model, custom URDF path, or empty to disable"),
        DeclareLaunchArgument("left_wheel_joint", default_value="left_wheel_joint"),
        DeclareLaunchArgument("right_wheel_joint", default_value="right_wheel_joint"),
        DeclareLaunchArgument("rviz_view", default_value="2d"),
        DeclareLaunchArgument("esp_port"),
        DeclareLaunchArgument("lidar_port"),
        DeclareLaunchArgument("calibration", default_value=PathJoinSubstitution(
            [FindPackageShare("robot_bringup"), "config", "robot.yaml"])),
        OpaqueFunction(function=nodes),
    ])
