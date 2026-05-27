#!/usr/bin/env python3
"""
obfuscate_nuitka.py
python-packager skill — Step 4 (Nuitka path)
Compile a Python project to machine code using Nuitka.
NOTE: Nuitka produces the final executable — no separate packaging step needed.
"""
import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path


ERROR_FIXES = {
    "patchelf":    "Run: sudo apt install patchelf   (required for Nuitka --onefile on Linux)",
    "xcode":       "Run: xcode-select --install",
    "cl.exe":      "Install Visual C++ Build Tools: https://visualstudio.microsoft.com/visual-cpp-build-tools/",
    "gcc":         "Install gcc: sudo apt install build-essential   OR   brew install gcc",
    "Permission":  "Check write permissions on output directory.",
    "memoryerror": "Reduce number of jobs: add --jobs=1 to Nuitka command.",
}


def classify_error(output: str) -> tuple:
    lower = output.lower()
    for keyword, fix in ERROR_FIXES.items():
        if keyword.lower() in lower:
            return keyword.lower().replace(" ", "_") + "_error", fix
    return "nuitka_compile_error", "Check Nuitka output above. See references/nuitka-errors.md"


def main():
    parser = argparse.ArgumentParser(description="Compile Python project with Nuitka")
    parser.add_argument("--entry",        required=True, help="Entry point .py file")
    parser.add_argument("--output",       default="./nuitka_build", help="Output directory")
    parser.add_argument("--onefile",      action="store_true", help="Produce a single executable file")
    parser.add_argument("--noconsole",    action="store_true", help="Hide console window (GUI apps)")
    parser.add_argument("--icon",         default=None, help="Icon file path")
    parser.add_argument("--app-name",     default=None, help="Output executable name")
    parser.add_argument("--target-arch",  default=None,
                        help="macOS only: arm64 | x86_64 | universal2")
    parser.add_argument("--follow-imports", action="store_true", default=True,
                        help="Follow all imports (default: True)")
    args = parser.parse_args()

    entry     = os.path.abspath(args.entry)
    output    = os.path.abspath(args.output)
    app_name  = args.app_name or Path(entry).stem
    plat      = platform.system()

    if not os.path.isfile(entry):
        print(json.dumps({"status": "error", "error_type": "entry_not_found",
                          "message": f"Entry file not found: {entry}"}))
        sys.exit(1)

    os.makedirs(output, exist_ok=True)

    # ── Build Nuitka command ──────────────────────────────────────────────────
    cmd = [sys.executable, "-m", "nuitka"]
    cmd += ["--follow-imports"]
    cmd += [f"--output-dir={output}"]

    if args.onefile:
        cmd.append("--onefile")
        cmd += [f"--output-filename={app_name}{'.exe' if plat == 'Windows' else ''}"]
    else:
        cmd.append("--standalone")

    # Console / window
    if args.noconsole:
        if plat == "Windows":
            cmd.append("--windows-disable-console")
        elif plat == "Darwin":
            cmd.append("--macos-disable-console")

    # Icon
    if args.icon:
        icon_path = os.path.abspath(args.icon)
        if plat == "Windows":
            cmd.append(f"--windows-icon-from-ico={icon_path}")
        elif plat == "Darwin":
            cmd.append(f"--macos-app-icon={icon_path}")
        # Linux: no binary icon embedding

    # macOS architecture
    if args.target_arch and plat == "Darwin":
        cmd.append(f"--macos-target-arch={args.target_arch}")

    # Remove intermediate .build directory after compilation
    cmd.append("--remove-output")

    cmd.append(entry)

    print(json.dumps({"status": "running", "cmd": " ".join(cmd),
                      "note": "Nuitka compilation may take several minutes..."}), flush=True)

    # ── Stream output (Nuitka is verbose and slow) ────────────────────────────
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    all_lines = []
    for line in proc.stdout:
        print(f"[nuitka] {line}", end="", flush=True)
        all_lines.append(line)
    proc.wait()

    full_output = "".join(all_lines)

    if proc.returncode != 0:
        error_type, fix = classify_error(full_output)
        print(json.dumps({
            "status":     "error",
            "error_type": error_type,
            "fix":        fix,
            "output_tail": "".join(all_lines[-20:]),
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    # ── Find produced executable ──────────────────────────────────────────────
    exe_ext = ".exe" if plat == "Windows" else ""
    exe_path = None
    dist_dir = None

    # Nuitka standalone creates <name>.dist/ directory
    standalone_dist = os.path.join(output, f"{Path(entry).stem}.dist")
    if os.path.isdir(standalone_dist):
        dist_dir = standalone_dist

    # Search in multiple locations
    search_dirs = [output]
    if dist_dir:
        search_dirs.insert(0, dist_dir)

    for search_dir in search_dirs:
        for name in [app_name + exe_ext, Path(entry).stem + exe_ext]:
            candidate = os.path.join(search_dir, name)
            if os.path.isfile(candidate):
                exe_path = candidate
                break
        if exe_path:
            break

    # Broader search
    if not exe_path:
        for f in Path(output).rglob("*"):
            if f.is_file() and f.suffix in (".exe", "", ".bin"):
                if f.stem.startswith(app_name) or f.stem.startswith(Path(entry).stem):
                    if os.access(str(f), os.X_OK) or plat == "Windows":
                        exe_path = str(f)
                        break

    exe_size_mb = round(os.path.getsize(exe_path) / 1024 / 1024, 2) if exe_path else None

    print(json.dumps({
        "status":      "ok",
        "strategy":    "nuitka",
        "output_dir":  output,
        "dist_dir":    dist_dir,
        "executable":  exe_path,
        "size_mb":     exe_size_mb,
        "onefile":     args.onefile,
        "note": (
            "Nuitka compiles Python to machine code. "
            "Skip generate_spec and build steps. "
            "Proceed directly to verify_build.py with --exe-path."
        ),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()