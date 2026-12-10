"""bsparse: verified parsing of Japanese balance-sheet pages into structured tables."""
from __future__ import annotations

import json
from pathlib import Path

from .render import report_markdown, to_csv, to_markdown
from .tree import build
from .verify import verify

__version__ = "0.1.0"


def parse_pdf(pdf_path: str, page_index: int = 1) -> tuple[dict, dict]:
    """PDF page -> (canonical table, check report), using the PDF text layer."""
    from .textlayer import read_page
    table = build(read_page(pdf_path, page_index))
    return table, verify(table)


def write_outputs(table: dict, report: dict, out_dir: str, stem: str) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {
        f"{stem}.json": json.dumps(table, ensure_ascii=False, indent=1),
        f"{stem}.md": to_markdown(table, report),
        f"{stem}.csv": to_csv(table),
        f"{stem}.checks.json": json.dumps(report, ensure_ascii=False, indent=1),
        f"{stem}.checks.md": report_markdown(table, report),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8")
    return [out / n for n in files]
