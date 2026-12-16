
#!/usr/bin/env python3
"""Cross-language canonical-form parity.

Runs the Rust and Python validators over the shared corpus with --canonical,
then compares the parsed canonical JSON of every accepted action.
Requires `cargo build -p ascend-contracts` first.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "parity" / "corpus.jsonl"

# Windows executables use .exe; Linux/macOS executables do not.
RUST_BIN = ROOT / "target" / "debug" / (
    "ascend-validate.exe" if os.name == "nt" else "ascend-validate"
)


def run(cmd: list[str]) -> list:
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)

    if proc.returncode != 0:
        print(
            f"error: {' '.join(cmd)} exited {proc.returncode}\n{proc.stderr}",
            file=sys.stderr,
        )
        raise SystemExit(1)

    return [
        json.loads(line)
        for line in proc.stdout.splitlines()
        if line.strip()
    ]


def main() -> int:
    if not RUST_BIN.exists():
        print(
            f"error: {RUST_BIN} missing — run: cargo build -p ascend-contracts",
            file=sys.stderr,
        )
        return 1

    rust = run([
        str(RUST_BIN),
        str(CORPUS),
        "--canonical",
    ])

    py = run([
        sys.executable,
        str(ROOT / "tools" / "validate_actions.py"),
        str(CORPUS),
        "--canonical",
        "--engine",
        "pydantic",
    ])

    if len(rust) != len(py):
        print(
            f"canonical parity: FAILED rust accepted {len(rust)}, "
            f"python accepted {len(py)}"
        )
        return 1

    for i, (r, p) in enumerate(zip(rust, py)):
        if r != p:
            print(f"canonical parity: FAILED at accepted action #{i + 1}")
            print(f"  rust:   {json.dumps(r, sort_keys=True)}")
            print(f"  python: {json.dumps(p, sort_keys=True)}")
            return 1

    print(
        f"canonical parity: OK "
        f"({len(rust)} accepted actions identical across Rust/Python)"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
