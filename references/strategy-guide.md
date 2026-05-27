# Obfuscation Strategy Guide

## Protection Level Comparison

| Tool | Technique | Reversible? | Build Time | Compatibility |
|------|-----------|-------------|------------|---------------|
| None + PyInstaller | .pyc bytecode | Easily (uncompyle6) | Fast | Perfect |
| PyArmor default | Encrypted bytecode + C runtime | Hard | Fast | Excellent |
| PyArmor RFT | Identifier renaming + encryption | Very hard | Fast | Very good |
| PyArmor BCC | Functions → C machine code | Practically irreversible | Moderate | Good |
| Nuitka | Python → C++ → machine code | Practically irreversible | Very slow | Good |
| Cython partial | Core modules → .pyd/.so | Hard | Moderate | Good |

## When to use PyArmor

- Large codebase (>50 files) — Nuitka would take hours
- Needs license control: expire date, machine binding
- Quick iteration / CI pipeline
- GUI applications (PyQt, Tkinter, etc.)

### PyArmor Modes
- **default**: Encrypts bytecode. Fast. Works on free tier. (Reversible with effort)
- **rft**: Renames all identifiers + encrypts. Needs Basic license. (Reversible with significant effort)
- **bcc**: Compiles to C machine code. Needs Pro license + C compiler. (Irreversible)

### PyArmor License Tiers (v8+)

| License | Price | Available Modes | Irreversible Obfuscation |
|---------|-------|-----------------|--------------------------|
| Free | $0 | default | ❌ No |
| Basic | ~$56/year | default + (Big Script / Mix String) | ❌ No |
| Pro | ~$112/year | default + RFT + **BCC / rft / FLY** | ✅ Yes (BCC mode) |
| Group | Custom | default + RFT + BCC / FLY | ✅ Yes (BCC mode) |
| CI | Custom | default + RFT + BCC / FLY | ✅ Yes (BCC mode) |

**Mode capabilities by license:**

```
Free:   
Basic:   Big Script / Mix String only
Pro:     Big Script / Mix String  +  BCC / RFT / FLY mode
Group:   Big Script / Mix String  +  BCC / RFT / FLY mode
CI:      Big Script / Mix String  +  BCC / RFT / FLY mode
```

**Key rule:** Only Pro and above can achieve **Irreversible Obfuscation** via BCC mode.
Free/Basic modes encrypt bytecode but are theoretically reversible with enough effort.

### PyArmor Mode Selection Logic
1. If `--license free` → force `--mode default`
2. If `--license basic` → allow `default` or `rft`
3. If `--license pro|group|ci` → allow all modes including `bcc`
4. Default behavior (no license specified) → assume **free**, use `--mode default`

## When to use Nuitka

- Maximum protection required
- Performance matters (2–5× speedup vs Python)
- Server-side Linux headless apps
- Small/medium projects (<30 files)

### Nuitka Build Times
- Small (5–10 files): 2–5 min
- Medium (20–50 files): 10–30 min
- Large (100+ files): 1–3 hours

## When to use Cython partial

- Protect ONLY business-critical logic (crypto, algorithms, licensing)
- Distribute as Python package (not standalone exe)
- Want to keep most code maintainable as Python

## PyArmor + PyInstaller data flow
Project Source
│
▼ obfuscate_pyarmor.py
obfuscated/
├── main.py ← obfuscated (unreadable)
├── utils/ ← recursively obfuscated
└── pyarmor_runtime/ ← MUST be bundled (critical)
│
▼ generate_spec.py
build.spec ← pyarmor_runtime auto-added to datas
│
▼ build.py (pyinstaller)
dist/AppName.exe
│
▼ verify_build.py
✓ source_leaked: false
✓ pyarmor_runtime_present: true
✓ overall: PASS

text

## Security Reality Check

Obfuscation raises reverse engineering cost but is not a guarantee:
- Memory dump at runtime can extract decrypted bytecode
- Binary patching can bypass license checks
- Dynamic analysis (frida, x64dbg) can trace execution

For highly sensitive logic: prefer server-side APIs over client-side code.
