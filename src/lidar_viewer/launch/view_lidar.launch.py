from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    config = PathJoinSubstitution(
        [FindPackageShare("lidar_viewer"), "rviz", "lidar.rviz"]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "scan_topic",
                default_value="/scan",
                description="ROS topic publishing sensor_msgs/msg/LaserScan",
            ),
            DeclareLaunchArgument(
                "fixed_frame",
                default_value="laser",
                description="LaserScan header.frame_id or a TF-connected frame",
            ),
            DeclareLaunchArgument("rviz_config", default_value=config),
            Node(
                package="rviz2",
                executable="rviz2",
                arguments=["-d", LaunchConfiguration("rviz_config"), "-f", LaunchConfiguration("fixed_frame")],
                remappings=[("/scan", LaunchConfiguration("scan_topic"))],
                output="screen",
            ),
        ]
    )
