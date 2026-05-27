name: python-packager
description: |
  Python code obfuscation and packaging skill. Auto-invoke when user mentions:
  "obfuscate python", "protect source code", "hide python code", "混淆打包",
  "python混淆", "代码保护", "防止反编译", "pyarmor", "nuitka compile",
  "pack executable", "build exe with protection", "pyinstaller obfuscate",
  "protect IP", "source code protection", "prevent decompile", "打包成exe",
  "生成可执行文件", "代码混淆", "加密打包".
  Handles full workflow: analyze → choose obfuscation strategy → obfuscate →
  convert icon → generate spec → package → verify. Supports Windows/macOS/Linux,
  multiple obfuscation tools (PyArmor default/rft/bcc, Nuitka, Cython partial),
  and PyInstaller packaging backend.
metadata:
  version: 1.0.0
  category: security-build
  tags: [python, obfuscation, packaging, pyarmor, nuitka, pyinstaller, protection]
---

# Python Obfuscator + Packager Skill

## CRITICAL: Read Before Doing Anything

This skill runs a **deterministic pipeline**. Do NOT skip steps or reorder them.
Every decision is driven by script output — never guess or infer from code.

**Pipeline (always in this order):**
```
check_deps → analyze_project → choose_packages
    → choose_strategy → [convert_icon] → [obfuscate] → generate_spec → build → verify
```

**Strategy-specific paths:**
```
PyArmor:  [convert_icon] → obfuscate_pyarmor → generate_spec → build → verify
Nuitka:   [convert_icon] → obfuscate_nuitka (produces exe directly) → verify
Cython:   [convert_icon] → obfuscate_cython → generate_spec → build → verify
```

The variable `${SKILL_ROOT}` refers to the directory containing this SKILL.md file.

---

## Step 0: Check Dependencies

```bash
python ${SKILL_ROOT}/scripts/check_deps.py
```

Read the JSON output. If `ready` is false or `missing_required` is non-empty:
- Show the user what needs to be installed
- Show `install_hints` from output
- Ask user to confirm before installing
- Do NOT proceed until all required tools are installed

Required tools: `pyinstaller`, `pillow`
Optional by strategy: `pyarmor`, `nuitka`, `cython`

---

## Step 1: Analyze Project

```bash
python ${SKILL_ROOT}/scripts/analyze_project.py --path <PROJECT_DIR>
```

**Show the full JSON output to the user and confirm:**
- Is `entry_point` correct?
- Is `recommended_strategy` acceptable?
- Are there any `warnings` to address?

Do NOT proceed until user confirms.

Key output fields:
- `entry_point`: detected main file (ask user if null)
- `recommended_strategy`: one of `pyarmor` | `nuitka` | `cython_partial` | `bytecode_only`
- `recommended_pyarmor_mode`: `default` | `rft` | `bcc`
- `has_icon`: whether an icon was found
- `icon_path`: icon file path (may need conversion)
- `warnings`: list of issues to address

---

## Step 1.5: Choose Packaging Scope

```bash
python ${SKILL_ROOT}/scripts/choose_packages.py \
  --path <PROJECT_DIR> \
  --entry <ENTRY_POINT>
```

**Show the directory listing to the user and ask:**
1. Which directories should be packaged with the main program?
   - `source` dirs → will be obfuscated (if obfuscation is enabled)
   - `resource` dirs → will be added as data files (--add-data)
   - `test` dirs → excluded by default
2. Should the code be obfuscated? (yes/no)

If user says **no obfuscation**, skip Step 4 entirely and use raw source in generate_spec.

Pass user choices to subsequent steps:
- `--include-dirs` → directories to obfuscate (passed to obfuscate_*.py)
- Resource dirs → passed as `--add-data` to generate_spec.py

---

## Step 2: Choose Obfuscation Strategy

Use `recommended_strategy` from Step 1. Explain tradeoffs to user:

