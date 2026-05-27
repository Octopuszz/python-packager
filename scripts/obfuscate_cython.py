#!/usr/bin/env python3
"""
obfuscate_cython.py
python-packager skill — Step 4 (Cython partial path)
Compile selected Python modules to C extensions (.pyd on Windows, .so on Linux/macOS).
The remaining modules stay as obfuscated .pyc or plain .py.
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path


SETUP_TEMPLATE = '''
from setuptools import setup
from Cython.Build import cythonize
from setuptools.extension import Extension
import os

extensions = [
{extension_defs}
]

setup(
    name="obfuscated_modules",
    ext_modules=cythonize(
        extensions,
        compiler_directives={{
            "language_level": "3",
            "boundscheck": False,
            "wraparound": False,
            "embedsignature": False,
        }},
        build_dir="cython_build_temp",
    ),
    script_args=["build_ext", "--build-lib", "{output_dir}"],
)
'''


def find_module_file(project_dir: str, module_name: str) -> str | None:
    """Locate the .py file for a given module name."""
    parts = module_name.replace(".", os.sep)
    candidate = os.path.join(project_dir, parts + ".py")
    if os.path.isfile(candidate):
        return candidate
    # Try as package __init__.py
    candidate2 = os.path.join(project_dir, parts, "__init__.py")
    if os.path.isfile(candidate2):
        return candidate2
    return None


def main():
    parser = argparse.ArgumentParser(description="Partially obfuscate Python modules with Cython")
    parser.add_argument("--project-dir", required=True, help="Project root directory")
    parser.add_argument("--modules",     required=True,
                        help="Comma-separated list of module names to compile (e.g. 'core.logic,utils.crypto')")
    parser.add_argument("--output",      default="./cython_build", help="Output directory")
    args = parser.parse_args()

    project_dir = os.path.abspath(args.project_dir)
    output_dir  = os.path.abspath(args.output)
    modules     = [m.strip() for m in args.modules.split(",") if m.strip()]

    if not os.path.isdir(project_dir):
        print(json.dumps({"status": "error", "error_type": "path_not_found",
                          "message": f"Project directory not found: {project_dir}"}))
        sys.exit(1)

    # Locate source files for each module
    module_files = {}
    missing = []
    for mod in modules:
        path = find_module_file(project_dir, mod)
        if path:
            module_files[mod] = path
        else:
            missing.append(mod)

    if missing:
        print(json.dumps({
            "status":     "error",
            "error_type": "modules_not_found",
            "missing":    missing,
            "message":    f"Could not find source files for modules: {missing}",
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    os.makedirs(output_dir, exist_ok=True)

    # Copy full project to output first, then overwrite compiled modules
    shutil.copytree(project_dir, output_dir, dirs_exist_ok=True)

    # Build extension definitions for setup.py
    ext_defs = []
    for mod, src in module_files.items():
        # Use forward slashes to avoid Windows escape issues in generated setup.py
        rel_path = os.path.relpath(src, project_dir).replace("\\", "/")
        ext_defs.append(f'    Extension("{mod}", ["{rel_path}"]),')

    setup_content = SETUP_TEMPLATE.format(
        extension_defs="\n".join(ext_defs),
        output_dir=output_dir.replace("\\", "/"),
    )

    setup_file = os.path.join(project_dir, "_cython_setup_temp.py")
    try:
        with open(setup_file, "w", encoding="utf-8") as f:
            f.write(setup_content)

        print(json.dumps({"status": "running",
                          "modules": modules,
                          "note": "Compiling modules to C extensions..."}), flush=True)

        r = subprocess.run(
            [sys.executable, setup_file],
            capture_output=True,
            text=True,
            cwd=project_dir,
        )
    finally:
        if os.path.exists(setup_file):
            os.remove(setup_file)
        # Clean Cython temp build
        temp_build = os.path.join(project_dir, "cython_build_temp")
        if os.path.exists(temp_build):
            shutil.rmtree(temp_build, ignore_errors=True)

    if r.returncode != 0:
        fix = "Ensure Cython and a C compiler are installed. See references/common-errors.md."
        if "cl.exe" in r.stderr or "visual" in r.stderr.lower():
            fix = "Install Visual C++ Build Tools on Windows."
        elif "gcc" in r.stderr.lower():
            fix = "Install gcc: sudo apt install build-essential"
        print(json.dumps({
            "status":     "error",
            "error_type": "cython_compile_error",
            "fix":        fix,
            "stderr":     r.stderr.strip()[-500:],
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    # Remove original .py files that were compiled
    removed = []
    for mod, src in module_files.items():
        out_src = os.path.join(output_dir, os.path.relpath(src, project_dir))
        if os.path.exists(out_src):
            os.remove(out_src)
            removed.append(out_src)

    # Find compiled extensions
    compiled = []
    plat = platform.system()
    ext = ".pyd" if plat == "Windows" else ".so"
    for f in Path(output_dir).rglob(f"*{ext}"):
        compiled.append(str(f))

    print(json.dumps({
        "status":           "ok",
        "strategy":         "cython_partial",
        "output_dir":       output_dir,
        "compiled_modules": modules,
        "compiled_files":   compiled,
        "removed_sources":  removed,
        "note": (
            "Core modules compiled to C extensions. "
            "Use this output directory as --source-dir in generate_spec.py."
        ),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()