#!/usr/bin/env python3
"""Group similar root scripts, retain their old entry points, and render a report.

The similarity scan is created by ``pysimcheck.py``. This helper annotates that
JSON with the reviewed job families, optionally moves implementations under
``script_families/`` while leaving compatibility launchers at the old paths, and
writes a self-contained SVG overview.
"""

from __future__ import annotations

import argparse
from itertools import combinations
import json
import os
from pathlib import Path
import shutil
import xml.sax.saxutils as xml

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "tools" / "similarity.json"
SVG = ROOT / "tools" / "similarity.svg"
FAMILIES = (
    {
        "id": "package_consolidators",
        "title": "Python package-to-single-file consolidators",
        "summary": "Both collapse Python packages into a distributable single file.",
        "scripts": ["aziz.py", "consolidate.py"],
    },
    {
        "id": "unused_import_tools",
        "title": "Unused-import analyzers and removers",
        "summary": "Find, report, and/or remove unused Python imports.",
        "scripts": ["afk.py", "zfk.py", "unused_import_detector.py", "unused_import_remover.py"],
    },
    {
        "id": "import_movers",
        "title": "Python import movers/refactorers",
        "summary": "Refactor import statements and move imports between modules.",
        "scripts": ["mi3.py", "moveimports.py", "move_imports.py"],
    },
    {
        "id": "cron_explainers",
        "title": "Cron schedule explainers",
        "summary": "Parse/explain cron expressions and report upcoming run times.",
        "scripts": ["cron-explain.py", "cron_explain.py", "cronwhy.py"],
    },
    {
        "id": "environment_auditors",
        "title": "Environment-variable auditors",
        "summary": "Reconcile environment/dotenv usage and configuration files.",
        "scripts": ["env-audit.py", "env_audit.py"],
    },
    {
        "id": "tree_sitter_cleaners",
        "title": "Tree-sitter source/comment cleaners",
        "summary": "Clean source comments and whitespace using Tree-sitter support.",
        "scripts": ["ts_cleaner.py", "tscleaner.py"],
    },
    {
        "id": "json_to_markdown",
        "title": "JSON-to-Markdown converters",
        "summary": "Render JSON data structures as Markdown tables/lists.",
        "scripts": ["json2md.py", "json-to-markdown.py"],
    },
    {
        "id": "xz_compression",
        "title": "XZ/LZMA compression toolkits",
        "summary": "Compress/decompress files and directories with XZ/LZMA formats.",
        "scripts": ["xztool.py", "xztools.py"],
    },
    {
        "id": "pypi_name_checkers",
        "title": "PyPI package-name checkers",
        "summary": "Check package-name availability and similarity on PyPI.",
        "scripts": ["check_pypi_name.py", "pkgname.py"],
    },
)


def _compatibility_launcher(filename: str, family_id: str) -> str:
    return f'''#!/data/data/com.termux/files/usr/bin/env python
"""Compatibility launcher for script_families/{family_id}/{filename}."""

from __future__ import annotations

from pathlib import Path
import runpy
import sys

_REPO = Path(__file__).resolve().parent
_IMPLEMENTATION = _REPO / "script_families" / {family_id!r} / {filename!r}
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

if __name__ == "__main__":
    runpy.run_path(str(_IMPLEMENTATION), run_name="__main__")
else:
    _namespace = runpy.run_path(str(_IMPLEMENTATION))
    globals().update({{key: value for key, value in _namespace.items() if not key.startswith("__")}})
'''


def apply_folderization() -> None:
    family_root = ROOT / "script_families"
    for family in FAMILIES:
        target_dir = family_root / family["id"]
        target_dir.mkdir(parents=True, exist_ok=True)
        for filename in family["scripts"]:
            source = ROOT / filename
            target = target_dir / filename
            if source.exists():
                if target.exists():
                    raise FileExistsError(f"Both original and grouped implementation exist: {source}, {target}")
                shutil.move(str(source), str(target))
            elif not target.exists():
                raise FileNotFoundError(f"Neither original nor grouped implementation exists: {filename}")
            launcher = source
            launcher.write_text(_compatibility_launcher(filename, family["id"]), encoding="utf-8")
            launcher.chmod(0o755)

    readme = [
        "# Similar script families",
        "",
        "The full implementations are grouped here by overlapping purpose. The original root-level",
        "filenames remain as compatibility launchers, so existing commands continue to work.",
        "",
        "| Family | Implementations | Purpose |",
        "|---|---|---|",
    ]
    for family in FAMILIES:
        files = ", ".join(f"`{family['id']}/{name}`" for name in family["scripts"])
        readme.append(f"| {family['title']} | {files} | {family['summary']} |")
    readme.extend(["", "Run a root-level launcher as before, or invoke an implementation directly.", ""])
    (family_root / "README.md").write_text("\n".join(readme), encoding="utf-8")


