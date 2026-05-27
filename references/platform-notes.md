# Platform-Specific Packaging Notes

## Windows

### Icon
- Must be .ico format with multi-size (16, 32, 48, 64, 128, 256px)
- Never rename PNG → ICO. Use convert_icon.py.

### Code Signing (optional but recommended)
1. Purchase EV Code Signing Certificate (~$200–400/year)
2. `signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /f cert.p12 /p pass AppName.exe`
3. Eliminates SmartScreen "Unknown Publisher" warning

### UPX Compression
PyInstaller uses UPX by default. Disable if AV flags it:
Add `upx=False` in EXE() section of spec file.

## macOS

### Icon
- Must be .icns format
- Best quality: use convert_icon.py on macOS (uses native iconutil)

### Code Signing + Notarization (required for distribution)
```bash
# Sign
codesign --deep --force --verify --verbose \
  --sign "Developer ID Application: Your Name (TEAMID)" \
  dist/AppName.app

# Notarize
xcrun notarytool submit dist/AppName.zip \
  --apple-id your@email.com \
  --team-id TEAMID \
  --password app-specific-password \
  --wait

# Staple
xcrun stapler staple dist/AppName.app
```

### Apple Silicon
- Native arm64: `--target-arch arm64`
- Intel compat: `--target-arch x86_64`
- Universal (runs on both): `--target-arch universal2`

### Avoid --onefile on macOS
- Slow cold-start (extraction to /tmp on every launch)
- Codesigning complications
- Prefer folder mode + BUNDLE → .app

## Linux

### No Universal Binary
Build on the target distro (Ubuntu 20.04 ≠ Ubuntu 22.04 for GLIBC compatibility).
For broad compatibility: build on oldest supported distro (e.g., Ubuntu 20.04 LTS).

### AppImage (alternative to --onefile)
```bash
pip install python-appimage
python-appimage build app -l manylinux2014_x86_64 myapp/
```
Produces a self-contained .AppImage that runs on most Linux distros.

### Desktop Icon
Linux binary icon embedding has no standard.
Create a .desktop file for proper desktop integration:
```ini
[Desktop Entry]
Name=MyApp
Exec=/opt/myapp/myapp
Icon=/opt/myapp/icon.png
Type=Application
Categories=Utility;
```