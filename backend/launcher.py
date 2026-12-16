"""一个前台监护进程，只关闭本次启动的子进程。"""

import json
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.request import urlopen

from core import data
from migrate import migrate

backend = Path(__file__).resolve().parent
site = "http://127.0.0.1:18763"
signal = data / "stop"


def healthy():
    try:
        with urlopen("http://127.0.0.1:8000/api/v1/health", timeout=1) as r:
            return json.load(r).get("service") == "shiguang"
    except (OSError, ValueError):
        return False


def run():
    if "stop" in sys.argv:
        signal.touch()
        return
    if healthy():
        if not os.getenv("SHIGUANG_TEST"):
            webbrowser.open(site)
        return
    for port in [8000, 18763]:
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                sys.exit(f"端口 {port} 被占用")
    signal.unlink(missing_ok=True)
    migrate()
    children = []
    try:
        for args in [
            ["-m", "uvicorn", "main:app", "--no-access-log"],
            ["worker.py"],
            [
                "-m",
                "http.server",
                "18763",
                "--bind",
                "127.0.0.1",
                "--directory",
                str(backend.parent / "frontend" / "dist"),
            ],
        ]:
            children.append(subprocess.Popen([sys.executable, *args], cwd=backend))
        for _ in range(30):
            if healthy():
                break
            time.sleep(0.3)
        else:
            sys.exit("本地服务启动失败")
        print("拾光已启动", site, flush=True)
        if not os.getenv("SHIGUANG_TEST"):
            webbrowser.open(site)
        while not signal.exists():
            if any(p.poll() is not None for p in children):
                sys.exit("服务意外退出，请重新启动")
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in children:
            if p.poll() is None:
                p.terminate()
            p.wait()
        signal.unlink(missing_ok=True)


if __name__ == "__main__":
    run()
