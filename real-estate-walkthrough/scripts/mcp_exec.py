"""Send Python to the running Blender through the MCP add-on socket (same channel as execute_blender_code)."""
import json
import socket
import sys


def run(code, host="127.0.0.1", port=9876, timeout=600):
    s = socket.create_connection((host, port), timeout=timeout)
    s.sendall(json.dumps({"type": "execute_code", "params": {"code": code}}).encode())
    buf = b""
    while True:
        chunk = s.recv(1 << 16)
        if not chunk:
            break
        buf += chunk
        try:
            return json.loads(buf)
        except ValueError:
            continue
    return json.loads(buf)


if __name__ == "__main__":
    print(json.dumps(run(open(sys.argv[1]).read() if len(sys.argv) > 1 else sys.stdin.read()), indent=1)[:4000])