def enrich_report(report: dict[str, object]) -> list[dict[str, object]]:
    pairs = report.get("pairs", [])
    pair_map = {
        frozenset((pair["a"], pair["b"])): pair
        for pair in pairs
        if isinstance(pair, dict) and isinstance(pair.get("a"), str) and isinstance(pair.get("b"), str)
    }
    groups: list[dict[str, object]] = []
    for family in FAMILIES:
        evidence = []
        for a, b in combinations(family["scripts"], 2):
            pair = pair_map.get(frozenset((a, b)))
            if pair:
                evidence.append(
                    {
                        "a": a,
                        "b": b,
                        "verdict": pair.get("verdict"),
                        "token_jaccard": pair.get("token_jaccard"),
                        "shingle_jaccard": pair.get("shingle_jaccard"),
                        "minhash": pair.get("minhash"),
                        "simhash": pair.get("simhash"),
                    }
                )
        groups.append(
            {
                "id": family["id"],
                "title": family["title"],
                "summary": family["summary"],
                "scripts": family["scripts"],
                "implementation_dir": f"script_families/{family['id']}",
                "pairwise_evidence": evidence,
            }
        )
    report["folderization"] = {
        "root": "script_families/",
        "compatibility_launchers": True,
        "groups": groups,
    }
    return groups


def render_svg(report: dict[str, object], groups: list[dict[str, object]], output: Path) -> None:
    stats = report.get("stats", {})
    width = 1500
    row_heights = [90 + 30 * (len(group["pairwise_evidence"]) > 1) for group in groups]
    height = 88 + sum(row_heights) + 24
    esc = xml.escape
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<defs><style>",
        "text{font-family:system-ui,-apple-system,Segoe UI,sans-serif;fill:#e7edf7}.bg{fill:#0b1220}.card{fill:#131e30;stroke:#34445e;stroke-width:1.5}.chip{fill:#1b2a41;stroke:#49658e}.title{font-size:19px;font-weight:700}.sub{font-size:12px;fill:#aab8cf}.name{font-size:13px;font-weight:600}.score{font-size:11px;fill:#c7d2e4}.line{stroke:#6f94c8;stroke-width:1.2;opacity:.8}.accent{fill:#83d6c5}",
        "</style></defs>",
        f'<rect class="bg" width="{width}" height="{height}"/>',
        '<text x="30" y="34" class="title">Similar Python script families</text>',
        f'<text x="30" y="58" class="sub">{esc(str(stats.get("Total files analyzed", "?")))} files · {esc(str(stats.get("Pairs evaluated", "?")))} pairs evaluated · reviewed into {len(groups)} job families</text>',
    ]
    y = 78
    for family, row_height in zip(groups, row_heights):
        parts.append(f'<rect class="card" x="24" y="{y}" width="1452" height="{row_height - 8}" rx="10"/>')
        parts.append(f'<text class="title" x="42" y="{y + 27}">{esc(str(family["title"]))}</text>')
        parts.append(f'<text class="sub" x="42" y="{y + 47}">{esc(str(family["summary"]))}</text>')
        scripts = family["scripts"]
        chip_x = 42
        chip_y = y + 58
        for name in scripts:
            chip_w = max(150, min(260, 22 + len(name) * 8))
            if chip_x + chip_w > width - 45:
                chip_x = 42
                chip_y += 32
            parts.append(f'<rect class="chip" x="{chip_x}" y="{chip_y}" width="{chip_w}" height="25" rx="6"/>')
            parts.append(f'<text class="name" x="{chip_x + 10}" y="{chip_y + 17}">{esc(name)}</text>')
            chip_x += chip_w + 10
        evidence = family["pairwise_evidence"]
        if evidence:
            best = max(evidence, key=lambda item: float(item.get("shingle_jaccard") or 0))
            metrics = (
                f"strongest pair: {best['a']} ↔ {best['b']} · "
                f"tokens {float(best.get('token_jaccard') or 0):.2f} · "
                f"shingles {float(best.get('shingle_jaccard') or 0):.2f} · "
                f"MinHash {float(best.get('minhash') or 0):.2f}"
            )
            parts.append(f'<text class="score" x="1010" y="{y + 27}">{esc(metrics)}</text>')
        y += row_height
    parts.append("</svg>")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=REPORT)
    parser.add_argument("--svg", type=Path, default=SVG)
    parser.add_argument("--apply", action="store_true", help="move implementations and create root launchers")
    args = parser.parse_args()
    if args.apply:
        apply_folderization()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    groups = enrich_report(report)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    render_svg(report, groups, args.svg)
    print(f"Updated similarity groups in {args.report}")
    print(f"Rendered SVG overview to {args.svg}")
    if args.apply:
        print(f"Moved {sum(len(group['scripts']) for group in groups)} implementations under {ROOT / 'script_families'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
