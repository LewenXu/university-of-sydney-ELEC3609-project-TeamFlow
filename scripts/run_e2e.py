#!/usr/bin/env python3
"""Run Chromium/Firefox flows against a disposable, migrated demo database."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend" / "backend"
FRONTEND = ROOT / "frontend"


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def wait_ready(url, process, log_path):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Test service stopped: {log_path.read_text(encoding='utf-8', errors='replace')}")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, OSError):
            time.sleep(0.2)
    raise RuntimeError(f"Test service did not become ready: {url}; see {log_path}")


def stop(process):
    if process.poll() is None:
        if os.name == "nt":
            # The Windows venv launcher and Vite may own child processes. Kill
            # only the tree rooted at the Popen PID we created, before killing
            # its parent can leave inherited log handles in orphaned children.
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW, timeout=15,
            )
        else:
            process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def cleanup(temporary):
    # Windows can release an inherited file handle just after taskkill exits.
    # Retry removal of this exact TemporaryDirectory, never a computed parent.
    target = Path(temporary.name).resolve()
    if target.parent != Path(tempfile.gettempdir()).resolve() or not target.name.startswith("teamflow-e2e-"):
        raise RuntimeError(f"Unexpected browser-test temporary directory: {target}")
    for attempt in range(10):
        try:
            temporary.cleanup()
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.2)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    node = shutil.which("node")
    vite = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
    playwright = FRONTEND / "node_modules" / "@playwright" / "test" / "cli.js"
    if not node or not vite.is_file() or not playwright.is_file():
        raise RuntimeError("Install frontend dependencies with npm ci and Playwright Chromium/Firefox first.")
    api_port, client_port = free_port(), free_port()
    while client_port == api_port:
        client_port = free_port()
    api_url, client_url = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{client_port}"
    hidden = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    temporary = tempfile.TemporaryDirectory(prefix="teamflow-e2e-")
    try:
        temp = Path(temporary.name)
        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "backend.e2e_settings",
            "TEAMFLOW_E2E_RUN": "1",
            "TEAMFLOW_ENV": "development",
            "DJANGO_DEBUG": "true",
            "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost,testserver",
            "TEAMFLOW_SECURE_COOKIES": "false",
            "TEAMFLOW_SSL_REDIRECT": "false",
            "TEAMFLOW_HSTS_SECONDS": "0",
            "TEAMFLOW_DB_PATH": str(temp / "e2e.sqlite3"),
            "TEAMFLOW_CACHE_DIR": str(temp / "cache"),
            "FRONTEND_ORIGINS": client_url,
            "TEAMFLOW_API_URL": api_url,
            "TEAMFLOW_BASE_URL": client_url,
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
        }
        env.pop("FORCE_COLOR", None)
        env.pop("NO_COLOR", None)
        print("Preparing isolated browser-test database (application data is untouched).", flush=True)
        for command in (("migrate", "--noinput", "--verbosity", "0"), ("seed_demo", "--reset-passwords", "--verbosity", "0")):
            prepared = subprocess.run(
                [sys.executable, "manage.py", *command], cwd=BACKEND, env=env,
                capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=hidden,
            )
            if prepared.stdout:
                print(prepared.stdout, end="", flush=True)
            if prepared.returncode:
                raise RuntimeError(prepared.stderr or "Browser-test database preparation failed.")
        with (temp / "django.log").open("w", encoding="utf-8") as api_log, (temp / "vite.log").open("w", encoding="utf-8") as vite_log:
            processes = []
            try:
                api = subprocess.Popen([sys.executable, "manage.py", "runserver", f"127.0.0.1:{api_port}", "--noreload"], cwd=BACKEND, env=env, stdout=api_log, stderr=subprocess.STDOUT, creationflags=hidden)
                processes.append(api)
                client = subprocess.Popen([node, str(vite), "--host", "127.0.0.1", "--port", str(client_port), "--strictPort"], cwd=FRONTEND, env=env, stdout=vite_log, stderr=subprocess.STDOUT, creationflags=hidden)
                processes.append(client)
                print(f"Isolated services: Django PID {api.pid} at {api_url}; Vite PID {client.pid} at {client_url}", flush=True)
                wait_ready(api_url + "/api/health/", api, temp / "django.log")
                wait_ready(client_url, client, temp / "vite.log")
                print("Running Playwright with one worker against the isolated services.", flush=True)
                result = subprocess.Popen(
                    [node, str(playwright), "test", "--workers=1", *sys.argv[1:]],
                    cwd=FRONTEND, env=env, creationflags=hidden,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", bufsize=1,
                )
                processes.append(result)
                for line in result.stdout:
                    print(line, end="", flush=True)
                code = result.wait()
                if code:
                    for log_path in (temp / "django.log", temp / "vite.log"):
                        print(f"{log_path.name} (tail):\n{log_path.read_text(encoding='utf-8', errors='replace')[-5000:]}", flush=True)
                return code
            finally:
                cleanup_errors = []
                for process in reversed(processes):
                    try:
                        stop(process)
                    except Exception as exc:
                        cleanup_errors.append(f"PID {process.pid}: {exc}")
                    finally:
                        if process.stdout:
                            process.stdout.close()
                if cleanup_errors:
                    raise RuntimeError("Browser-test cleanup failed: " + "; ".join(cleanup_errors))
                print("Stopped the spawned browser-test services.", flush=True)
    finally:
        cleanup(temporary)


if __name__ == "__main__":
    raise SystemExit(main())
