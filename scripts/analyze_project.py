#!/usr/bin/env python3
"""
analyze_project.py
python-packager skill — Step 1
Analyze a Python project and recommend an obfuscation + packaging strategy.
"""
import argparse
import json
import os
import platform
import sys
from pathlib import Path


# ── GUI Framework Detection ───────────────────────────────────────────────────
GUI_PATTERNS = {
    "tkinter":       ["import tkinter", "from tkinter", "import Tkinter"],
    "PyQt5":         ["from PyQt5", "import PyQt5"],
    "PyQt6":         ["from PyQt6", "import PyQt6"],
    "PySide6":       ["from PySide6", "import PySide6"],
    "PySide2":       ["from PySide2", "import PySide2"],
    "wxPython":      ["import wx\n", "from wx import", "from wx."],
    "kivy":          ["import kivy", "from kivy"],
    "customtkinter": ["import customtkinter", "from customtkinter"],
    "PySimpleGUI":   ["import PySimpleGUI", "import FreeSimpleGUI"],
    "DearPyGui":     ["import dearpygui", "from dearpygui"],
}

# Directories to skip during scanning
SKIP_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", ".env",
    "node_modules", ".mypy_cache", "dist", "build",
    ".tox", ".pytest_cache", "htmlcov", "obfuscated",
}


def scan_py_files(project_path: str) -> list:
    """Walk project directory and collect all .py files."""
    py_files = []
    for root, dirs, files in os.walk(project_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.endswith(".py"):
                py_files.append(os.path.join(root, f))
    return py_files


def find_entry_point(project_path: str, py_files: list) -> str | None:
    """Heuristically find the project entry point."""
    priority_names = [
        "main.py", "app.py", "run.py", "__main__.py",
        "cli.py", "start.py", "server.py", "manage.py",
    ]
    for name in priority_names:
        candidate = os.path.join(project_path, name)
        if os.path.exists(candidate):
            return candidate

    # Fallback: files that contain if __name__ == '__main__'
    for f in py_files:
        try:
            src = open(f, encoding="utf-8", errors="ignore").read()
            if '__name__' in src and '__main__' in src:
                return f
        except Exception:
            pass
    return None


def detect_gui_framework(py_files: list) -> str | None:
    """Return the first GUI framework found in the project."""
    for f in py_files:
        try:
            src = open(f, encoding="utf-8", errors="ignore").read()
            for framework, patterns in GUI_PATTERNS.items():
                if any(p in src for p in patterns):
                    return framework
        except Exception:
            pass
    return None


def find_icon(project_path: str) -> str | None:
    """Find a likely icon file in the project."""
    for ext in ["*.ico", "*.icns", "*.png", "*.jpg", "*.jpeg", "*.svg"]:
        for f in Path(project_path).rglob(ext):
            if any(kw in f.stem.lower() for kw in ["icon", "logo", "app", "favicon"]):
                return str(f)
    return None


def has_c_extensions(project_path: str) -> bool:
    """Check if compiled C extensions already exist."""
    for ext in ["*.pyd", "*.so", "*.dylib"]:
        if list(Path(project_path).rglob(ext)):
            return True
    return False


def detect_requirements(project_path: str) -> list:
    """Read requirements.txt if present."""
    req_file = os.path.join(project_path, "requirements.txt")
    if os.path.exists(req_file):
        try:
            lines = open(req_file, encoding="utf-8").read().splitlines()
            return [l.strip() for l in lines if l.strip() and not l.startswith("#")]
        except Exception:
            pass
    return []


def recommend_strategy(total_py: int, gui_fw: str | None, plat: str, has_cext: bool) -> str:
    """Choose the best obfuscation strategy based on project characteristics."""
    # Large projects: PyArmor is much faster than Nuitka
    if total_py > 50:
        return "pyarmor"
    # Qt on macOS: Nuitka + Qt + macOS is fragile
    if gui_fw in ("PyQt5", "PyQt6", "PySide6", "PySide2") and plat == "Darwin":
        return "pyarmor"
    # Linux server without GUI: Nuitka gives best protection
    if plat == "Linux" and gui_fw is None:
        return "nuitka"
    # Default
    return "pyarmor"


def recommend_pyarmor_mode(total_py: int, has_cext: bool) -> str:
    """Recommend PyArmor obfuscation mode."""
    if has_cext:
        return "default"   # BCC/RFT may conflict with existing C extensions
    if total_py <= 30:
        return "bcc"       # Strongest: compiles to C
    return "rft"           # Good balance: identifier renaming + encryption


def main():
    parser = argparse.ArgumentParser(description="Analyze Python project for obfuscation packaging")
    parser.add_argument("--path", default=".", help="Project root directory")
    args = parser.parse_args()

    project_path = os.path.abspath(args.path)

    if not os.path.isdir(project_path):
        print(json.dumps({
            "status": "error",
            "error_type": "path_not_found",
            "message": f"Directory not found: {project_path}",
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    py_files = scan_py_files(project_path)
    entry = find_entry_point(project_path, py_files)
    gui = detect_gui_framework(py_files)
    icon = find_icon(project_path)
    plat = platform.system()
    has_cext = has_c_extensions(project_path)
    requirements = detect_requirements(project_path)

    pyver = f"{sys.version_info.major}.{sys.version_info.minor}"
    strategy = recommend_strategy(len(py_files), gui, plat, has_cext)
    pyarmor_mode = recommend_pyarmor_mode(len(py_files), has_cext)

    # Build warnings list
    warnings = []
    if not entry:
        warnings.append("No clear entry point found. Please specify with --entry in subsequent steps.")
    if plat == "Windows" and icon and not icon.endswith(".ico"):
        warnings.append(f"Icon '{os.path.basename(icon)}' needs conversion to .ico for Windows. Run convert_icon.py first.")
    if plat == "Darwin" and icon and not icon.endswith(".icns"):
        warnings.append(f"Icon '{os.path.basename(icon)}' needs conversion to .icns for macOS. Run convert_icon.py first.")
    if has_cext:
        warnings.append("Existing C extensions (.pyd/.so) detected. PyArmor BCC mode may conflict — use 'default' or 'rft' mode.")
    if strategy == "nuitka" and len(py_files) > 100:
        warnings.append(f"Large project ({len(py_files)} files) with Nuitka will have very slow build times (30-120+ minutes).")
    if strategy == "pyarmor" and pyarmor_mode == "bcc":
        warnings.append("PyArmor BCC mode requires a C compiler AND a paid PyArmor license. Use 'rft' if on free tier.")

    result = {
        "status": "ok",
        "project_path": project_path,
        "platform": plat,
        "python_version": pyver,
        "entry_point": entry,
        "all_py_files_count": len(py_files),
        "all_py_files_preview": py_files[:20],
        "has_gui": gui is not None,
        "gui_framework": gui,
        "has_icon": icon is not None,
        "icon_path": icon,
        "has_c_extensions": has_cext,
        "requirements_count": len(requirements),
        "requirements_preview": requirements[:10],
        "recommended_strategy": strategy,
        "recommended_pyarmor_mode": pyarmor_mode,
        "recommended_onefile": plat != "Darwin",
        "recommended_noconsole": gui is not None,
        "warnings": warnings,
    }

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()