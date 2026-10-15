#!/usr/bin/env python3
"""Start Django and Vite, verify readiness, and clean up both services."""


import errno
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
VITE_ENTRY = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"

HOST = "127.0.0.1"
BACKEND_PORT = 8000
FRONTEND_PORT = 5173
STARTUP_TIMEOUT_SECONDS = 30

# Local readiness requests should not go through a system HTTP proxy.
HTTP = build_opener(ProxyHandler({}))


def port_is_unavailable(port):
    """Return True if the address is occupied; raise for other bind errors."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name == "nt":
            probe.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_EXCLUSIVEADDRUSE,
                1,
            )

        try:
            probe.bind((HOST, port))
        except OSError as exc:
            error_code = getattr(exc, "winerror", None) or exc.errno

            # Windows: WSAEADDRINUSE; Unix: EADDRINUSE.
            if error_code == 10048 or exc.errno == errno.EADDRINUSE:
                return True

            raise OSError(
                f"Cannot bind to {HOST}:{port}: {exc}"
            ) from exc

    return False


def service_is_ready(url, *, backend=False):
    """Verify an HTTP response, including Django's database health."""
    try:
        accept = "application/json" if backend else "text/html"
        request = Request(url, headers={"Accept": accept})
        with HTTP.open(request, timeout=1) as response:
            if response.status != 200:
                return False

            if backend:
                data = json.loads(response.read(65536))
                return (
                    isinstance(data, dict)
                    and data.get("status") == "ok"
                    and data.get("database") == "connected"
                )

            return True

    except (URLError, OSError, ValueError):
        return False


def stop_processes(processes):
    """Stop only the services started by this launcher."""
    for _, process in reversed(processes):
        if os.name == "nt":
            if process.poll() is None:
                try:
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=10,
                    )
                except subprocess.TimeoutExpired:
                    print(
                        f"Timed out stopping process tree {process.pid}; "
                        "attempting to stop its main process.",
                        file=sys.stderr,
                    )
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

    for _, process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                process.kill()
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            process.wait(timeout=5)


def main():
    if not (BACKEND_DIR / "manage.py").is_file():
        print("Missing backend/manage.py.", file=sys.stderr)
        return 1

    node = shutil.which("node")
    if node is None:
        print(
            "Node.js was not found. Install Node.js and reopen the terminal.",
            file=sys.stderr,
        )
        return 1

    if not VITE_ENTRY.is_file():
        print(
            "Frontend dependencies are missing. Run npm ci in frontend.",
            file=sys.stderr,
        )
        return 1

    for port in (BACKEND_PORT, FRONTEND_PORT):
        try:
            occupied = port_is_unavailable(port)
        except OSError as exc:
            print(
                f"Could not check port {port}: {exc}",
                file=sys.stderr,
            )
            return 1

        if occupied:
            print(
                f"Port {port} is already in use. "
                "Stop its existing service before running this launcher.",
                file=sys.stderr,
            )
            return 1

    processes = []
    stop_requested = False
    previous_handlers = {}

    migrations = subprocess.run(
        [sys.executable, "manage.py", "migrate", "--noinput"],
        cwd=BACKEND_DIR,
        check=False,
    )

    if migrations.returncode != 0:
        print(
            "Database migrations failed; development services were not started.",
            file=sys.stderr,
        )
        return migrations.returncode

    def request_stop(_signum, _frame):
        nonlocal stop_requested
        stop_requested = True

    watched_signals = [signal.SIGINT, signal.SIGTERM]
    if os.name == "nt":
        watched_signals.append(signal.SIGBREAK)

    for signum in watched_signals:
        previous_handlers[signum] = signal.signal(signum, request_stop)

    process_options = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )

    backend_url = f"http://{HOST}:{BACKEND_PORT}/api/health/"
    frontend_url = f"http://{HOST}:{FRONTEND_PORT}/"

    try:
        backend = subprocess.Popen(
            [
                sys.executable,
                "manage.py",
                "runserver",
                f"{HOST}:{BACKEND_PORT}",
                "--noreload",
            ],
            cwd=BACKEND_DIR,
            **process_options,
        )
        processes.append(("Django", backend))

        if stop_requested:
            return 0

        frontend = subprocess.Popen(
            [
                node,
                str(VITE_ENTRY),
                "--host",
                HOST,
                "--port",
                str(FRONTEND_PORT),
                "--strictPort",
            ],
            cwd=FRONTEND_DIR,
            **process_options,
        )
        processes.append(("Vite", frontend))

        print("Waiting for Django and Vite to become ready...", flush=True)
        print("Press Ctrl+C to stop both services.", flush=True)

        deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
        ready = {"Django": False, "Vite": False}

        while not stop_requested:
            for name, process in processes:
                exit_code = process.poll()

                if stop_requested:
                    return 0

                if exit_code is not None:
                    print(
                        f"{name} exited with code {exit_code}; "
                        "stopping both services.",
                        file=sys.stderr,
                    )
                    return 1

            if not ready["Django"]:
                ready["Django"] = service_is_ready(
                    backend_url,
                    backend=True,
                )

            if not stop_requested and not ready["Vite"]:
                ready["Vite"] = service_is_ready(frontend_url)

            if all(ready.values()):
                break

            if time.monotonic() >= deadline:
                pending = ", ".join(
                    name for name, is_ready in ready.items() if not is_ready
                )
                print(
                    f"Startup timed out waiting for: {pending}. "
                    "Check the service errors above.",
                    file=sys.stderr,
                )
                return 1

            time.sleep(0.2)

        if stop_requested:
            return 0

        print(f"Django ready: {backend_url}", flush=True)
        print(f"Frontend ready: {frontend_url}", flush=True)
        print(
            "Restart this launcher after changing backend Python code.",
            flush=True,
        )

        while not stop_requested:
            for name, process in processes:
                exit_code = process.poll()

                if stop_requested:
                    return 0

                if exit_code is not None:
                    print(
                        f"{name} exited with code {exit_code}; "
                        "stopping both services.",
                        file=sys.stderr,
                    )
                    return 1
            time.sleep(0.2)

        return 0

    except OSError as exc:
        print(f"Could not run development services: {exc}", file=sys.stderr)
        return 1

    finally:
        try:
            stop_processes(processes)
        finally:
            for signum, previous_handler in previous_handlers.items():
                signal.signal(signum, previous_handler)


if __name__ == "__main__":
    raise SystemExit(main())
