"""Reader B adapter: VLM table output (HTML, Markdown pipe table or OTSL) -> canonical table.

The VLM runs elsewhere (free Colab/Kaggle T4, an API, or Nebula's web UI); this module
only parses its text output, so it runs on CPU. VLM tables usually lose indentation,
so the hierarchy is rebuilt from labels (tree.build(use_levels=False)) unless the
labels keep leading spaces or sit in nested label columns.

Spanning cells are laid out on a grid, so a two-level column heading (法人マーケット over
部門 / 不動産事業 / ...) gives each column its full heading path. A column without numbers
between the number columns (for example footnote markers ①②) is dropped; its markers
are kept as notes on the number to their right.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from .normalize import (UNIT_SCALE, era_of, parse_amendment, parse_amount, parse_date,
                        parse_statement, parse_unit, period_role, split_notes, squeeze)

_INDENT = re.compile(r"^([　  ]*)")
_NUMBERS = re.compile(r"\d{1,3}(?:,\s?\d{3})+")   # a row of amounts is data, not a column heading


def _span(value: str | None) -> int:
    m = re.match(r"\d+", value or "")
    return max(1, int(m[0])) if m else 1


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self._row, self._cell = [], None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"text": "", "colspan": _span(a.get("colspan")), "rowspan": _span(a.get("rowspan"))}
        elif tag == "br" and self._cell is not None:
            self._cell["text"] += " "

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.tables[-1].append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["text"] += data


def _layout(rows: list[list[dict]]) -> list[list[tuple[str, bool]]]:
    """Grid positions hold (text, is_origin): a cell spanning several rows or columns fills all
    of them, and only its top-left position is its origin."""
    grid, below = [], {}
    for r, cells in enumerate(rows):
        line, queue = [], list(cells)
        while queue or (r, len(line)) in below:
            if (r, len(line)) in below:
                line.append(below.pop((r, len(line))))
                continue
            cell, c = queue.pop(0), len(line)
            for dc in range(cell["colspan"]):
                line.append((cell["text"], dc == 0))
                for dr in range(1, cell["rowspan"]):
                    below[(r + dr, c + dc)] = (cell["text"], False)
        grid.append(line)
    return grid


def _html_grids(text: str) -> list[list[list[tuple[str, bool]]]]:
    p = _Tables()
    p.feed(text)
    return [_layout(t) for t in p.tables if t]


def _markdown_grids(text: str) -> list[list[list[tuple[str, bool]]]]:
    grids, cur = [], []
    for line in text.splitlines():
        s = line.rstrip()
        if s.lstrip().startswith("|"):
            cells = [c for c in s.strip().strip("|").split("|")]
            if all(re.fullmatch(r"\s*:?-{2,}:?\s*", c) for c in cells):
                continue  # separator row
            cur.append([(c.strip(" "), True) for c in cells])
        elif cur:
            grids.append(cur)
            cur = []
    if cur:
        grids.append(cur)
    return grids


def _otsl_grids(text: str) -> list[list[list[tuple[str, bool]]]]:
    if "<fcel>" not in text and "<ecel>" not in text:
        return []
    rows = []
    for line in text.split("<nl>"):
        row = []
        for tag, val in re.findall(r"<(fcel|ecel|lcel|ucel|xcel|ched|rhed|srow)>([^<]*)", line):
            if tag == "lcel" and row:                                  # merged with the cell on its left
                row.append((row[-1][0], False))
            elif tag in ("ucel", "xcel") and rows and len(rows[-1]) > len(row):   # merged with the cell above
                row.append((rows[-1][len(row)][0], False))
            else:
                row.append(("" if tag in ("ecel", "lcel", "ucel", "xcel") else val.strip(), True))
        if row:
            rows.append(row)
    return [rows] if rows else []


def _best_grid(text: str) -> list[list[tuple[str, bool]]]:
    grids = _html_grids(text) + _markdown_grids(text) + _otsl_grids(text)
    if not grids:
        raise ValueError("no table found in VLM output")
    best = max(grids, key=lambda g: sum(1 for row in g for t, origin in row if origin and parse_amount(t)))
    width = max(len(r) for r in best)
    # some readers write line breaks inside a cell as the two characters "\n"
    return [[(t.replace("\\n", " "), o) for t, o in r] + [("", True)] * (width - len(r)) for r in best]


def _outside_tables(text: str) -> list[str]:
    text = re.sub(r"(?is)<table.*?</table>", "\n", text)
    return [ln.strip() for ln in text.splitlines()
            if ln.strip() and not ln.lstrip().startswith("|") and "<fcel>" not in ln and "<ecel>" not in ln]


def read_vlm_text(text: str, reader: str = "vlm") -> dict:
    """Parse VLM output text into the flat table format used by tree.build()."""
    grid = _best_grid(text)
    width = len(grid[0])
    amount = [[bool(origin and parse_amount(t)) for t, origin in row] for row in grid]

    def is_numeric(j: int) -> bool:
        filled = [i for i, row in enumerate(grid) if row[j][1] and row[j][0].strip()]
        n = sum(amount[i][j] for i in filled)
        return n >= 1 and n >= 0.5 * len(filled)
    numeric = [j for j in range(width) if is_numeric(j)]
    if not numeric:
        raise ValueError("no column of numbers in VLM table")
    first_val = next(i for i in range(len(grid)) if any(amount[i][j] for j in numeric))

    def is_heading(i: int) -> bool:          # names the number columns (not a title or unit line spanning them)
        texts = {t.strip() for t, _ in grid[i][numeric[0]:] if t.strip()}
        return bool(texts) and not any(_NUMBERS.search(t) for t in texts) and \
            not all(parse_unit(t) or parse_statement(t) or parse_amendment(t) for t in texts)
    heading_rows = [i for i in range(first_val) if is_heading(i)]

    def is_label(j: int) -> bool:            # left of the numbers, with real text (not only markers like ①)
        return any(o and split_notes(t)[0].strip() for i, row in enumerate(grid) if i not in heading_rows
                   for t, o in [row[j]])
    label_cols = [j for j in range(numeric[0]) if is_label(j)]

    columns, era = [], None
    for j in numeric:
        path = []
        for i in heading_rows:
            t = grid[i][j][0].strip()
            if t and (not path or path[-1] != t):
                path.append(t)
        heading = " ".join(path)
        era = era_of(heading) or era         # '明治15年12月', then '16年12月' in the same era
        columns.append({"id": f"c{len(columns) + 1}", "header_raw": heading, "header_path": path,
                        "period_end": parse_date(heading, era), "role": period_role(heading)})

    def cells_of(row: list[tuple[str, bool]]) -> dict:
        cells, notes = {}, []
        for j in range(width):
            t, origin = row[j]
            if not origin or j in label_cols:
                continue
            if j in numeric:
                amt = parse_amount(t) if t.strip() else None
                if amt:
                    if notes:                # markers printed in their own column, left of the number
                        amt["notes"] = notes + amt.get("notes", [])
                    cells[f"c{numeric.index(j) + 1}"] = amt
                notes = []
            else:
                notes += split_notes(t)[1]
        return cells

    rows, warnings, top = [], [], (label_cols[0] if label_cols else 0, 0)
    for i, row in enumerate(grid):
        if i in heading_rows:
            continue
        labels = [(j, row[j][0]) for j in label_cols if row[j][1] and row[j][0].strip()]
        has_value = any(amount[i][j] for j in numeric)
        if not labels:  # numbers are never dropped: keep the row and let the checks flag it
            inside = [row[j][0].strip() for j in range(numeric[0], width) if row[j][1] and row[j][0].strip()]
            if inside and not parse_amount(inside[0]) and split_notes(inside[0])[0].strip():
                # the label sits in a number column: a cell the reader spanned over the rows above pushed
                # this row to the right (Kaggle run 5); re-align its numbers from the first number column
                values = [a for a in map(parse_amount, inside[1:]) if a][:len(numeric)]
                rows.append({"label": inside[0], "indent_key": top, "cells": {f"c{k + 1}": a for k, a in enumerate(values)}})
                warnings.append(f"table row {i}: label {inside[0]!r} found in a number column; "
                                f"its {len(values)} numbers re-aligned from the first number column")
            elif has_value:
                rows.append({"label": "", "indent_key": top, "cells": cells_of(row)})
                warnings.append(f"table row {i}: numbers without a label")
            continue
        indent = _INDENT.match(labels[0][1])[1]
        label = " ".join(t.strip(" 　 ") for _, t in labels)
        if squeeze(label) in ("科目", "勘定科目", "") or (not has_value and (
                parse_unit(label) or parse_statement(label) or parse_amendment(label))):
            continue                         # a stub heading, or the page title / unit line inside the table
        rows.append({"label": label, "indent_key": (labels[0][0], len(indent)), "cells": cells_of(row)})

    keys = sorted({r["indent_key"] for r in rows})
    if len(keys) > 1:  # reader kept indentation (leading spaces or nested label columns) -> use it
        for r in rows:
            r["level"] = keys.index(r["indent_key"])
    for r in rows:
        r.pop("indent_key")

    unit = parse_unit(text)
    title = next((ln for ln in text.splitlines() if parse_statement(ln)), None)
    period = next((ln for ln in _outside_tables(text) if parse_date(ln)), None) \
        if not any(c["period_end"] for c in columns) else None
    meta = {"amendment": parse_amendment(text), "section_raw": None, "title_raw": title.strip() if title else None,
            "statement": parse_statement(title) if title else None, "unit_raw": unit,
            "unit_scale": UNIT_SCALE.get(unit) if unit else None, "currency": "JPY",
            "period_raw": period, "period_end": parse_date(period) if period else None}
    return {"schema": "bsparse/0.1", "source": {"reader": reader}, "meta": meta,
            "columns": columns, "rows": rows, "warnings": warnings}
