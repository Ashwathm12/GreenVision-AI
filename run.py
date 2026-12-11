"""Bootstrap and run the Green Vision AI API and Vite frontend locally."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def find_project_root() -> Path:
    """Find the repository independently of the caller's working directory."""
    candidates: list[Path] = []
    configured_root = os.environ.get("GREENVISION_ROOT")
    if configured_root:
        candidates.append(Path(configured_root).expanduser())

    # Usually run.py lives in the repository root. Also search the current
    # directory so the launcher still works if run.py itself was moved/copied.
    for start in (Path(__file__).resolve().parent, Path.cwd().resolve()):
        candidates.extend((start, *start.parents))

    for candidate in candidates:
        root = candidate.resolve()
        if all(
            (root / relative).is_file()
            for relative in (
                "backend/requirements.txt",
                "backend/app/main.py",
                "frontend/package.json",
            )
        ):
            return root
    raise RuntimeError(
        "Could not find the Green Vision project folder. Run this file from inside the project, "
        "or set GREENVISION_ROOT to the project folder."
    )


try:
    ROOT = find_project_root()
except RuntimeError as exc:
    raise SystemExit(str(exc)) from exc
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
REQUIREMENTS = BACKEND / "requirements.txt"
NODE_MODULES = FRONTEND / "node_modules"


def run_checked(command: list[str], cwd: Path) -> None:
    print("$ " + subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def ensure_backend() -> Path:
    python = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Creating backend virtual environment...", flush=True)
        run_checked([sys.executable, "-m", "venv", str(VENV)], ROOT)

    check = subprocess.run(
        [str(python), "-c", "import fastapi, multipart, PIL, ultralytics, yaml, uvicorn"],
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
        # A directory can exist but still be incomplete after copying/moving.
        npm_check = subprocess.run(
            [npm, "ls", "--depth=0"],
            cwd=FRONTEND,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if npm_check.returncode != 0:
            run_checked([npm, "install", "--no-audit", "--no-fund"], FRONTEND)
        return [npm, "run", "dev"], True

    deno = shutil.which("deno")
    if deno:
        print("npm was not found; using Deno to run Vite.", flush=True)
        # Deno uses absolute Windows junction targets in node_modules. Detect
        # and rebuild them if the project folder has moved since installation.
        if NODE_MODULES.is_dir() and _has_external_node_modules_links():
            print("Repairing frontend dependencies after the project folder moved...", flush=True)
            if NODE_MODULES.is_symlink() or getattr(NODE_MODULES, "is_junction", lambda: False)():
                NODE_MODULES.unlink()
            else:
                shutil.rmtree(NODE_MODULES)
        run_checked([deno, "install", "--frozen", "--node-modules-dir=auto"], FRONTEND)
        # Deno's Node compatibility layer does not implement Vite's TLS server;
        # localhost remains a secure context for browser camera access over HTTP.
        # Vite's default config bundler runs esbuild, which is not compatible
        # with Deno's Windows permission and path handling. The runner loads
        # the same config without that extra build step.
        return [
            deno,
            "run",
            "--allow-all",
            "--node-modules-dir=auto",
            "npm:vite",
            "--configLoader",
            "runner",
        ], False

    raise RuntimeError("Install Node.js 20+ (npm) or Deno 2+ to run the frontend.")


def _has_external_node_modules_links() -> bool:
    """Return true when dependency links resolve outside this project folder."""
    frontend_root = FRONTEND.resolve()
    for item in NODE_MODULES.iterdir():
        resolved = item.resolve()
        try:
            resolved.relative_to(frontend_root)
        except ValueError:
            return True
    return False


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
