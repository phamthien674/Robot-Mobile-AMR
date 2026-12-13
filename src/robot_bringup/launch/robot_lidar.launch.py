from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    # The mounted X2 scan zero points opposite the CAD laser frame's +X.
    scan_frame = "laser_scan_frame"
    return LaunchDescription([
        DeclareLaunchArgument("lidar_port"),
        Node(
            package="tf2_ros",
            executable="static_transform_publisher",
            name="lidar_scan_transform",
            arguments=["--qx", "0", "--qy", "0", "--qz", "1", "--qw", "0",
                       "--frame-id", "laser_frame", "--child-frame-id", scan_frame],
        ),
        Node(
            package="hclidar_driver_ros2",
            executable="hclidar_driver_ros2_node",
            parameters=[{"port": ParameterValue(LaunchConfiguration("lidar_port"), value_type=str),
                         "baudrate": 115200, "lidar_model": "X2M", "frame_id": scan_frame}],
        ),
    ])
