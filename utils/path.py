import re
from typing import Callable, Optional, Any, List


# filename: route_waypoints.py
import os
import re
import json
import glob
from typing import Dict, List, Tuple, Optional
import numpy as np
import networkx as nx

# ─────────────────────────────────────────────
# 설정 (필요 시 경로만 바꾸면 됩니다)
# ─────────────────────────────────────────────
OUTPUTS_DIR = "/src/astrobee/astrobee_package/coords"
GRAPH_PATH = "/src/astrobee/astrobee_package/gml/room_graph.gml"
EDGE_JSON_PATH = "/src/astrobee/astrobee_package/gml/room_edges_detailed.json"

# ─────────────────────────────────────────────
# 유틸
# ─────────────────────────────────────────────
def _parse_room_label_from_file(fname: str, data: dict) -> str:
    if isinstance(data.get("info_text"), str) and data["info_text"].strip():
        return data["info_text"].strip()
    m = re.search(r"Room_([A-Za-z])", os.path.basename(fname))
    if m:
        return f"Room {m.group(1).upper()}"
    return os.path.splitext(os.path.basename(fname))[0]

def _initial_from_room_label(room_label: str) -> str:
    m = re.search(r"Room\s+([A-Za-z])", room_label, flags=re.IGNORECASE)
    if m:
        return m.group(1).upper()
    tail = re.findall(r"[A-Za-z]", room_label)
    return tail[-1].upper() if tail else room_label.strip()[:1].upper()

def _label_from_any(name: str, g_nodes) -> str:
    """'A' 또는 'Room A' 등 입력을 그래프 노드 라벨로 정규화."""
    name = str(name).strip()
    if name in g_nodes:
        return name
    m = re.search(r"([A-Za-z])$", name)
    initial = m.group(1).upper() if m else name.upper()
    cand = [n for n in g_nodes if _initial_from_room_label(n) == initial]
    if len(cand) == 1:
        return cand[0]
    elif len(cand) > 1:
        raise ValueError(f"이니셜 '{initial}'에 해당하는 방이 여러 개입니다: {cand}")
    else:
        raise ValueError(f"이니셜 '{initial}'에 해당하는 방 노드를 찾지 못했습니다. 노드들: {list(g_nodes)}")

def _load_room_points(outputs_dir: str) -> Dict[str, np.ndarray]:
    """outputs_2/*.json → { 'Room A': points(N,3), ... }"""
    mapping: Dict[str, np.ndarray] = {}
    for path in glob.glob(os.path.join(outputs_dir, "*.json")):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        label = _parse_room_label_from_file(path, data)
        pts = np.array(data.get("interior_points", []), dtype=float)
        mapping[label] = pts
    return mapping

def _load_edge_map(edge_json_path: str):
    """room_edges_detailed.json → frozenset({u,v}) → row dict"""
    with open(edge_json_path, "r", encoding="utf-8") as f:
        rows = json.load(f)
    edge_map = {}
    for r in rows:
        key = frozenset([r["room_u"], r["room_v"]])
        edge_map[key] = r
    return edge_map

def _nearest_point(points: np.ndarray, xyz: List[float]) -> List[float]:
    if points.size == 0:
        raise ValueError("현재 방의 interior_points가 비어 있습니다.")
    xyz = np.asarray(xyz, dtype=float)
    dists = np.linalg.norm(points - xyz[None, :], axis=1)
    idx = int(np.argmin(dists))
    return points[idx].tolist()

def _append_wp_unique(waypoints: List[List[float]], pt: List[float], atol: float = 1e-8):
    """연속 중복 방지. 마지막 점과 거의 같으면 추가하지 않음."""
    if not waypoints:
        waypoints.append([float(pt[0]), float(pt[1]), float(pt[2])])
        return
    prev = waypoints[-1]
    if not (np.allclose(prev[0], pt[0], atol=atol)
            and np.allclose(prev[1], pt[1], atol=atol)
            and np.allclose(prev[2], pt[2], atol=atol)):
        waypoints.append([float(pt[0]), float(pt[1]), float(pt[2])])

# ─────────────────────────────────────────────
# 직진(run) 압축 도우미
# ─────────────────────────────────────────────
def _is_axis_aligned_run(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, atol: float) -> bool:
    """
    축 정렬 직진(run) 판정:
    - x-run: x, z가 거의 일정이고 y만 변함
    - y-run: y, z가 거의 일정이고 x만 변함
    - z-run: x, y가 거의 일정이고 z만 변함
    """
    x0,y0,z0 = p0; x1,y1,z1 = p1; x2,y2,z2 = p2
    x_const = (abs(x0-x1) <= atol and abs(x1-x2) <= atol)
    y_const = (abs(y0-y1) <= atol and abs(y1-y2) <= atol)
    z_const = (abs(z0-z1) <= atol and abs(z1-z2) <= atol)
    return (x_const and z_const) or (y_const and z_const) or (x_const and y_const)

