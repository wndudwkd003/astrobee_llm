import os
import json
import glob
import math
from typing import Callable, Optional, Any, List, Type, Dict, Tuple

ROOM_COORDS_DIR = "/src/astrobee/astrobee_package/coords"

def _parse_room_label_from_file(path: str, data: Dict[str, Any]) -> str:
    if isinstance(data.get("info_text"), str) and data["info_text"].strip():
        return data["info_text"].strip()
    base = os.path.basename(path)
    if base.startswith("Room_") and "_" in base:
        # 예: Room_F_AC_4_20250806_162120.json -> "Room F"
        parts = base.split("_", 2)
        if len(parts) >= 2 and len(parts[1]) == 1:
            return f"Room {parts[1].upper()}"
    name, _ = os.path.splitext(base)
    return name

def _load_room_points_from_dir(coords_dir: str) -> Dict[str, List[List[float]]]:
    mapping: Dict[str, List[List[float]]] = {}
    for path in glob.glob(os.path.join(coords_dir, "*.json")):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        label = _parse_room_label_from_file(path, data)
        pts = data.get("interior_points", [])
        # 좌표를 float로 강제 변환
        clean_pts: List[List[float]] = []
        for p in pts:
            if isinstance(p, (list, tuple)) and len(p) == 3:
                x = float(p[0]); y = float(p[1]); z = float(p[2])
                clean_pts.append([x, y, z])
        mapping[label] = clean_pts
    return mapping

def _squared_distance(p: Tuple[float, float, float], q: Tuple[float, float, float]) -> float:
    dx = p[0] - q[0]
    dy = p[1] - q[1]
    dz = p[2] - q[2]
    return dx*dx + dy*dy + dz*dz

def get_current_room(
    pose: Dict[str, float],
    coords_dir: str = ROOM_COORDS_DIR
) -> Optional[Dict[str, Any]]:

    x = float(pose["x"])
    y = float(pose["y"])
    z = float(pose["z"])
    cur = (x, y, z)

    room_points = _load_room_points_from_dir(coords_dir)

    best_room: Optional[str] = None
    best_pt: Optional[List[float]] = None
    best_d2: Optional[float] = None

    for room, pts in room_points.items():
        if isinstance(pts, list) and len(pts) > 0:
            for p in pts:
                if isinstance(p, list) and len(p) == 3:
                    d2 = _squared_distance(cur, (p[0], p[1], p[2]))
                    if best_d2 is None or d2 < best_d2:
                        best_d2 = d2
                        best_room = room
                        best_pt = [float(p[0]), float(p[1]), float(p[2])]

    if best_room is None or best_pt is None or best_d2 is None:
        return None

    return {
        "room": best_room.replace("Room ", ""),
        "nearest_point": best_pt,
        "distance": math.sqrt(best_d2)
    }
