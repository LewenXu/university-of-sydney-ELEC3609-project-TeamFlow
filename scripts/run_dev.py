#!/usr/bin/env python3
"""Start the Django API and Vite client together for local development."""

import os
import signal
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    processes = [
        subprocess.Popen([sys.executable, "manage.py", "runserver"], cwd=ROOT / "backend" / "backend"),
        subprocess.Popen(["npm", "run", "dev"], cwd=ROOT / "frontend", shell=os.name == "nt"),
    ]

    def stop(*_):
        for process in processes:
            if process.poll() is None:
                process.terminate()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    try:
        return max(process.wait() for process in processes)
    finally:
        stop()


if __name__ == "__main__":
    raise SystemExit(main())
