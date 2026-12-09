#!/usr/bin/env python3
"""Create and launch a local Streamlit environment for the dashboard."""

from __future__ import annotations

import hashlib
import os
import subprocess
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
REQ_FILE = ROOT / "requirements.txt"
APP_FILE = ROOT / "app.py"


def get_python_executable() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def ensure_venv() -> Path:
    py = get_python_executable()
    if not py.exists():
        venv.EnvBuilder(with_pip=True).create(VENV_DIR)
    return py


def ensure_requirements(py: Path) -> None:
    stamp = VENV_DIR / ".requirements.sha256"
    digest = hashlib.sha256(REQ_FILE.read_bytes()).hexdigest()
    if stamp.exists() and stamp.read_text(encoding="ascii").strip() == digest:
        return

    subprocess.run(
        [str(py), "-m", "pip", "install", "-r", str(REQ_FILE)],
        check=True,
        cwd=str(ROOT),
    )
    stamp.write_text(digest, encoding="ascii")


def main() -> int:
    python_exe = ensure_venv()
    ensure_requirements(python_exe)
    cmd = [str(python_exe), "-m", "streamlit", "run", str(APP_FILE), "--server.headless", "true"]
    print(f"Launching dashboard from: {ROOT}")
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


if __name__ == "__main__":
    raise SystemExit(main())
