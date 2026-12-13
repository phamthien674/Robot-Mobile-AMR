#!/usr/bin/env bash
# Lái xe bằng bàn phím qua SSH. Phiên điều khiển (robot.launch.py monitor_only:=false) phải đang chạy.
#   ssh -p 2222 <user>@<IP máy Windows>   rồi   ~/DoAn_Robot/tools/teleop_ssh.sh
set -e
source /opt/ros/humble/setup.bash
source "$HOME/DoAn_Robot/install/local_setup.bash"
source "$HOME/.cache/doan_robot/monitor/install/local_setup.bash"
exec python3 "$HOME/DoAn_Robot/tools/teleop_keys.py"
