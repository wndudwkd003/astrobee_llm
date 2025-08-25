import subprocess
import re
from typing import Callable, Optional, Any, List

def run_command(
    command: str,
    return_output: bool = True,
    parser: Optional[Callable[[str], Any]] = None,
) -> Optional[Any]:
    print(f"[CMD] {command}")  # 실행 명령 로그

    result = subprocess.run(
        ["bash", "-c", command],
        capture_output=True,
        text=True
    )

    # stdout, stderr 모두 로그 출력
    if result.stdout:
        print("[STDOUT]")
        print(result.stdout.strip())
    if result.stderr:
        print("[STDERR]")
        print(result.stderr.strip())

    output = result.stdout.strip()

    if not return_output:
        return None
    if parser is not None:
        return parser(output)
    return output



def get_ros_cmd(cmd: str):
    return f"source /opt/ros/noetic/setup.bash && source devel/setup.bash && {cmd}"
