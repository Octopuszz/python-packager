#!/usr/bin/env python3
"""
check_deps.py
python-packager skill — Step 0
Check all required and optional tools for the obfuscation+packaging pipeline.
"""
import argparse
import json
import os
import subprocess
import sys
import shutil
import platform
import tempfile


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


def check_cpp_environment(plat):
    """
    Check C/C++ build environment in detail.
    Returns a dict with:
      - ok: bool
      - compiler: str or None
      - compiler_version: str or None
      - missing: list of missing components
      - details: dict of individual checks
      - install_instructions: str
    """
    result = {
        "ok": False,
        "compiler": None,
        "compiler_version": None,
        "missing": [],
        "details": {},
        "install_instructions": "",
    }

    if plat == "Windows":
        result = _check_cpp_windows(result)
    elif plat == "Darwin":
        result = _check_cpp_macos(result)
    else:
        result = _check_cpp_linux(result)

    result["ok"] = len(result["missing"]) == 0
    return result


def _check_cpp_windows(result):
    """Check MSVC build environment on Windows."""
    # Check cl.exe (MSVC compiler)
    cl_path = shutil.which("cl")
    if cl_path:
        result["compiler"] = cl_path
        ver = get_cmd_version("cl", "")
        result["compiler_version"] = ver
        result["details"]["cl.exe"] = True
    else:
        result["details"]["cl.exe"] = False
        result["missing"].append("cl.exe (MSVC C/C++ compiler)")

    # Check link.exe
    link_path = shutil.which("link")
    result["details"]["link.exe"] = link_path is not None
    if not link_path:
        result["missing"].append("link.exe (MSVC linker)")

    # Check if Python dev headers are available (Python.h)
    python_include = os.path.join(sys.prefix, "include", "Python.h")
    alt_include = os.path.join(sys.base_prefix, "include", "Python.h")
    has_python_h = os.path.exists(python_include) or os.path.exists(alt_include)
    result["details"]["Python.h"] = has_python_h
    if not has_python_h:
        result["missing"].append("Python.h (Python development headers)")

    # Check Python libs (pythonXY.lib)
    py_ver = f"{sys.version_info.major}{sys.version_info.minor}"
    lib_dir = os.path.join(sys.prefix, "libs")
    alt_lib_dir = os.path.join(sys.base_prefix, "libs")
    python_lib = f"python{py_ver}.lib"
    has_lib = (
        os.path.exists(os.path.join(lib_dir, python_lib))
        or os.path.exists(os.path.join(alt_lib_dir, python_lib))
    )
    result["details"][python_lib] = has_lib
    if not has_lib:
        result["missing"].append(f"{python_lib} (Python link library)")

    # Try a test compilation if cl.exe is available
    if cl_path and has_python_h:
        compile_ok = _try_test_compile_windows()
        result["details"]["test_compile"] = compile_ok
        if not compile_ok:
            result["missing"].append("Test compilation failed (environment may be misconfigured)")
    else:
        result["details"]["test_compile"] = None

    # Install instructions
    if result["missing"]:
        instructions = []
        if not cl_path or not link_path:
            instructions.append(
                "1. Install Visual Studio Build Tools:\n"
                "   https://visualstudio.microsoft.com/visual-cpp-build-tools/\n"
                "   During install, select 'Desktop development with C++' workload."
            )
            instructions.append(
                "2. After install, run commands from 'Developer Command Prompt for VS'\n"
                "   or 'x64 Native Tools Command Prompt' so cl.exe is in PATH."
            )
        if not has_python_h or not has_lib:
            instructions.append(
                "3. Ensure Python was installed with development files.\n"
                "   If using official installer: re-run installer and check 'pip' + 'dev headers'.\n"
                "   If using conda: run 'conda install python' to ensure headers are present."
            )
        result["install_instructions"] = "\n".join(instructions)

    return result


def _check_cpp_macos(result):
    """Check C/C++ build environment on macOS."""
    # Check for clang/gcc
    cc_path = shutil.which("clang") or shutil.which("gcc") or shutil.which("cc")
    if cc_path:
        result["compiler"] = cc_path
        result["compiler_version"] = get_cmd_version(os.path.basename(cc_path), "--version")
        result["details"]["c_compiler"] = True
    else:
        result["details"]["c_compiler"] = False
        result["missing"].append("C compiler (clang or gcc)")

    # Check Xcode command line tools
    try:
        r = subprocess.run(
            ["xcode-select", "-p"], capture_output=True, text=True, timeout=10
        )
        has_xcode_tools = r.returncode == 0
    except Exception:
        has_xcode_tools = False
    result["details"]["xcode_cli_tools"] = has_xcode_tools
    if not has_xcode_tools:
        result["missing"].append("Xcode Command Line Tools")

    # Check Python.h
    python_include = os.path.join(sys.prefix, "include", f"python{sys.version_info.major}.{sys.version_info.minor}", "Python.h")
    alt_include = os.path.join(sys.base_prefix, "include", f"python{sys.version_info.major}.{sys.version_info.minor}", "Python.h")
    has_python_h = os.path.exists(python_include) or os.path.exists(alt_include)
    result["details"]["Python.h"] = has_python_h
    if not has_python_h:
        result["missing"].append("Python.h (Python development headers)")

    if result["missing"]:
        instructions = []
        if not has_xcode_tools or not cc_path:
            instructions.append("1. Install Xcode Command Line Tools:\n   xcode-select --install")
        if not has_python_h:
            instructions.append(
                "2. Install Python dev headers:\n"
                "   - If using Homebrew Python: brew install python\n"
                "   - If using pyenv: headers are included by default\n"
                "   - If system Python: install Xcode Command Line Tools"
            )
        result["install_instructions"] = "\n".join(instructions)

    return result


