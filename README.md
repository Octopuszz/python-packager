# python-packager

A Claude Code skill for obfuscating and packaging Python applications into standalone executables.

## Features

- **Multi-strategy obfuscation**: PyArmor (default/rft/bcc), Nuitka (compile to C), Cython (partial)
- **PyArmor license awareness**: Auto-validates mode against license tier (Free/Basic/Pro/Group/CI)
- **Cross-platform**: Windows (.exe), macOS (.app), Linux (ELF)
- **Icon conversion**: Auto-converts PNG/JPG/SVG → .ico/.icns
- **Security verification**: Detects source code leaks in final bundle
- **Deterministic pipeline**: Every step outputs structured JSON for agent consumption

## Pipeline

```
check_deps → analyze_project → choose_packages → choose_strategy
    → [convert_icon] → [obfuscate] → generate_spec → build → verify
```

| Strategy | Flow |
|----------|------|
| PyArmor | obfuscate → generate_spec → build → verify |
| Nuitka | obfuscate (produces exe directly) → verify |
| Cython | obfuscate → generate_spec → build → verify |

## Requirements

- Python 3.9+
- PyInstaller (required)
- Pillow (required for icon conversion)
- PyArmor / Nuitka / Cython (optional, based on chosen strategy)

## Usage

Install as a skill in Claude Code or VS Code Copilot. The agent auto-invokes when user mentions keywords like:

> "混淆打包", "obfuscate python", "打包成exe", "protect source code", "pyarmor", "nuitka compile"

## PyArmor License Tiers

| License | Modes Available | Irreversible |
|---------|----------------|:------------:|
| Free | default | ❌ |
| Basic | default | ❌ |
| Pro+ | default, rft, bcc | ✅ |

## License

MIT
