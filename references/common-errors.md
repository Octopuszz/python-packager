# Common Errors and Fixes

## PyArmor

### `ModuleNotFoundError: No module named 'pyarmor_runtime'`
Cause: PyArmor runtime not bundled.
Fix: Ensure generate_spec.py detected pyarmor_runtime.
Verify: `find ./obfuscated -name 'pyarmor_runtime*'`

### `PermissionError: license is not for this platform`
Fix: Purchase correct platform license or use free-tier default mode.

### BCC mode: `error: command 'gcc' failed`
Windows: Install Visual C++ Build Tools
Linux: `sudo apt install build-essential`
macOS: `xcode-select --install`

### RFT mode fails
Fallback: use `--mode default`

## PyInstaller

### `RecursionError` during build
Add to top of entry file:
```python
import sys
sys.setrecursionlimit(5000)
```

### Icon format error
Run convert_icon.py. Never rename PNG→ICO directly.

### Missing DLL on Windows
Add to spec binaries:
```python
binaries=[('C:\\Windows\\System32\\vcruntime140.dll', '.')]
```

### AV software flags the exe
Known PyInstaller bootloader issue. Options:
1. Sign with code signing certificate
2. Submit to AV vendor for whitelisting
3. Use Nuitka (lower detection rate)

### Icon not showing in Windows Explorer
Icon cache issue, not a build error:
```cmd
taskkill /f /im explorer.exe && start explorer.exe
```

## Nuitka

### `patchelf is not installed` (Linux)
`sudo apt install patchelf`

### `fatal error: Python.h: No such file` (Linux)
`sudo apt install python3-dev`

### Nuitka + PyQt5 crashes on macOS
Don't use --onefile. Use --standalone + BUNDLE in spec.

## Cython

### `cannot import name 'xxx' from compiled module`
Cause: The .pyd/.so was built for different Python version.
Fix: Rebuild on the same Python version as target system.

### Module works in dev but crashes in dist/
Ensure compiled .pyd/.so files are in the correct subdirectory.