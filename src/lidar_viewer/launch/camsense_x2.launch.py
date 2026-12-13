from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    frame_id = "laser_frame"
    viewer_launch = PathJoinSubstitution(
        [FindPackageShare("lidar_viewer"), "launch", "view_lidar.launch.py"]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "port",
                default_value="/dev/ttyUSB0",
                description="Serial device for the Camsense LiDAR",
            ),
            DeclareLaunchArgument(
                "baudrate",
                default_value="115200",
                description="Serial baud rate",
            ),
            DeclareLaunchArgument(
                "lidar_model",
                default_value="X2M",
                description="Model identifier accepted by the Camsense SDK",
            ),
            Node(
                package="hclidar_driver_ros2",
                executable="hclidar_driver_ros2_node",
                parameters=[
                    {
                        "port": ParameterValue(LaunchConfiguration("port"), value_type=str),
                        "baudrate": ParameterValue(
                            LaunchConfiguration("baudrate"), value_type=int
                        ),
                        "lidar_model": ParameterValue(
                            LaunchConfiguration("lidar_model"), value_type=str
                        ),
                        "frame_id": frame_id,
                    }
                ],
                output="both",
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(viewer_launch),
                launch_arguments={
                    "scan_topic": "/scan",
                    "fixed_frame": frame_id,
                }.items(),
            ),
        ]
    )
