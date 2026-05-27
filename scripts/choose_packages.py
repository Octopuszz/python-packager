#!/usr/bin/env python3
"""
choose_packages.py
python-packager skill — Step 1.5
Let user choose which directories to package and whether to obfuscate.
Run after analyze_project.py, before obfuscation step.
"""
import argparse
import json
import os
import sys
from pathlib import Path


SKIP_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", ".env",
    "node_modules", ".mypy_cache", "dist", "build",
    ".tox", ".pytest_cache", "htmlcov", "obfuscated",
    ".idea", ".vscode", "eggs", "*.egg-info",
}


def scan_project_dirs(project_path: str) -> list:
    """List top-level directories and categorize them."""
    dirs = []
    for item in sorted(Path(project_path).iterdir()):
        if not item.is_dir():
            continue
        name = item.name
        if name in SKIP_DIRS or name.startswith("."):
            continue

        # Count .py files in this directory
        py_count = sum(1 for _ in item.rglob("*.py"))
        total_files = sum(1 for _ in item.rglob("*") if _.is_file())

        dirs.append({
            "name": name,
            "path": str(item),
            "py_files": py_count,
            "total_files": total_files,
            "has_init": (item / "__init__.py").exists(),
            "category": categorize_dir(name, py_count, total_files),
        })
    return dirs


def categorize_dir(name: str, py_count: int, total_files: int) -> str:
    """Heuristic categorization for display."""
    resource_names = {"assets", "static", "templates", "resources", "data",
                      "config", "configs", "media", "images", "fonts", "docs"}
    test_names = {"tests", "test", "testing", "spec", "specs"}

    if name.lower() in resource_names:
        return "resource"
    if name.lower() in test_names:
        return "test"
    if py_count > 0:
        return "source"
    return "data"


def scan_top_level_files(project_path: str, entry_point: str) -> list:
    """List top-level non-entry .py files."""
    files = []
    entry_name = os.path.basename(entry_point) if entry_point else ""
    for f in sorted(Path(project_path).iterdir()):
        if f.is_file() and f.suffix == ".py" and f.name != entry_name:
            files.append({"name": f.name, "path": str(f)})
    return files


def main():
    parser = argparse.ArgumentParser(
        description="Scan project structure for user to choose packaging scope")
    parser.add_argument("--path", required=True, help="Project root directory")
    parser.add_argument("--entry", default=None, help="Entry point file (from analyze_project)")
    parser.add_argument("--include-dirs", default=None,
                        help="Pre-selected directories to include (comma-separated)")
    parser.add_argument("--exclude-dirs", default=None,
                        help="Directories to exclude (comma-separated)")
    parser.add_argument("--obfuscate", default=None, choices=["yes", "no"],
                        help="Whether to obfuscate (if not set, asks user)")
    args = parser.parse_args()

    project_path = os.path.abspath(args.path)
    if not os.path.isdir(project_path):
        print(json.dumps({"status": "error", "error_type": "path_not_found",
                          "message": f"Directory not found: {project_path}"}))
        sys.exit(1)

    dirs = scan_project_dirs(project_path)
    top_py_files = scan_top_level_files(project_path, args.entry)

    # Apply pre-selections if provided
    selected_dirs = []
    if args.include_dirs:
        selected_dirs = [d.strip() for d in args.include_dirs.split(",")]
    else:
        # Default: include all source directories (has .py files)
        selected_dirs = [d["name"] for d in dirs if d["category"] == "source"]

    excluded_dirs = []
    if args.exclude_dirs:
        excluded_dirs = [d.strip() for d in args.exclude_dirs.split(",")]

    # Filter out excluded
    final_dirs = [d for d in selected_dirs if d not in excluded_dirs]

    # Separate resource dirs (these go to --add-data, not obfuscation)
    resource_dirs = [d["name"] for d in dirs if d["category"] == "resource"]
    test_dirs = [d["name"] for d in dirs if d["category"] == "test"]

    result = {
        "status": "ok",
        "project_path": project_path,
        "entry_point": args.entry,
        "all_directories": dirs,
        "top_level_py_files": top_py_files,
        "recommended_include": final_dirs,
        "recommended_resource_dirs": resource_dirs,
        "recommended_exclude": test_dirs,
        "obfuscate": args.obfuscate,
        "instructions": {
            "source_dirs": "These directories contain Python code and will be obfuscated (if obfuscation enabled)",
            "resource_dirs": "These directories contain non-code files and will be added as --add-data",
            "test_dirs": "These directories are test code and should NOT be packaged",
        },
    }

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
