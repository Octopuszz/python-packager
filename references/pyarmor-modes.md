# PyArmor Modes Reference

## Mode Comparison

| Mode | Command Flag | License Needed | C Compiler | Protection | Speed |
|------|-------------|---------------|-----------|-----------|-------|
| default | (none) | Free | No | ★★★☆☆ | Fast |
| rft | --enable-rft | Basic+ | No | ★★★★☆ | Fast |
| bcc | --enable-bcc | Pro | Yes | ★★★★★ | Moderate |

## default mode
- Encrypts bytecode into a binary blob
- Python function objects still visible in memory at runtime
- Good enough for most commercial applications

## rft mode (Restrict Function Transform)
- Renames ALL identifiers: variables, functions, classes, arguments
- Makes decompiled code practically unreadable even if decrypted
- Recommended default for most projects

## bcc mode (Binary Code Conversion)
- Converts Python functions to C source, then compiles to machine code
- Strongest protection: no Python bytecode at all for protected functions
- Requires: Pro license + C compiler
- Not all Python constructs supported (complex generators, some decorators)

## Machine Binding
`--bind-device @machine` locks to current hardware fingerprint.
Uses: CPU ID, disk serial number, MAC address.
Warning: breaks if user replaces hardware.

## License Expiry
`--expired 2025-12-31` makes app refuse to run after date.
The check is done in the pyarmor_runtime C extension.