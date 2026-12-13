from pathlib import Path
from xml.etree import ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def preview_nodes(context):
    share = Path(get_package_share_directory("robot_bringup"))
    view = LaunchConfiguration("rviz_view").perform(context)
    model = LaunchConfiguration("model").perform(context)
    if model == "cad":
        path = share / "urdf" / "robot_udrf" / "robot_udrf.urdf"
        if not path.is_file():
            raise FileNotFoundError(f"Chưa có URDF CAD tại {path}. Chạy bộ chuyển đổi STEP và build lại.")
        robot = ET.parse(path).getroot()
        for mesh in robot.iter("mesh"):
            resource = (path.parent / mesh.attrib["filename"]).resolve(strict=True)
            mesh.set("filename", resource.as_uri())
        # Preview the assembly at its CAD pose without encoder joint states.
        for joint in robot.findall("joint"):
            if joint.get("type") == "continuous":
                joint.set("type", "fixed")
                axis = joint.find("axis")
                if axis is not None:
                    joint.remove(axis)
        description = ET.tostring(robot, encoding="unicode")
    else:
        description = (share / "urdf" / "robot_preview.urdf").read_text()
    actions = [
        LogInfo(msg="Bản xem trước mô hình: không chạy ESP32/usb_bridge/Madgwick nên không có /imu. "
                    "Giám sát cảm biến: python3 app.py"),
        Node(package="robot_state_publisher", executable="robot_state_publisher",
             parameters=[{"robot_description": ParameterValue(description, value_type=str)}]),
        Node(package="robot_bringup", executable="tf_markers",
             parameters=[{"robot_description": ParameterValue(description, value_type=str)}]),
        Node(package="rviz2", executable="rviz2",
             arguments=["-d", str(share / "config" / f"robot_preview_{view}.rviz")]),
    ]

    lidar_port = LaunchConfiguration("lidar_port").perform(context)
    if lidar_port:
        actions.append(IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(share / "launch" / "robot_lidar.launch.py")),
            launch_arguments={"lidar_port": lidar_port}.items(),
        ))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("rviz_view", default_value="3d", choices=["2d", "3d"]),
        DeclareLaunchArgument("model", default_value="cad", choices=["cad", "schematic"]),
        DeclareLaunchArgument("lidar_port", default_value=""),
        OpaqueFunction(function=preview_nodes),
    ])
