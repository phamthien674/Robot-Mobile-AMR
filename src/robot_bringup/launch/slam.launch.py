"""SLAM Toolbox mapping with the project's slam.yaml. Run alongside app.py / robot.launch.py.

Mapping never commands the motors; in monitoring mode push the robot by hand.
"""
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, LogInfo
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
        LogInfo(msg="SLAM Toolbox: đẩy xe bằng tay để lập bản đồ; lưu bằng nút 'Lưu bản đồ' hoặc "
                    "ros2 run nav2_map_server map_saver_cli -f ~/maps/<ten>"),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution(
                [FindPackageShare("slam_toolbox"), "launch", "online_async_launch.py"])),
            launch_arguments={
                "slam_params_file": PathJoinSubstitution(
                    [FindPackageShare("robot_bringup"), "config", "slam.yaml"]),
                "use_sim_time": "false",
            }.items(),
        ),
    ])