| Strategy | Protection | Build Speed | Use Case |
|----------|-----------|-------------|----------|
| `pyarmor` | ★★★★☆ | Fast (seconds) | General apps, license control, large projects |
| `nuitka` | ★★★★★ | Very slow (minutes-hours) | Max protection, perf-critical, small projects |
| `cython_partial` | ★★★☆☆ | Moderate | Protect core logic only |
| `bytecode_only` | ★★☆☆☆ | Instant | Minimal protection only |

**Auto-selection rules (apply unless user overrides):**
- `total_py_files > 50` → `pyarmor` (Nuitka too slow)
- Needs expire date / machine binding → MUST use `pyarmor`
- PyQt5/6 or PySide6 on macOS → `pyarmor` (Nuitka+Qt+macOS fragile)
- Linux server, no GUI, small project → `nuitka`
- Default → `pyarmor`

**For PyArmor, also confirm mode:**
- `default`: basic bytecode encryption, fastest (Free tier)
- `rft`: renames all identifiers + encrypts (requires Basic license)
- `bcc`: compiles to C machine code (requires Pro license + C compiler — **Irreversible**)

**License detection rule:**
- If user has no license or says "free" → force `--mode default`
- If user has Basic → allow `default` or `rft`
- If user has Pro/Group/CI → allow all modes including `bcc`

Ask user: "Do you have a PyArmor license? (free/basic/pro)"

---

## Step 3: Handle Icon (if needed — runs BEFORE obfuscation)

If `has_icon` is true but format is wrong, OR user provides an image:

```bash
python ${SKILL_ROOT}/scripts/convert_icon.py \
  --input <IMAGE_PATH> \
  --output myicon.ico \
  --platform auto
```

**NEVER** rename image files to change extension. Always use this script.

Platform requirements:
- Windows: `.ico` (multi-size, 16/32/48/64/128/256px)
- macOS: `.icns`
- Linux: `.png` (desktop icon managed by .desktop file, not embedded in binary)

---

## Step 4: Obfuscate

### PyArmor mode
```bash
python ${SKILL_ROOT}/scripts/obfuscate_pyarmor.py \
  --project-dir <PROJECT_DIR> \
  --entry <ENTRY_FILE> \
  --license <free|basic|pro|group|ci> \
  --mode <default|rft|bcc> \
  --output ./obfuscated \
  [--include-dirs dir1,dir2,...] \
  [--bind-machine] \
  [--expire-date YYYY-MM-DD]
```

Check output JSON:
- `status` must be `ok`
- `has_pyarmor_runtime` must be `true` — if false, re-run
- Note the `obfuscated_entry` path for Step 6

### Nuitka mode
```bash
python ${SKILL_ROOT}/scripts/obfuscate_nuitka.py \
  --entry <ENTRY_FILE> \
  --output ./nuitka_build \
  [--onefile] \
  [--noconsole] \
  [--icon <ICON_PATH>] \
  [--app-name <NAME>]
```

**Nuitka produces the final executable directly (acts as compiler + packager).**
After Nuitka mode succeeds, **skip generate_spec and build**, go to verify:
```bash
python ${SKILL_ROOT}/scripts/verify_build.py \
  --app-name <NAME> \
  --strategy nuitka \
  --exe-path <path from nuitka output JSON "executable" field> \
  --skip-launch
```

### Cython partial mode
```bash
python ${SKILL_ROOT}/scripts/obfuscate_cython.py \
  --project-dir <PROJECT_DIR> \
  --modules <comma-separated-module-names> \
  --output ./cython_build
```

After Cython mode, use the cython_build output as `--source-dir` in Step 5.

---

## Step 5: Generate Spec File (PyArmor / Cython path — skip for Nuitka)

```bash
python ${SKILL_ROOT}/scripts/generate_spec.py \
  --entry <OBFUSCATED_ENTRY> \
  --name <APP_NAME> \
  --source-dir ./obfuscated \
  --output ./build.spec \
  [--icon <ICON_PATH>] \
  [--onefile true] \
  [--noconsole true] \
  [--strategy pyarmor] \
  [--add-data "src/assets:assets"] \
  [--add-data "resources:resources"]
```