def _is_collinear(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, rel_tol: float) -> bool:
    """
    임의 직선(collinear) 판정: |v1 x v2| <= rel_tol * |v1| * |v2|
    """
    v1 = p1 - p0
    v2 = p2 - p1
    n1 = np.linalg.norm(v1)
    n2 = np.linalg.norm(v2)
    if n1 == 0.0 or n2 == 0.0:
        return True  # 동일점 포함 시 중간점 제거해도 무방
    cross_norm = np.linalg.norm(np.cross(v1, v2))
    return cross_norm <= rel_tol * (n1 * n2)

def filter_waypoints_straight_runs(
    waypoints: List[List[float]],
    enabled: bool = True,
    mode: str = "axis",          # "axis" or "collinear"
    axis_atol: float = 1e-6,     # 좌표 단위 허용오차
    collinear_rel_tol: float = 1e-6  # 무차원 상대 허용오차
) -> List[List[float]]:
    """
    직진 구간 압축:
      - mode="axis": 축 정렬(x/y/z 한 축으로만 진행)인 연속 구간의 중간점 제거
      - mode="collinear": 임의 방향이라도 일직선(collinear)이면 중간점 제거
    """
    if not enabled or len(waypoints) <= 2:
        return [list(map(float, p)) for p in waypoints]

    pts = np.asarray(waypoints, dtype=float)
    keep = [True] * len(pts)
    for i in range(1, len(pts)-1):
        p0, p1, p2 = pts[i-1], pts[i], pts[i+1]
        if mode == "axis":
            if _is_axis_aligned_run(p0, p1, p2, axis_atol):
                keep[i] = False
        elif mode == "collinear":
            if _is_collinear(p0, p1, p2, collinear_rel_tol):
                keep[i] = False
        else:
            raise ValueError(f"알 수 없는 mode: {mode} (axis|collinear)")

    return [pts[i].tolist() for i in range(len(pts)) if keep[i]]

# ─────────────────────────────────────────────
# 핵심 함수
# ─────────────────────────────────────────────
def compute_waypoints_from_current_to_dest(
    start_xyz: List[float],
    current_room: str,
    dest_room: str,
    graph_path: str = GRAPH_PATH,
    edge_rows_path: str = EDGE_JSON_PATH,
    outputs_dir: str = OUTPUTS_DIR,
    use_weighted_shortest: bool = True,
    # ▼ 직진(run) 압축 플래그 및 옵션
    simplify_runs: bool = False,
    simplify_mode: str = "axis",        # "axis" 또는 "collinear"
    simplify_axis_atol: float = 1e-6,
    simplify_collinear_rel_tol: float = 1e-6,
) -> List[List[float]]:
    """
    반환: 웨이포인트 리스트 [[x,y,z], ...]
      1) 현재 좌표에서 가장 가까운 '현재방'의 interior_point
      2) 방 경로 엣지마다 연결점(방↔방) 좌표들
      3) 목적지 방 interior_points의 '중간 인덱스' 좌표
      4) (옵션) 직진(run) 구간 압축 후 반환
    """
    # 0) 데이터 로드
    if not os.path.exists(graph_path):
        raise FileNotFoundError(f"그래프 파일을 찾을 수 없습니다: {graph_path}")
    if not os.path.exists(edge_rows_path):
        raise FileNotFoundError(f"엣지 좌표 파일을 찾을 수 없습니다: {edge_rows_path}")
    if not os.path.isdir(outputs_dir):
        raise FileNotFoundError(f"outputs 디렉터리를 찾을 수 없습니다: {outputs_dir}")

    G = nx.read_gml(graph_path)
    for u, v, d in G.edges(data=True):
        if "weight" in d:
            d["weight"] = float(d["weight"])

    room_points = _load_room_points(outputs_dir)
    edge_map = _load_edge_map(edge_rows_path)

    # 1) 라벨 정규화
    s_label = _label_from_any(current_room, G.nodes)
    g_label = _label_from_any(dest_room, G.nodes)

    # 2) 최단경로
    if use_weighted_shortest:
        rooms_path = nx.shortest_path(G, s_label, g_label, weight="weight")
    else:
        rooms_path = nx.shortest_path(G, s_label, g_label)

    # 3) 시작 웨이포인트 (현재 좌표와 가장 가까운 현재방 점)
    if s_label not in room_points:
        raise KeyError(f"현재방 '{s_label}'의 interior_points를 outputs에서 찾지 못했습니다.")
    start_wp = _nearest_point(room_points[s_label], start_xyz)

    waypoints: List[List[float]] = []
    _append_wp_unique(waypoints, start_wp)

    # 4) 경로 엣지 연결점 추가
    for u, v in zip(rooms_path, rooms_path[1:]):
        key = frozenset([u, v])
        if key not in edge_map:
            raise KeyError(f"엣지 좌표 정보가 없습니다: {u} - {v} (room_edges_detailed.json 재생성 필요)")
        row = edge_map[key]

        if u == row["room_u"] and v == row["room_v"]:
            p_from = [row["u_x"], row["u_y"], row["u_z"]]
            p_to   = [row["v_x"], row["v_y"], row["v_z"]]
        elif u == row["room_v"] and v == row["room_u"]:
            p_from = [row["v_x"], row["v_y"], row["v_z"]]
            p_to   = [row["u_x"], row["u_y"], row["u_z"]]
        else:
            p_from = [row["u_x"], row["u_y"], row["u_z"]]
            p_to   = [row["v_x"], row["v_y"], row["v_z"]]

        _append_wp_unique(waypoints, p_from)
        _append_wp_unique(waypoints, p_to)

    # 5) 목적지 방의 '중간 인덱스' 좌표
    if g_label not in room_points:
        raise KeyError(f"목적지 방 '{g_label}'의 interior_points를 outputs에서 찾지 못했습니다.")
    pts_dest = room_points[g_label]
    if pts_dest.size > 0:
        mid_idx = len(pts_dest) // 2
        dest_mid = pts_dest[mid_idx].tolist()
        _append_wp_unique(waypoints, dest_mid)

    # 6) (옵션) 직진(run) 압축
    if simplify_runs:
        waypoints = filter_waypoints_straight_runs(
            waypoints,
            enabled=True,
            mode=simplify_mode,
            axis_atol=simplify_axis_atol,
            collinear_rel_tol=simplify_collinear_rel_tol,
        )

    return waypoints

