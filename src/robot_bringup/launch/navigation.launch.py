"""AMCL localization + Nav2 on a saved map, with parameters derived from robot.yaml.

Run alongside app.py / robot.launch.py. This launch never grants the motion lease
(/robot/navigation_enabled); while Checkpoint B is NO-GO the bridge also refuses
motor commands, so Nav2 only plans and shows paths.
"""
import sys
import tempfile
from pathlib import Path

import yaml
from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def nav2_parameters(calibration):
    """Nav2 defaults adapted to the robot footprint and frames by gui/nav_config.parameters()."""
    sys.path.insert(0, str(Path(get_package_prefix("robot_bringup")) / "lib" / "robot_bringup"))
    from nav_config import parameters
    defaults = Path(get_package_share_directory("nav2_bringup")) / "params" / "nav2_params.yaml"
    config, _, _ = parameters(yaml.safe_load(defaults.read_text()),
                              yaml.safe_load(Path(calibration).read_text()))
    return config


def actions(context):
    map_file = Path(LaunchConfiguration("map").perform(context)).expanduser()
    if not map_file.is_file():
        raise ValueError(f"Không thấy bản đồ {map_file}; chỉ định map:=~/maps/<ten>.yaml")
    config = nav2_parameters(LaunchConfiguration("calibration").perform(context))
    params = Path(tempfile.mkdtemp(prefix="doan-nav-")) / "nav2.yaml"
    params.write_text(yaml.safe_dump(config))
    bringup = Path(get_package_share_directory("nav2_bringup")) / "launch"
    common = {"params_file": str(params), "use_sim_time": "false", "use_composition": "False"}
    return [
        LogInfo(msg=f"Nav2 dùng bản đồ {map_file} và tham số {params}"),
        LogInfo(msg="Nav2 chỉ lập đường đi; bridge khóa chuyển động (Checkpoint B NO-GO)."),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(str(bringup / "localization_launch.py")),
                                 launch_arguments={**common, "map": str(map_file)}.items()),
        # Single /cmd_vel publisher (behavior_server remapped to cmd_vel_nav).
        IncludeLaunchDescription(PythonLaunchDescriptionSource(
            str(Path(__file__).resolve().parent / "single_cmd_vel_navigation_launch.py")),
                                 launch_arguments=common.items()),
    ]


def generate_launch_description():
    share = Path(get_package_share_directory("robot_bringup"))
    return LaunchDescription([
        DeclareLaunchArgument("map", description="Bản đồ đã lưu, ví dụ ~/maps/phong.yaml"),
        DeclareLaunchArgument("calibration", default_value=str(share / "config" / "robot.yaml")),
        OpaqueFunction(function=actions),
    ])
