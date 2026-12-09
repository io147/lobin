#!/usr/bin/env python3
"""Compile every Python file directly in the repository root.

Run with Python 3.11 to check root scripts against the project's supported
interpreter without creating ``__pycache__`` files.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    if sys.version_info[:2] != (3, 11):
        print("Run this check with Python 3.11.", file=sys.stderr)
        return 2

    files = sorted(ROOT.glob("*.py"))
    failures: list[tuple[Path, Exception]] = []
    for path in files:
        try:
            compile(path.read_bytes(), str(path), "exec")
        except (OSError, SyntaxError, ValueError) as exc:
            failures.append((path, exc))

    print(f"Python {sys.version_info.major}.{sys.version_info.minor}: {len(files)} root files checked")
    for path, exc in failures:
        print(f"{path.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
    print(f"Compile failures: {len(failures)}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
