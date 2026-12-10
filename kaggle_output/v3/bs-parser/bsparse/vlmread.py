"""Reader B adapter: VLM table output (HTML, Markdown pipe table or OTSL) -> canonical table.

The VLM runs elsewhere (free Colab/Kaggle T4, an API, or Nebula's web UI); this module
only parses its text output, so it runs on CPU. VLM tables usually lose indentation,
so the hierarchy is rebuilt from labels (tree.build(use_levels=False)) unless the
labels keep leading spaces.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from .normalize import (UNIT_SCALE, parse_amendment, parse_amount, parse_date,
                        parse_statement, parse_unit, period_role, squeeze)

_INDENT = re.compile(r"^([\u3000\u00a0 ]*)")


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self._row, self._cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"text": "", "colspan": int(dict(attrs).get("colspan", 1) or 1)}
        elif tag == "br" and self._cell is not None:
            self._cell["text"] += " "

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append(self._cell["text"])
            self._row += [""] * (self._cell["colspan"] - 1)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.tables[-1].append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["text"] += data


def _html_grids(text: str) -> list[list[list[str]]]:
    p = _Tables()
    p.feed(text)
    return [t for t in p.tables if t]


def _markdown_grids(text: str) -> list[list[list[str]]]:
    grids, cur = [], []
    for line in text.splitlines():
        s = line.rstrip()
        if s.lstrip().startswith("|"):
            cells = [c for c in s.strip().strip("|").split("|")]
            if all(re.fullmatch(r"\s*:?-{2,}:?\s*", c) for c in cells):
                continue  # separator row
            cur.append([c.strip(" ") for c in cells])
        elif cur:
            grids.append(cur)
            cur = []
    if cur:
        grids.append(cur)
    return grids


def _otsl_grids(text: str) -> list[list[list[str]]]:
    if "<fcel>" not in text and "<ecel>" not in text:
        return []
    rows = []
    for line in text.split("<nl>"):
        cells = re.findall(r"<(fcel|ecel|lcel|ucel|xcel|ched|rhed|srow)>([^<]*)", line)
        if cells:
            rows.append(["" if tag in ("ecel", "lcel", "ucel", "xcel") else val.strip() for tag, val in cells])
    return [rows] if rows else []


def _best_grid(text: str) -> list[list[str]]:
    grids = _html_grids(text) + _markdown_grids(text) + _otsl_grids(text)
    if not grids:
        raise ValueError("no table found in VLM output")
    return max(grids, key=lambda g: sum(1 for r in g for c in r[1:] if parse_amount(c)))


def read_vlm_text(text: str, reader: str = "vlm") -> dict:
    """Parse VLM output text into the flat table format used by tree.build()."""
    grid = _best_grid(text)
    ncols = max(len(r) for r in grid) - 1
    is_value_row = [any(parse_amount(c) for c in r[1:]) for r in grid]
    first_val = is_value_row.index(True) if True in is_value_row else len(grid)
    # header rows: before the first value row, carrying dates / period words
    header_rows = [r for r in grid[:first_val]
                   if any(parse_date(c) or "会計年度" in squeeze(c) or "会計期間" in squeeze(c) for c in r)]
    columns = []
    for j in range(1, ncols + 1):
        h = " ".join(r[j] for r in header_rows if j < len(r) and r[j].strip())
        columns.append({"id": f"c{j}", "header_raw": h, "period_end": parse_date(h), "role": period_role(h)})

    rows = []
    for r in grid:
        if r in header_rows or not r or not r[0].strip():
            continue
        indent = _INDENT.match(r[0])[1]
        label = r[0].strip(" \u3000\u00a0")
        if squeeze(label) in ("科目", "勘定科目", "") or parse_unit(label):
            continue
        cells = {}
        for j in range(1, ncols + 1):
            raw = r[j] if j < len(r) else ""
            amt = parse_amount(raw) if raw.strip() else None
            if amt:
                cells[f"c{j}"] = amt
        rows.append({"label": label, "indent_chars": len(indent), "cells": cells})

    indents = sorted({r["indent_chars"] for r in rows})
    if len(indents) > 1:  # reader kept indentation -> use it
        for r in rows:
            r["level"] = indents.index(r["indent_chars"])
    for r in rows:
        r.pop("indent_chars")

    unit = parse_unit(text)
    title = next((ln for ln in text.splitlines() if parse_statement(ln)), None)
    meta = {"amendment": parse_amendment(text), "section_raw": None, "title_raw": title.strip() if title else None,
            "statement": parse_statement(title) if title else None, "unit_raw": unit,
            "unit_scale": UNIT_SCALE.get(unit) if unit else None, "currency": "JPY"}
    return {"schema": "bsparse/0.1", "source": {"reader": reader}, "meta": meta,
            "columns": columns, "rows": rows, "warnings": []}
