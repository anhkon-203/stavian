import os
import sys

# Load .env manually to populate environment variables early for HuggingFace Hub
try:
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ[key.strip()] = val.strip()
except Exception:
    pass

import torch  # Must be imported first to prevent c10.dll loading issues on Windows
import subprocess
import uvicorn

def kill_port(port: int):
    """Kill tất cả process đang chiếm port chỉ định (trừ process hiện tại)."""
    current_pid = os.getpid()
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True, shell=True
        )
        for line in result.stdout.splitlines():
            if f":{port} " in line and "LISTENING" in line:
                parts = line.strip().split()
                pid = int(parts[-1])
                if pid != current_pid:
                    subprocess.run(["taskkill", "/F", "/PID", str(pid)],
                                   capture_output=True, shell=True)
                    print(f"[run.py] Killed stale process PID {pid} on port {port}")
    except Exception as e:
        print(f"[run.py] Warning: could not clean port {port}: {e}")

if __name__ == "__main__":
    kill_port(8000)
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