def _check_cpp_linux(result):
    """Check C/C++ build environment on Linux."""
    # Check for gcc/g++
    gcc_path = shutil.which("gcc")
    gpp_path = shutil.which("g++")
    cc_path = gcc_path or shutil.which("cc")
    if cc_path:
        result["compiler"] = cc_path
        result["compiler_version"] = get_cmd_version(os.path.basename(cc_path), "--version")
        result["details"]["gcc"] = gcc_path is not None
    else:
        result["details"]["gcc"] = False
        result["missing"].append("gcc (C compiler)")

    result["details"]["g++"] = gpp_path is not None
    if not gpp_path:
        result["missing"].append("g++ (C++ compiler)")

    # Check make
    make_path = shutil.which("make")
    result["details"]["make"] = make_path is not None
    if not make_path:
        result["missing"].append("make")

    # Check Python.h
    py_ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    possible_includes = [
        os.path.join(sys.prefix, "include", py_ver, "Python.h"),
        os.path.join(sys.base_prefix, "include", py_ver, "Python.h"),
        f"/usr/include/{py_ver}/Python.h",
        f"/usr/local/include/{py_ver}/Python.h",
    ]
    has_python_h = any(os.path.exists(p) for p in possible_includes)
    result["details"]["Python.h"] = has_python_h
    if not has_python_h:
        result["missing"].append(f"Python.h (python{sys.version_info.major}.{sys.version_info.minor}-dev)")

    if result["missing"]:
        instructions = []
        if not gcc_path or not gpp_path or not make_path:
            instructions.append(
                "1. Install build tools:\n"
                "   Ubuntu/Debian: sudo apt install build-essential\n"
                "   Fedora/RHEL:   sudo dnf groupinstall 'Development Tools'\n"
                "   Arch:          sudo pacman -S base-devel"
            )
        if not has_python_h:
            instructions.append(
                f"2. Install Python dev headers:\n"
                f"   Ubuntu/Debian: sudo apt install python{sys.version_info.major}.{sys.version_info.minor}-dev\n"
                f"   Fedora/RHEL:   sudo dnf install python{sys.version_info.major}-devel\n"
                f"   Arch:          (included with python package)"
            )
        result["install_instructions"] = "\n".join(instructions)

    return result


def _try_test_compile_windows():
    """Attempt a minimal C compilation on Windows to verify MSVC works."""
    test_code = '#include <Python.h>\nint main() { return 0; }\n'
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            src = os.path.join(tmpdir, "test.c")
            with open(src, "w") as f:
                f.write(test_code)
            include_dir = os.path.join(sys.prefix, "include")
            if not os.path.exists(os.path.join(include_dir, "Python.h")):
                include_dir = os.path.join(sys.base_prefix, "include")
            r = subprocess.run(
                ["cl", "/nologo", f"/I{include_dir}", "/c", src, f"/Fo{tmpdir}\\test.obj"],
                capture_output=True,
                text=True,
                timeout=30,
                cwd=tmpdir,
            )
            return r.returncode == 0
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(description="Check dependencies for python-packager skill.")
    parser.add_argument(
        "--strategy",
        choices=["pyarmor", "nuitka", "cython_partial"],
        default=None,
        help="Target obfuscation strategy. When nuitka or cython_partial, C/C++ env is required.",
    )
    args = parser.parse_args()

    plat = platform.system()
    needs_cc = args.strategy in ("nuitka", "cython_partial")

    result = {
        "platform": plat,
        "python_executable": sys.executable,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "strategy": args.strategy,
        "tools": {},
        "missing_required": [],
        "missing_optional": [],
        "cpp_environment": None,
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

    # ── C/C++ build environment (required for nuitka / cython_partial) ─────
    cc_cmd = "cl" if plat == "Windows" else "gcc"
    has_cc = shutil.which(cc_cmd) is not None or shutil.which("cc") is not None
    cc_ver = get_cmd_version(cc_cmd, "") if plat == "Windows" else get_cmd_version(cc_cmd, "--version")
    if not cc_ver:
        cc_ver = get_cmd_version("cc", "--version")

    result["tools"]["c_compiler"] = {
        "installed": has_cc,
        "version": cc_ver,
        "label": "C/C++ compiler (required for Nuitka and Cython strategies)",
        "required": needs_cc,
    }

    # Detailed C/C++ environment check when strategy requires it
    if needs_cc:
        cpp_env = check_cpp_environment(plat)
        result["cpp_environment"] = cpp_env
        if not cpp_env["ok"]:
            result["missing_required"].append("cpp_environment")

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
            "https://visualstudio.microsoft.com/visual-cpp-build-tools/\n"
            "Select 'Desktop development with C++' workload during installation.\n"
            "Then run commands from 'Developer Command Prompt for VS' or\n"
            "'x64 Native Tools Command Prompt' so cl.exe is in PATH."
        )
    elif plat == "Darwin":
        hints["c_compiler"] = "xcode-select --install   OR   brew install gcc"
    else:
        hints["c_compiler"] = "sudo apt install build-essential python3-dev   OR   sudo dnf groupinstall 'Development Tools'"

    for key in result["missing_required"] + result["missing_optional"]:
        if key in hints:
            result["install_hints"][key] = hints[key]
    if not has_cc:
        result["install_hints"]["c_compiler"] = hints["c_compiler"]
    if needs_cc and result.get("cpp_environment") and not result["cpp_environment"]["ok"]:
        result["install_hints"]["cpp_environment"] = result["cpp_environment"]["install_instructions"]

    result["ready"] = len(result["missing_required"]) == 0

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()