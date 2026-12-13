"""Load the actual PyQt6 dashboard offscreen with mocked ROS endpoints."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import json
import sys
import time

from PyQt6.QtWidgets import QApplication
from std_msgs.msg import String

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "gui"))
from qt_robot_panel import Panel

app = QApplication([])
node = Mock()
publishers = {}


def publisher(_message, topic, _qos):
    publishers[topic] = Mock()
    return publishers[topic]


node.create_publisher.side_effect = publisher
node.declare_parameter.side_effect = lambda _name, default: SimpleNamespace(value=default)
with patch("map_panel.TransformListener"):
    panel = Panel(app, node)
    panel.timer.stop()
    panel.safety_update(String(data=json.dumps(
        dict(connected=True, session=22, state="DISARMED", reason="BOOT", mode=None))))
    assert not panel.manual_ready(time.monotonic())
    panel.send("arm_manual")
    assert publishers["/robot/command"].publish.call_args.args[0].data.startswith("arm_manual:22:")
    assert not panel.manual_ready(time.monotonic())
    panel.sample = {"speed_mode": True}
    panel.last_sample = time.monotonic()
    panel.safety_update(String(data=json.dumps(
        dict(connected=True, session=22, state="ARMED", reason="NONE", mode="manual"))))
    assert panel.manual_ready(time.monotonic()) and not panel.navigation_ready()
    with patch.object(panel.navigation, "stop_all"):
        panel.emergency_stop()
    assert publishers["/robot/emergency_stop"].publish.call_args.args[0].data is True
    panel.safety_update(String(data=json.dumps(
        dict(connected=True, session=22, state="ESTOP", reason="ESTOP", mode=None))))
    assert not panel.manual_ready(time.monotonic())
    panel.close()
    panel.navigation.temp.cleanup()
print("PASS PyQt6 offscreen: construction, ARM acknowledgement, ownership, ESTOP action")