**Show the generated spec content to user and wait for confirmation before building.**

Critical: `generate_spec.py` auto-detects `pyarmor_runtime` and adds it to `datas`.
If `pyarmor_runtime_found` is false in output, re-check the obfuscated directory.
Pass resource directories from Step 1.5 as `--add-data` entries.

---

## Step 6: Build (PyArmor / Cython path — skip for Nuitka)

```bash
python ${SKILL_ROOT}/scripts/build.py \
  --spec ./build.spec \
  --clean
```

If build fails, read `error_type` from JSON output and follow the fix:

| error_type | Action |
|------------|--------|
| `missing_module` | Add module to hiddenimports, re-run generate_spec.py |
| `icon_format_wrong` | Re-run convert_icon.py |
| `recursion_error` | Add `sys.setrecursionlimit(5000)` to entry file |
| `missing_dll` | Add DLL to binaries in spec (see references/common-errors.md) |
| `memory_error` | Build without --onefile |
| `unknown_error` | Check full output, consult references/common-errors.md |

---

## Step 7: Verify Output (ALL strategies must pass this)

```bash
# PyArmor / Cython path:
python ${SKILL_ROOT}/scripts/verify_build.py \
  --dist-path ./dist \
  --app-name <APP_NAME> \
  --strategy <pyarmor|cython_partial>

# Nuitka path:
python ${SKILL_ROOT}/scripts/verify_build.py \
  --app-name <APP_NAME> \
  --strategy nuitka \
  --exe-path <NUITKA_OUTPUT_EXE>
```

**This is a hard gate. If any check fails, do NOT deliver the build to the user.**

Critical checks:
- `source_leaked: false` — NO .py files in bundle (security critical)
- `executable_found: true`
- `pyarmor_runtime_present: true` (PyArmor only)
- `overall: PASS`

If `source_leaked` is true → obfuscation step failed, restart from Step 4.

---

## User Confirmation Checkpoints

**PAUSE and show output to user at these points:**
1. After `analyze_project.py` → confirm entry point and strategy
2. After `choose_packages.py` → confirm directories to include and obfuscation choice
3. After strategy + mode selection → confirm obfuscation options
4. After `generate_spec.py` → show full spec before building
5. After `verify_build.py` → report artifact path, size, and security checks

---

## Platform-Specific Notes

### Windows
- Icon: `.ico`, must include 256×256px minimum
- PyArmor BCC requires Visual C++ Build Tools
- After build: AV software may flag the exe (PyInstaller known issue) — inform user
- Path with spaces: wrap all paths in double quotes

### macOS
- Icon: `.icns` required
- Nuitka requires: `xcode-select --install`
- PyArmor BCC requires: `brew install gcc`
- `--onefile` on macOS: NOT recommended (slow startup, codesign issues)
- Apple Silicon: use `--target-arch=arm64|x86_64|universal2` with Nuitka
- Distribution: may need codesign + notarization (see references/macos-notarize.md)

### Linux
- No universal binary; build on target distro
- Nuitka `--onefile` requires: `sudo apt install patchelf`
- Icon: PNG, managed via `.desktop` file (not embedded in ELF)

---

## NEVER DO

- ❌ Skip `analyze_project.py` and guess the entry point
- ❌ Run `pyarmor pack` directly (bypasses spec control)
- ❌ Bundle non-obfuscated `.py` source alongside obfuscated files
- ❌ Use `--onefile` with PyArmor on macOS without testing first
- ❌ Rename image files to `.ico` / `.icns` without using `convert_icon.py`
- ❌ Proceed if `verify_build.py` reports `source_leaked: true`
- ❌ Mix Nuitka-compiled modules with PyArmor-obfuscated modules in the same build
- ❌ Skip the user confirmation checkpoints

---

## Reference Files

For detailed information, load these files as needed:
- `references/strategy-guide.md` — detailed strategy comparison and decision tree
- `references/common-errors.md` — error solutions
- `references/pyarmor-modes.md` — PyArmor mode details
- `references/platform-notes.md` — platform-specific details