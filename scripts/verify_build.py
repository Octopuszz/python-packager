#!/usr/bin/env python3
"""
verify_build.py
python-packager skill -- Step 7
Verify the packaged build for security (no source leaks) and correctness.
This is a HARD GATE: do not deliver the build if this check fails.
"""
import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path


SAFE_PY_PATTERNS = [
    "pyarmor_runtime",
    "__pycache__",
    "_MEI",              # PyInstaller bootloader temp dir
    "tcl",               # Tkinter data
    "tk",
]


def is_safe_py_file(file_path):
    """Return True if this .py file is expected/safe in the bundle."""
    path_str = str(file_path).replace("\\\\", "/")
    return any(pattern in path_str for pattern in SAFE_PY_PATTERNS)


def find_executable(dist_path, app_name):
    plat = platform.system()
    if plat == "Windows":
        candidates = [
            f"{app_name}.exe",
            os.path.join(app_name, f"{app_name}.exe"),
        ]
    elif plat == "Darwin":
        candidates = [
            app_name,
            os.path.join(app_name, app_name),
            os.path.join(f"{app_name}.app", "Contents", "MacOS", app_name),
        ]
    else:
        candidates = [
            app_name,
            os.path.join(app_name, app_name),
        ]

    for c in candidates:
        p = os.path.join(dist_path, c)
        if os.path.isfile(p):
            return p
    return None


def check_source_leak(dist_path, app_name):
    """Return list of leaked .py source files in the bundle."""
    leaked = []
    bundle_dir = os.path.join(dist_path, app_name)
    if not os.path.isdir(bundle_dir):
        return leaked  # onefile mode -- no folder to check

    for f in Path(bundle_dir).rglob("*.py"):
        if not is_safe_py_file(f):
            leaked.append(str(f))
    return leaked


def check_pyarmor_runtime(dist_path, app_name):
    """Check pyarmor_runtime is present in bundle (folder mode)."""
    bundle_dir = os.path.join(dist_path, app_name)
    if not os.path.isdir(bundle_dir):
        return "onefile_mode"  # Embedded, cannot verify directly

    for _ in Path(bundle_dir).rglob("pyarmor_runtime*"):
        return True
    return False


def quick_launch_test(exe_path, timeout=8):
    """Attempt to launch the executable to verify it starts."""
    try:
        r = subprocess.run(
            [exe_path, "--help"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "success":    True,
            "returncode": r.returncode,
            "note":       "Launched with --help (may not apply to all apps)",
        }
    except subprocess.TimeoutExpired:
        return {
            "success": True,
            "returncode": "timeout",
            "note": "App started but did not exit within timeout -- likely normal for GUI/server apps",
        }
    except PermissionError:
        return {"success": False, "note": "Permission denied. Try: chmod +x " + exe_path}
    except Exception as e:
        return {"success": False, "note": str(e)}


def format_size(path):
    if os.path.isfile(path):
        return round(os.path.getsize(path) / 1024 / 1024, 2)
    if os.path.isdir(path):
        total = sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file())
        return round(total / 1024 / 1024, 2)
    return None


def main():
    parser = argparse.ArgumentParser(description="Verify packaged build output")
    parser.add_argument("--dist-path",   default="./dist", help="PyInstaller dist directory")
    parser.add_argument("--app-name",    required=True, help="Application name")
    parser.add_argument("--strategy",    default="pyarmor",
                        choices=["pyarmor", "nuitka", "cython_partial", "bytecode_only"])
    parser.add_argument("--exe-path",    default=None,
                        help="Direct path to executable (for Nuitka builds)")
    parser.add_argument("--skip-launch", action="store_true",
                        help="Skip the quick launch test")
    args = parser.parse_args()

    dist_path = os.path.abspath(args.dist_path)
    checks = {}

    # ── 1. Find executable ────────────────────────────────────────────────────
    if args.exe_path:
        exe = os.path.abspath(args.exe_path)
    else:
        exe = find_executable(dist_path, args.app_name)

    checks["executable_found"]   = exe is not None and os.path.isfile(exe)
    checks["executable_path"]    = exe
    checks["executable_size_mb"] = format_size(exe) if exe else None

    # ── 2. Bundle size (folder mode) ─────────────────────────────────────────
    bundle_dir = os.path.join(dist_path, args.app_name)
    checks["bundle_dir_exists"] = os.path.isdir(bundle_dir)
    checks["bundle_size_mb"]    = format_size(bundle_dir) if os.path.isdir(bundle_dir) else None

    # ── 3. Source leak check (CRITICAL) ──────────────────────────────────────
    if args.strategy == "nuitka":
        checks["source_leaked"] = False
        checks["leaked_files"]  = []
        checks["source_check_note"] = "Nuitka compiles to machine code -- no .py files in bundle."
    else:
        leaked = check_source_leak(dist_path, args.app_name)
        checks["source_leaked"] = len(leaked) > 0
        checks["leaked_files"]  = leaked

    # ── 4. PyArmor runtime check ──────────────────────────────────────────────
    if args.strategy == "pyarmor":
        runtime_status = check_pyarmor_runtime(dist_path, args.app_name)
        checks["pyarmor_runtime_present"] = runtime_status
        if runtime_status is False:
            checks["pyarmor_runtime_warning"] = (
                "pyarmor_runtime NOT found in bundle. "
                "App will raise ModuleNotFoundError on launch. "
                "Regenerate spec with generate_spec.py (ensure pyarmor_runtime_found=true)."
            )
    else:
        checks["pyarmor_runtime_present"] = "n/a"

    # ── 5. Launch test ────────────────────────────────────────────────────────
    if exe and not args.skip_launch:
        checks["launch_test"] = quick_launch_test(exe)
    else:
        checks["launch_test"] = "skipped"

    # ── Overall pass / fail ───────────────────────────────────────────────────
    critical_failures = []

    if not checks["executable_found"]:
        critical_failures.append(
            f"CRITICAL: Executable not found. Expected in: {dist_path}"
        )
    if checks.get("source_leaked"):
        leaked = checks["leaked_files"]
        critical_failures.append(
            f"CRITICAL: SOURCE CODE LEAK -- {len(leaked)} .py file(s) found in bundle: "
            + str(leaked[:5])
        )
    if args.strategy == "pyarmor" and checks.get("pyarmor_runtime_present") is False:
        critical_failures.append(
            "CRITICAL: pyarmor_runtime missing from bundle -- app will crash on launch."
        )

    checks["overall"]           = "PASS" if not critical_failures else "FAIL"
    checks["critical_failures"] = critical_failures

    if critical_failures:
        print(json.dumps({
            "status":     "error",
            "error_type": "source_leaked" if checks.get("source_leaked") else "build_incomplete",
            "action_required": (
                "Source leaked: restart pipeline from Step 4 (obfuscation)."
                if checks.get("source_leaked")
                else "Build incomplete. Check above for details."
            ),
            "checks": checks,
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    print(json.dumps({
        "status":     "ok",
        "message":    "Build verified successfully. Safe to deliver to user.",
        "executable": exe,
        "checks":     checks,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()