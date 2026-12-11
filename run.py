"""Bootstrap and run the Green Vision AI API and Vite frontend locally."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
REQUIREMENTS = BACKEND / "requirements.txt"


def run_checked(command: list[str], cwd: Path) -> None:
    print("$ " + subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def ensure_backend() -> Path:
    python = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Creating backend virtual environment...", flush=True)
        run_checked([sys.executable, "-m", "venv", str(VENV)], ROOT)

    check = subprocess.run(
        [str(python), "-c", "import fastapi, multipart, PIL, ultralytics, yaml"],
        cwd=BACKEND,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if check.returncode != 0:
        print("Installing backend dependencies (first run can take a while)...", flush=True)
        run_checked([str(python), "-m", "pip", "install", "--upgrade", "pip"], ROOT)
        run_checked([str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)], ROOT)
    return python


def frontend_command() -> tuple[list[str], bool]:
    npm = shutil.which("npm")
    if npm:
        if not (FRONTEND / "node_modules").is_dir():
            run_checked([npm, "install"], FRONTEND)
        return [npm, "run", "dev"], True

    deno = shutil.which("deno")
    if deno:
        print("npm was not found; using Deno to run the Vite package script.", flush=True)
        if not (FRONTEND / "node_modules").is_dir():
            run_checked([deno, "install"], FRONTEND)
        # Deno's Node compatibility layer does not implement Vite's TLS server;
        # localhost remains a secure context for browser camera access over HTTP.
        return [deno, "task", "dev"], False

    raise RuntimeError("Install Node.js 20+ (npm) or Deno 2+ to run the frontend.")


def stop_processes(processes: list[subprocess.Popen[bytes]]) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        if process.poll() is None:
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main() -> int:
    try:
        python = ensure_backend()
        frontend, frontend_https = frontend_command()
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        return 1

    backend_env = os.environ.copy()
    backend_env.setdefault("CORS_ORIGINS", "*")
    frontend_env = os.environ.copy()
    frontend_env["VITE_HTTPS"] = "true" if frontend_https else "false"
    frontend_env["VITE_PROXY_TARGET"] = "http://127.0.0.1:8000"

    processes: list[subprocess.Popen[bytes]] = []
    try:
        api = subprocess.Popen(
            [str(python), "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
            cwd=BACKEND,
            env=backend_env,
        )
        processes.append(api)
        ui = subprocess.Popen(frontend, cwd=FRONTEND, env=frontend_env)
        processes.append(ui)
        time.sleep(1)
        if api.poll() is not None:
            raise RuntimeError(f"Backend exited during startup (exit code {api.returncode}).")
        if ui.poll() is not None:
            raise RuntimeError(f"Frontend exited during startup (exit code {ui.returncode}).")

        frontend_url = "https://localhost:5173" if frontend_https else "http://localhost:5173"
        print(f"\nGreen Vision AI is starting. Open {frontend_url}", flush=True)
        if not frontend_https:
            print("For HTTPS/mobile camera access, install Node.js 20+; Deno fallback runs the Vite dev server over HTTP.", flush=True)
        print("API docs: http://localhost:8000/docs", flush=True)
        print("Press Ctrl+C to stop both services.\n", flush=True)
        while True:
            for label, process in (("Backend", api), ("Frontend", ui)):
                code = process.poll()
                if code is not None:
                    raise RuntimeError(f"{label} stopped (exit code {code}).")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping Green Vision AI...", flush=True)
    except (OSError, RuntimeError) as exc:
        print(f"Run failed: {exc}", file=sys.stderr)
        return 1
    finally:
        stop_processes(processes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
