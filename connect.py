import argparse
import json
import socket

from astrobee_package.client import robot_move

def parse_args():
    p = argparse.ArgumentParser(description="BitNet TCP 클라이언트 (서버 출력만 수신)")
    p.add_argument("--host", default="117.16.153.58")
    p.add_argument("--port", type=int, default=51233)
    return p.parse_args()

def recv_lines(sock: socket.socket):
    buf = b""
    while True:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            yield line.decode("utf-8", errors="replace")

def on_server_text(text: str):
    print("\n=== SERVER OUTPUT ===\n")

    out = json.loads(text)

    instruct = out["instruct"]
    params = out["params"]

    robot_name, room_name = params["robot"], params["dst"]

    if instruct == "move":
        print(f"Moving robot {robot_name} to room {room_name}...")
        robot_move(robot_name, room_name)


def main():
    args = parse_args()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        print(f"[client] connecting to {args.host}:{args.port} ...")
        s.connect((args.host, args.port))
        print("[client] connected. 서버에서 프롬프트 입력 시 출력 수신 대기")

        for line in recv_lines(s):
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                print(f"[client] invalid json line: {line}")
                continue

            t = obj.get("type")
            if t == "hello":
                print(f"[client] hello: {obj.get('msg')}")
            elif t == "result":
                on_server_text(obj.get("text", ""))
            elif t == "error":
                print(f"[client] server error: {obj.get('error')}")
            elif t == "bye":
                print("[client] server closed")
                break
            else:
                print(f"[client] unknown msg: {obj}")

if __name__ == "__main__":
    main()