# ─────────────────────────────────────────────
# 사용 예시
# ─────────────────────────────────────────────
# if __name__ == "__main__":
#     """

#     x: 1.69259
# y: -0.0326855
# z: 4.9114

#     """
#     # 입력 예시
#     start_xyz = [1.69259, -0.0326855, 4.9114]
#     current_room = "D"      # 또는 "Room A"
#     dest_room = "A"         # 또는 "Room F"

#     # 1) 축 정렬 직진(run)만 압축
#     wps_axis = compute_waypoints_from_current_to_dest(
#         start_xyz, current_room, dest_room,
#         graph_path=GRAPH_PATH,
#         edge_rows_path=EDGE_JSON_PATH,
#         outputs_dir=OUTPUTS_DIR,
#         simplify_runs=True,
#         simplify_mode="axis",            # 축 정렬 직진만 압축
#         simplify_axis_atol=1e-6,
#     )
#     print(f"[axis] 웨이포인트 {len(wps_axis)}개")
#     for i, p in enumerate(wps_axis):
#         print(f"  WP[{i}]: {p}")

#     # 2) 임의 방향 직선(collinear)까지 압축
#     wps_coll = compute_waypoints_from_current_to_dest(
#         start_xyz, current_room, dest_room,
#         simplify_runs=True,
#         simplify_mode="collinear",       # 어떤 방향이든 일직선이면 압축
#         simplify_collinear_rel_tol=1e-6,
#     )
#     print(f"[collinear] 웨이포인트 {len(wps_coll)}개")
#     for i, p in enumerate(wps_coll):
#         print(f"  WP[{i}]: {p}")




def get_paths(pose: Dict[str, Dict[str, float]], start_room_name: str, dest_room_name: str):
    pose = [pose["x"], pose["y"], pose["z"]]
    start_room_name = start_room_name["room"]

    # 2) 임의 방향 직선(collinear)까지 압축
    wps_coll = compute_waypoints_from_current_to_dest(
        pose, start_room_name, dest_room_name,
        simplify_runs=True,
        simplify_mode="collinear",       # 어떤 방향이든 일직선이면 압축
        simplify_collinear_rel_tol=1e-6,
    )
    # print(f"[collinear] 웨이포인트 {len(wps_coll)}개")
    # for i, p in enumerate(wps_coll):
    #     print(f"  WP[{i}]: {p}")

    return wps_coll
