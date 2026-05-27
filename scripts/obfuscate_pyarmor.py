#!/usr/bin/env python3
"""
obfuscate_pyarmor.py
python-packager skill — Step 4 (PyArmor path)
Obfuscate a Python project using PyArmor.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


ERROR_PATTERNS = [
    ("license",          "pyarmor_license"),
    ("trial",            "pyarmor_license"),
    ("bcc",              "bcc_requires_license_or_compiler"),
    ("compiler",         "bcc_requires_license_or_compiler"),
    ("rft",              "rft_error"),
    ("permission",       "permission_error"),
    ("no module",        "missing_module"),
    ("importerror",      "missing_module"),
]


def classify_error(stderr: str) -> str:
    lower = stderr.lower()
    for keyword, error_type in ERROR_PATTERNS:
        if keyword in lower:
            return error_type
    return "unknown_error"


def run_cmd(cmd: list, cwd: str = None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    return r.returncode, r.stdout, r.stderr


def find_pyarmor_runtime(output_dir: str) -> bool:
    """Check if pyarmor_runtime package was generated."""
    for item in Path(output_dir).rglob("pyarmor_runtime*"):
        return True
    return False


def main():
    parser = argparse.ArgumentParser(description="Obfuscate Python project with PyArmor")
    parser.add_argument("--project-dir", required=True, help="Project root directory")
    parser.add_argument("--entry",       required=True, help="Entry point .py file")
    parser.add_argument("--mode",        choices=["default", "rft", "bcc"], default="default",
                        help="PyArmor obfuscation mode (default: default/free)")
    parser.add_argument("--license",     choices=["free", "basic", "pro", "group", "ci"],
                        default="free", help="PyArmor license type")
    parser.add_argument("--output",      default="./obfuscated", help="Output directory")
    parser.add_argument("--include-dirs", default=None,
                        help="Comma-separated directories to include in obfuscation")
    parser.add_argument("--bind-machine",  action="store_true", help="Bind to current machine hardware")
    parser.add_argument("--expire-date", default=None, metavar="YYYY-MM-DD",
                        help="License expiry date")
    args = parser.parse_args()

    # Validate mode against license type
    LICENSE_MODE_MAP = {
        "free":  ["default"],
        "basic": ["default", "rft"],
        "pro":   ["default", "rft", "bcc"],
        "group": ["default", "rft", "bcc"],
        "ci":    ["default", "rft", "bcc"],
    }
    allowed_modes = LICENSE_MODE_MAP[args.license]
    if args.mode not in allowed_modes:
        print(json.dumps({
            "status": "error",
            "error_type": "license_mode_mismatch",
            "message": (
                f"Mode '{args.mode}' requires license >= "
                f"{'Pro' if args.mode == 'bcc' else 'Basic'}. "
                f"Current license: {args.license}. "
                f"Allowed modes: {allowed_modes}"
            ),
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    project_dir = os.path.abspath(args.project_dir)
    entry_file  = os.path.abspath(args.entry)
    output_dir  = os.path.abspath(args.output)

    # Validate paths
    if not os.path.isdir(project_dir):
        print(json.dumps({"status": "error", "error_type": "path_not_found",
                          "message": f"Project directory not found: {project_dir}"}))
        sys.exit(1)
    if not os.path.isfile(entry_file):
        print(json.dumps({"status": "error", "error_type": "entry_not_found",
                          "message": f"Entry file not found: {entry_file}"}))
        sys.exit(1)

    # Clean old output
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)

    # ── Build pyarmor gen command ─────────────────────────────────────────────
    cmd = ["pyarmor", "gen", "--recursive", "--output", output_dir]

    if args.mode == "rft":
        cmd.append("--enable-rft")
    elif args.mode == "bcc":
        cmd.append("--enable-bcc")
    # "default" → no extra flags

    if args.bind_machine:
        cmd += ["--bind-device", "@machine"]

    if args.expire_date:
        cmd += ["--expired", args.expire_date]

    # Entry file is always included
    cmd.append(entry_file)

    # Additional directories to obfuscate
    if args.include_dirs:
        for d in args.include_dirs.split(","):
            d = d.strip()
            abs_d = os.path.join(project_dir, d) if not os.path.isabs(d) else d
            if os.path.isdir(abs_d):
                cmd.append(abs_d)

    print(json.dumps({"status": "running", "cmd": " ".join(cmd)}), flush=True)

    code, stdout, stderr = run_cmd(cmd, cwd=project_dir)

    if code != 0:
        error_type = classify_error(stderr)
        fixes = {
            "pyarmor_license": (
                "PyArmor free tier limit reached or invalid license. "
                "Options: (1) switch to --mode default, (2) switch to --mode rft (requires Basic license), "
                "(3) purchase license at https://pyarmor.dashingsoft.com"
            ),
            "bcc_requires_license_or_compiler": (
                "BCC mode requires: (1) PyArmor Pro license AND (2) a C compiler. "
                "Windows: install Visual C++ Build Tools. Linux/macOS: install gcc. "
                "Alternatively, use --mode rft."
            ),
            "rft_error":             "RFT mode failed. Try --mode default as a fallback.",
            "permission_error":      "Permission denied. Check write access to output directory.",
            "missing_module":        "A required module is missing. Run: pip install pyarmor",
            "unknown_error":         "See stderr output above for details.",
        }
        print(json.dumps({
            "status":     "error",
            "error_type": error_type,
            "fix":        fixes.get(error_type, stderr[:300]),
            "stdout":     stdout.strip()[-500:],
            "stderr":     stderr.strip()[-500:],
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    # ── Verify output ─────────────────────────────────────────────────────────
    has_runtime  = find_pyarmor_runtime(output_dir)
    obf_entry    = os.path.join(output_dir, os.path.basename(entry_file))

    result = {
        "status":             "ok",
        "strategy":           "pyarmor",
        "mode":               args.mode,
        "project_dir":        project_dir,
        "output_dir":         output_dir,
        "obfuscated_entry":   obf_entry if os.path.exists(obf_entry) else None,
        "has_pyarmor_runtime": has_runtime,
        "bind_machine":       args.bind_machine,
        "expire_date":        args.expire_date,
        "warning": (
            "pyarmor_runtime directory not found in output. "
            "The packaged app will fail to start. Please re-run obfuscation."
        ) if not has_runtime else None,
    }

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()