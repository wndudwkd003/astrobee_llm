
import re

from astrobee_package.core.ccp import run_command, get_ros_cmd


def parse_pose(output: str):
    pose_pattern = re.compile(r"x:\s*([\-\d\.e]+)\s*y:\s*([\-\d\.e]+)\s*z:\s*([\-\d\.e]+)", re.MULTILINE)
    rot_pattern = re.compile(r"x:\s*([\-\d\.e]+)\s*y:\s*([\-\d\.e]+)\s*z:\s*([\-\d\.e]+)\s*w:\s*([\-\d\.e]+)", re.MULTILINE)

    pose_match = pose_pattern.search(output)
    rot_match = rot_pattern.search(output)

    if pose_match and rot_match:
        return {
            "position": {
                "x": float(pose_match.group(1)),
                "y": float(pose_match.group(2)),
                "z": float(pose_match.group(3)),
            },
            "rotation": {
                "x": float(rot_match.group(1)),
                "y": float(rot_match.group(2)),
                "z": float(rot_match.group(3)),
                "w": float(rot_match.group(4)),
            }
        }
    return None




def get_robot_pose(robot_name: str):
    pose = run_command(
        get_ros_cmd(f"rosrun executive teleop_tool -get_pose -ns {robot_name}"),
        return_output=True,
        parser=parse_pose
    )
    pose = pose["position"]
    return pose


def parse_state(output: str):
    operating_pattern = re.compile(r"Operating State:\s*(\w+)")
    mobility_pattern = re.compile(r"Mobility State:\s*(\w+)")

    operating_match = operating_pattern.search(output)
    mobility_match = mobility_pattern.search(output)

    if operating_match and mobility_match:
        return {
            "operating_state": operating_match.group(1),
            "mobility_state": mobility_match.group(1),
        }
    return None


def check_dock(robot_name: str):
    state = run_command(
        get_ros_cmd(f"rosrun executive teleop_tool -get_state -ns {robot_name}"),
        return_output=True,
        parser=parse_state
    )
    return state["mobility_state"] == "Docked"


def undock(robot_name: str):
    run_command(
        get_ros_cmd(f"rosrun executive teleop_tool -undock -ns {robot_name}"),
        return_output=False
    )
