#!/usr/bin/env python3
"""
convert_icon.py
python-packager skill -- Step 3
Convert any image to the correct platform-native icon format.
Windows: .ico (multi-size)   macOS: .icns   Linux: .png
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile


ICO_SIZES  = [(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)]
ICNS_SIZES = [16, 32, 64, 128, 256, 512, 1024]


def convert_to_ico(input_path, output_path):
    from PIL import Image
    img = Image.open(input_path).convert("RGBA")
    img.save(output_path, format="ICO", sizes=ICO_SIZES)


def convert_to_icns_pillow(input_path, output_path):
    """Pillow fallback -- works on all platforms but lower quality on non-macOS."""
    from PIL import Image
    img = Image.open(input_path).convert("RGBA")
    img = img.resize((512, 512), Image.LANCZOS)
    img.save(output_path, format="ICNS")


def convert_to_icns_macos(input_path, output_path):
    """Use native macOS sips + iconutil for best quality .icns."""
    from PIL import Image

    iconset_dir = tempfile.mkdtemp(suffix=".iconset")
    try:
        img = Image.open(input_path).convert("RGBA")

        for s in ICNS_SIZES:
            resized = img.resize((s, s), Image.LANCZOS)
            resized.save(os.path.join(iconset_dir, f"icon_{s}x{s}.png"))
            if s <= 512:
                resized_2x = img.resize((s * 2, s * 2), Image.LANCZOS)
                resized_2x.save(os.path.join(iconset_dir, f"icon_{s}x{s}@2x.png"))

        r = subprocess.run(
            ["iconutil", "-c", "icns", iconset_dir, "-o", output_path],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            raise RuntimeError(r.stderr or "iconutil failed")
    finally:
        shutil.rmtree(iconset_dir, ignore_errors=True)


def convert_to_png(input_path, output_path, size=256):
    from PIL import Image
    img = Image.open(input_path).convert("RGBA")
    img = img.resize((size, size), Image.LANCZOS)
    img.save(output_path, format="PNG")


def main():
    parser = argparse.ArgumentParser(description="Convert image to platform-native icon format")
    parser.add_argument("--input",     required=True, help="Source image (PNG, JPG, SVG, etc.)")
    parser.add_argument("--output",    required=True, help="Output icon file path")
    parser.add_argument("--platform",  default="auto",
                        choices=["auto", "windows", "macos", "linux"],
                        help="Target platform (default: auto-detect)")
    parser.add_argument("--size",      default="256", help="PNG size in pixels (Linux only)")
    args = parser.parse_args()

    input_path  = os.path.abspath(args.input)
    output_path = os.path.abspath(args.output)

    if not os.path.isfile(input_path):
        print(json.dumps({"status": "error", "error_type": "input_not_found",
                          "message": f"Input file not found: {input_path}"}))
        sys.exit(1)

    # Resolve target platform
    target = args.platform
    if target == "auto":
        target = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}.get(
            platform.system(), "windows"
        )

    try:
        import PIL  # noqa: F401
    except ImportError:
        print(json.dumps({
            "status": "error",
            "error_type": "missing_pillow",
            "fix": "pip install pillow",
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    try:
        if target == "windows":
            # Ensure output has .ico extension
            if not output_path.endswith(".ico"):
                output_path = os.path.splitext(output_path)[0] + ".ico"
            convert_to_ico(input_path, output_path)
            fmt = "ico"

        elif target == "macos":
            if not output_path.endswith(".icns"):
                output_path = os.path.splitext(output_path)[0] + ".icns"
            if platform.system() == "Darwin" and shutil.which("iconutil"):
                convert_to_icns_macos(input_path, output_path)
            else:
                convert_to_icns_pillow(input_path, output_path)
            fmt = "icns"

        else:  # linux
            if not output_path.endswith(".png"):
                output_path = os.path.splitext(output_path)[0] + ".png"
            convert_to_png(input_path, output_path, size=int(args.size))
            fmt = "png"

    except Exception as e:
        print(json.dumps({
            "status": "error",
            "error_type": "conversion_failed",
            "message": str(e),
            "fix": "Ensure Pillow supports the input format: pip install pillow",
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    size_kb = round(os.path.getsize(output_path) / 1024, 1)
    print(json.dumps({
        "status":    "ok",
        "input":     input_path,
        "output":    output_path,
        "format":    fmt,
        "size_kb":   size_kb,
        "next_step": f"Use --icon {output_path} in generate_spec.py",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()