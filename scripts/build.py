#!/usr/bin/env python3
"""
build.py
python-packager skill -- Step 6
Run PyInstaller from a .spec file and parse errors into structured JSON.
"""
import argparse
import json
import os
import re
import subprocess
import sys


# ── Error pattern table ───────────────────────────────────────────────────────
ERROR_PATTERNS = [
    (r"ModuleNotFoundError: No module named \'([^\']+)\'",  "missing_module"),
    (r"ImportError: cannot import name \'([^\']+)\'",        "import_error"),
    (r"FileNotFoundError.*\'([^\']+\\.dll)\'",               "missing_dll"),
    (r"RecursionError",                                      "recursion_error"),
    (r"MemoryError",                                         "memory_error"),
    (r"invalid icon file",                                   "icon_format_wrong"),
    (r"ERROR:.*icon.*icns",                                  "icon_format_wrong"),
    (r"ERROR:.*icon.*ico",                                   "icon_format_wrong"),
    (r"cannot find -l([\\w]+)",                              "missing_lib"),
    (r"Permission denied",                                   "permission_error"),
    (r"OSError:.*[Ss]pec",                                   "spec_error"),
]

ERROR_FIXES = {
    "missing_module": (
        "Module \"{detail}\" not found by PyInstaller. Fix options:\\n"
        "1. Add to hiddenimports in .spec file: hiddenimports=[\'{detail}\']\\n"
        "2. Run: pip install {detail}\\n"
        "3. Add hook: --additional-hooks-dir=./hooks"
    ),
    "import_error": (
        "Import conflict. Check that all deps are installed in the SAME virtualenv "
        "as PyInstaller. Run: pip install -r requirements.txt"
    ),
    "missing_dll": (
        "DLL \'{detail}\' not found. Add to spec binaries:\\n"
        "binaries=[(\'path/to/{detail}\', \'.\')]"
    ),
    "recursion_error": (
        "Add at the TOP of your entry file (before any imports):\\n"
        "import sys; sys.setrecursionlimit(5000)"
    ),
    "memory_error": (
        "Build ran out of memory. Options:\\n"
        "1. Remove --onefile flag (use folder mode)\\n"
        "2. Increase system virtual memory / swap\\n"
        "3. Close other applications during build"
    ),
    "icon_format_wrong": (
        "Icon file format is incorrect. Run convert_icon.py:\\n"
        "  Windows: convert_icon.py --input <img> --output icon.ico --platform windows\\n"
        "  macOS  : convert_icon.py --input <img> --output icon.icns --platform macos"
    ),
    "missing_lib": (
        "System library \'{detail}\' not found.\\n"
        "Linux: sudo apt install lib{detail}-dev\\n"
        "macOS: brew install {detail}"
    ),
    "permission_error": (
        "Permission denied writing to output directory. "
        "Check directory permissions or run with appropriate privileges."
    ),
    "spec_error": "Invalid .spec file path or syntax error in spec. Regenerate with generate_spec.py.",
    "unknown_error": "Check the full output above. Consult references/common-errors.md for help.",
}


def parse_error(full_output):
    for pattern, error_type in ERROR_PATTERNS:
        m = re.search(pattern, full_output, re.IGNORECASE)
        if m:
            detail = m.group(1) if m.lastindex else ""
            return error_type, detail
    return "unknown_error", ""


def main():
    parser = argparse.ArgumentParser(description="Run PyInstaller and parse errors")
    parser.add_argument("--spec",   required=True, help="Path to .spec file")
    parser.add_argument("--clean",  action="store_true", help="Pass --clean to PyInstaller")
    parser.add_argument("--noconfirm", action="store_true", default=True,
                        help="Auto-confirm (default: True)")
    args = parser.parse_args()

    spec_path = os.path.abspath(args.spec)
    if not os.path.isfile(spec_path):
        print(json.dumps({"status": "error", "error_type": "spec_not_found",
                          "message": f"Spec file not found: {spec_path}"}))
        sys.exit(1)

    cmd = ["pyinstaller", spec_path]
    if args.clean:
        cmd.append("--clean")
    if args.noconfirm:
        cmd.append("--noconfirm")

    print(json.dumps({"status": "running", "cmd": " ".join(cmd),
                      "note": "Build in progress, streaming output..."}), flush=True)

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    all_lines = []
    for line in proc.stdout:
        print(f"[pyinstaller] {line}", end="", flush=True)
        all_lines.append(line)
    proc.wait()

    full_output = "".join(all_lines)

    if proc.returncode != 0:
        error_type, detail = parse_error(full_output)
        fix_template = ERROR_FIXES.get(error_type, ERROR_FIXES["unknown_error"])
        fix = fix_template.format(detail=detail) if detail else fix_template

        print(json.dumps({
            "status":     "error",
            "error_type": error_type,
            "detail":     detail,
            "fix":        fix,
            "last_lines": all_lines[-20:],
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    print(json.dumps({
        "status":     "ok",
        "spec":       spec_path,
        "message":    "PyInstaller build completed successfully.",
        "next_step":  "Run verify_build.py to confirm output quality and security.",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()