from astrobee_package.core.ccp import get_ros_cmd, run_command
from astrobee_package.utils.move import robot_move_to_path
from astrobee_package.utils.path import get_paths
from astrobee_package.utils.pose import check_dock, undock, get_robot_pose
from astrobee_package.utils.room import get_current_room



def init_robot(robot_name: str):
    run_command(
        get_ros_cmd(f"rosrun executive teleop_tool -set_face_forward 'off' -ns {robot_name}"),
        return_output=False
    )


def robot_move(robot_name: str, dest_room_name: str):
    print(f"dest_room_name: {dest_room_name}")

    robot_name = robot_name.lower()
    print(f"robot_name: {robot_name}")

    # set face forward
    init_robot(robot_name)

    # dock check
    is_docked = check_dock(robot_name)
    print(f"is_docked: {is_docked}")
    if is_docked:
        undock(robot_name)

    # current pose
    pose = get_robot_pose(robot_name)
    print(f"pose: {pose}")

    # current room
    start_room_name = get_current_room(pose)
    print(f"start_room_name: {start_room_name}")

    # path
    paths = get_paths(pose, start_room_name, dest_room_name)
    print(f"paths: {paths}")

    # move
    for path in paths:
        print(f"path: {path}")
        robot_move_to_path(path, robot_name)


