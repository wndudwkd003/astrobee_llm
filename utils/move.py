from typing import List

from astrobee_package.core.ccp import get_ros_cmd, run_command

# rosrun executive teleop_tool -move -pos "dx dy dz" -ns {robot_name}

def robot_move_to_path(path: List[float], robot_name: str):
    x, y, z = path

    run_command(
        get_ros_cmd(f'rosrun executive teleop_tool -move -pos "{x} {y} {z}" -ns {robot_name}'),
        return_output=False
    )





