#!/data/data/com.termux/files/usr/bin/env python
"""Compatibility launcher for script_families/unused_import_tools/unused_import_detector.py."""

from __future__ import annotations

from pathlib import Path
import runpy
import sys

_REPO = Path(__file__).resolve().parent
_IMPLEMENTATION = _REPO / "script_families" / 'unused_import_tools' / 'unused_import_detector.py'
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

if __name__ == "__main__":
    runpy.run_path(str(_IMPLEMENTATION), run_name="__main__")
else:
    _namespace = runpy.run_path(str(_IMPLEMENTATION))
    globals().update({key: value for key, value in _namespace.items() if not key.startswith("__")})
