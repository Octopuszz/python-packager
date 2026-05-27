#!/usr/bin/env python3
"""
check_deps.py
python-packager skill — Step 0
Check all required and optional tools for the obfuscation+packaging pipeline.
"""
import json
import subprocess
import sys
import shutil
import platform


def get_cmd_version(cmd, version_arg="--version"):
    """Run a command and return its version string, or None if not found."""
    if not shutil.which(cmd):
        return None
    try:
        r = subprocess.run(
            [cmd, version_arg],
            capture_output=True,
            text=True,
            timeout=10,
        )
        lines = (r.stdout + r.stderr).strip().splitlines()
        return lines[0] if lines else "installed"
    except Exception:
        return None


def check_python_module(module_name):
    """Check if a Python module is importable."""
    try:
        __import__(module_name.replace("-", "_"))
        return True
    except ImportError:
        return False


def get_python_pkg_version(pkg):
    """Get installed package version via pip show."""
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "show", pkg],
            capture_output=True,
            text=True,
            timeout=10,
        )
        for line in r.stdout.splitlines():
            if line.lower().startswith("version:"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return None


def main():
    plat = platform.system()

    result = {
        "platform": plat,
        "python_executable": sys.executable,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "tools": {},
        "missing_required": [],
        "missing_optional": [],
        "install_hints": {},
        "ready": False,
    }

    # ── Required tools ─────────────────────────────────────────────────────
    required = [
        ("pyinstaller", "PyInstaller (packaging backend)", ["pyinstaller", "--version"]),
        ("pillow", "Pillow (icon conversion)", None),
    ]

    for key, label, cmd in required:
        if cmd:
            ver = get_cmd_version(cmd[0], cmd[1]) if shutil.which(cmd[0]) else None
            installed = ver is not None
        else:
            installed = check_python_module(key)
            ver = get_python_pkg_version(key) if installed else None

        result["tools"][key] = {"installed": installed, "version": ver, "label": label, "required": True}

        if not installed:
            result["missing_required"].append(key)

    # ── Optional tools ──────────────────────────────────────────────────────
    optional = [
        ("pyarmor", "PyArmor (obfuscation - required for pyarmor strategy)", ["pyarmor", "--version"]),
        ("nuitka",  "Nuitka (compile to C - required for nuitka strategy)",   [sys.executable, "-m", "nuitka", "--version"]),
        ("cython",  "Cython (partial obfuscation - required for cython_partial strategy)", ["cython", "--version"]),
    ]

    for key, label, cmd in optional:
        ver = None
        if cmd[0] == sys.executable:
            # python -m nuitka --version
            if check_python_module("nuitka"):
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                    lines = (r.stdout + r.stderr).strip().splitlines()
                    ver = lines[0] if lines else "installed"
                except Exception:
                    ver = "installed"
        else:
            ver = get_cmd_version(cmd[0], cmd[1] if len(cmd) > 1 else "--version")

        installed = ver is not None
        result["tools"][key] = {"installed": installed, "version": ver, "label": label, "required": False}

        if not installed:
            result["missing_optional"].append(key)

    # ── C compiler ──────────────────────────────────────────────────────────
    cc_cmd = "cl" if plat == "Windows" else "gcc"
    has_cc = shutil.which(cc_cmd) is not None or shutil.which("cc") is not None
    cc_ver = get_cmd_version(cc_cmd, "--version") or get_cmd_version("cc", "--version")
    result["tools"]["c_compiler"] = {
        "installed": has_cc,
        "version": cc_ver,
        "label": "C compiler (required for PyArmor BCC mode and Nuitka/Cython)",
        "required": False,
    }

    # ── Install hints ────────────────────────────────────────────────────────
    hints = {
        "pyinstaller": "pip install pyinstaller",
        "pillow":      "pip install pillow",
        "pyarmor":     "pip install pyarmor",
        "nuitka":      "pip install nuitka",
        "cython":      "pip install cython",
    }
    if plat == "Windows":
        hints["c_compiler"] = (
            "Install Visual C++ Build Tools: "
            "https://visualstudio.microsoft.com/visual-cpp-build-tools/"
        )
    elif plat == "Darwin":
        hints["c_compiler"] = "xcode-select --install   OR   brew install gcc"
    else:
        hints["c_compiler"] = "sudo apt install build-essential   OR   sudo yum install gcc"

    for key in result["missing_required"] + result["missing_optional"]:
        if key in hints:
            result["install_hints"][key] = hints[key]
    if not has_cc:
        result["install_hints"]["c_compiler"] = hints["c_compiler"]

    result["ready"] = len(result["missing_required"]) == 0

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()