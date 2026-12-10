"""Reader A: the PDF text layer (no OCR, CPU only, exact characters).

Works from word geometry alone:
  * rows    = words whose vertical centres line up,
  * columns = places where the right edges of numbers line up (amounts are right-aligned),
  * levels  = distinct left edges of the row labels (indentation = hierarchy).
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass

import pdfplumber

from .normalize import (UNIT_SCALE, parse_amendment, parse_amount, parse_date,
                        parse_statement, parse_unit, period_role, squeeze)


@dataclass
class Tok:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float

    @property
    def yc(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def xc(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def bbox(self) -> list[float]:
        return [round(self.x0, 1), round(self.top, 1), round(self.x1, 1), round(self.bottom, 1)]


def _group_lines(toks: list[Tok], tol: float) -> list[list[Tok]]:
    lines: list[list[Tok]] = []
    for t in sorted(toks, key=lambda t: (t.yc, t.x0)):
        if lines and abs(t.yc - statistics.fmean(x.yc for x in lines[-1])) <= tol:
            lines[-1].append(t)
        else:
            lines.append([t])
    return [sorted(line, key=lambda t: t.x0) for line in lines]


def _merge_signs(line: list[Tok]) -> list[Tok]:
    """pdfplumber often splits '△' from its digits; glue them back together."""
    out: list[Tok] = []
    for t in line:
        prev = out[-1] if out else None
        if prev and squeeze(prev.text) in ("△", "▲", "▵", "▴", "∆", "Δ") and t.x0 - prev.x1 < 3 and parse_amount(t.text):
            out[-1] = Tok(prev.text + t.text, prev.x0, t.x1, min(prev.top, t.top), max(prev.bottom, t.bottom))
        else:
            out.append(t)
    return out


def _clusters(values: list[float], gap: float) -> list[list[float]]:
    groups: list[list[float]] = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= gap:
            groups[-1].append(v)
        else:
            groups.append([v])
    return groups


def _text(toks: list[Tok]) -> str:
    out = ""
    for t in toks:
        if out and out[-1].isascii() and out[-1].isalnum() and t.text[:1].isascii() and t.text[:1].isalnum():
            out += " "
        out += t.text
    return out


def read_page(pdf_path: str, page_index: int = 1) -> dict:
    """Return a flat, un-typed table (rows with labels, indent levels and cells)."""
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_index - 1]
        width, height = float(page.width), float(page.height)
        words = page.extract_words()
        strokes = [(o["x0"], o["x1"], o["top"]) for o in page.rects + page.lines
                   if o["bottom"] - o["top"] < 2.5 and o["x1"] - o["x0"] > 3]
    toks = [Tok(w["text"], w["x0"], w["x1"], w["top"], w["bottom"]) for w in words]
    if not toks:
        raise ValueError("no text layer on this page (scanned?) - use an image reader instead")
    h = statistics.median(t.bottom - t.top for t in toks)
    lines = [_merge_signs(line) for line in _group_lines(toks, tol=0.4 * h)]
    warnings: list[str] = []

    # 1. value columns: right edges of amounts that line up on many rows
    num_x1 = [t.x1 for line in lines for t in line if parse_amount(t.text)]
    groups = _clusters(num_x1, gap=15)
    biggest = max(len(g) for g in groups)
    col_right = [statistics.median(g) for g in groups if len(g) >= max(3, 0.25 * biggest)]
    if not col_right:
        raise ValueError("no numeric columns found")

    def col_of(t: Tok) -> int | None:
        if not parse_amount(t.text):
            return None
        j = min(range(len(col_right)), key=lambda k: abs(t.x1 - col_right[k]))
        return j if abs(t.x1 - col_right[j]) <= 12 else None

    has_val = [any(col_of(t) is not None for t in line) for line in lines]
    first_val = has_val.index(True)
    last_val = len(has_val) - 1 - has_val[::-1].index(True)

    # 2. header block: period headers sit just above the body
    hdr = [i for i in range(first_val)
           if parse_date(_text(lines[i])) or any(k in squeeze(_text(lines[i])) for k in ("会計年度", "会計期間", "事業年度"))]
    unit_line = next((i for i in range(first_val) if parse_unit(_text(lines[i]))), None)
    body_start = max(hdr) + 1 if hdr else (unit_line + 1 if unit_line is not None else first_val)
    body = lines[body_start:last_val + 1]

    # 3. body rows: label tokens on the left, amounts in their column
    raw_rows = []
    for line in body:
        cells, label_toks = {}, []
        for t in line:
            j = col_of(t)
            if j is None:
                label_toks.append(t)
            elif f"c{j + 1}" in cells:
                warnings.append(f"two values in one cell near y={t.top:.0f}: {t.text}")
            else:
                cells[f"c{j + 1}"] = {**parse_amount(t.text), "bbox": t.bbox}
        raw_rows.append((label_toks, cells))
    label_right = max((t.x1 for lt, _ in raw_rows for t in lt), default=0)

    # 3b. wrapped labels: a label-only line directly followed by a values-only line
    rows = []
    for label_toks, cells in raw_rows:
        if rows and not label_toks and cells and not rows[-1]["cells"]:
            rows[-1]["cells"] = cells
            continue
        if not label_toks:
            warnings.append(f"values without a label: {cells}")
            continue
        rows.append({
            "label": _text(label_toks),
            "x0": round(min(t.x0 for t in label_toks), 1),
            "bbox": [round(min(t.x0 for t in label_toks), 1), round(min(t.top for t in label_toks), 1),
                     round(max(t.x1 for t in label_toks), 1), round(max(t.bottom for t in label_toks), 1)],
            "cells": cells,
        })

    # 3c. short underlines under a single number (correction notices underline changed figures;
    #     full-width table rules are much wider than the number, so they are ignored)
    for r in rows:
        for cell in r["cells"].values():
            x0, _, x1, bottom = cell["bbox"]
            w = x1 - x0
            for sx0, sx1, stop in strokes:
                overlap = min(x1, sx1) - max(x0, sx0)
                if 0 <= stop - bottom <= 3 and overlap >= 0.8 * w and (sx1 - sx0) <= w + 6:
                    cell["underlined"] = True

    # 4. indent levels from label left edges
    levels = [statistics.fmean(g) for g in _clusters([r["x0"] for r in rows], gap=3)]
    for r in rows:
        r["level"] = min(range(len(levels)), key=lambda k: abs(r["x0"] - levels[k]))

    # 5. column headers: header words belong to the column whose span holds their centre
    def col_span(j: int) -> tuple[float, float]:
        left = col_right[j - 1] + 6 if j > 0 else label_right + 10
        return left, col_right[j] + 6

    columns = []
    for j in range(len(col_right)):
        lo, hi = col_span(j)
        parts = [_text([t for t in lines[i] if lo < t.xc <= hi]) for i in hdr]
        header = " ".join(p for p in parts if p)
        columns.append({"id": f"c{j + 1}", "header_raw": header, "period_end": parse_date(header),
                        "role": period_role(header), "x_right": round(col_right[j], 1)})

    # 6. page metadata from the lines above the body (and a page label like "- 4 -")
    meta_lines = [_text(lines[i]) for i in range(body_start) if i not in hdr]
    unit = next((parse_unit(s) for s in meta_lines if parse_unit(s)), None)
    title = next((s for s in meta_lines if parse_statement(s)), None)
    page_label = next((squeeze(_text(l)).strip("-") for l in lines[:body_start] + lines[last_val + 1:]
                       if squeeze(_text(l)).strip("-").isdigit() and squeeze(_text(l)).startswith("-")), None)
    meta = {
        "amendment": next((parse_amendment(s) for s in meta_lines if parse_amendment(s)), None),
        "section_raw": next((s for s in meta_lines if s != title and not parse_unit(s)
                             and not parse_amendment(s) and not squeeze(s).strip("-").isdigit()), None),
        "title_raw": title,
        "statement": parse_statement(title) if title else None,
        "unit_raw": unit,
        "unit_scale": UNIT_SCALE.get(unit) if unit else None,
        "currency": "JPY",
    }
    marked = [{"label": r["label"], "column": cid, "text": c["text"]}
              for r in rows for cid, c in r["cells"].items() if c.get("underlined")]
    meta["underlined_cells"] = marked
    if marked and meta["amendment"] == "after_correction":
        meta["underline_meaning"] = "corrected figures (訂正箇所)"
    return {
        "schema": "bsparse/0.1",
        "source": {"file": str(pdf_path).split("/")[-1], "page_index": page_index, "page_label": page_label,
                   "page_size": [round(width, 1), round(height, 1)], "reader": "pdf-text-layer",
                   "bbox_units": "PDF points, origin top-left"},
        "meta": meta,
        "columns": columns,
        "rows": rows,
        "warnings": warnings,
    }
