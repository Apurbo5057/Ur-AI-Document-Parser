"""Answer keys from each filing's own inline XBRL: the balance sheet exactly as the company tagged it.

  python benchmark/xbrl_key.py DATA_DIR OUT_DIR

For every DATA_DIR/xbrl/<doc>.zip: the balance-sheet file in XBRLData/Attachment (the attachment with
貸借対照表 or 財政状態計算書 and many tagged numbers) becomes a canonical table: labels, indent levels from
the label's left margin, every tagged number with its sign (△ is printed outside the tag), '－' as nil,
columns from the XBRL contexts. The PDF DATA_DIR/pdf/<doc>.pdf is used only to find which page prints
which rows, never for a value. Writes OUT_DIR/<doc>_p<N>.gold.json per page and OUT_DIR/pages.json.
A page is expected to state only the header facts it prints (a continuation page has no title).
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bsparse.normalize import (NIL_TOKENS, UNIT_SCALE, parse_date, parse_statement,  # noqa: E402
                               parse_unit, squeeze)
from bsparse.tree import build  # noqa: E402

_NUM = re.compile(r"\d{1,3}(?:,\d{3})+|\d+")
_DATES = re.compile(r"(?:(?:明治|大正|昭和|平成|令和)(?:元|\d{1,2})|(?<!\d)\d{4})年\d{1,2}月\d{1,2}日")


def _px(style: str | None, prop: str) -> float:
    m = re.search(rf"{prop}:\s*(-?[\d.]+)(px|pt)", style or "")
    return (float(m[1]) * (96 / 72 if m[2] == "pt" else 1)) if m else 0.0


class _Rows(HTMLParser):
    """Table rows of the statement; per cell its text, the tagged numbers in it and its left text edge."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell, self.fact = [], None, None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.row = []
        elif tag == "td" and self.row is not None:
            span = re.match(r"\d+", a.get("colspan") or "1")
            self.cell = {"text": "", "facts": [], "x": _px(a.get("style"), "padding-left"), "p": False,
                         "span": int(span[0]) if span else 1}
        elif self.cell is not None and tag == "p" and not self.cell["p"]:   # first paragraph: the label's margin
            self.cell["p"] = True
            s = a.get("style")
            self.cell["x"] += _px(s, "margin-left") + _px(s, "padding-left") + _px(s, "text-indent")
        elif self.cell is not None and tag == "ix:nonfraction":
            self.fact = {"context": a.get("contextref"), "negative": a.get("sign") == "-",
                         "nil": a.get("xsi:nil") == "true", "text": ""}
        elif self.cell is not None and tag == "br":
            self.cell["text"] += " "

    def handle_endtag(self, tag):
        if tag == "ix:nonfraction" and self.fact is not None:
            self.cell["facts"].append(self.fact)
            self.fact = None
        elif tag == "td" and self.cell is not None:
            self.row.append(self.cell)
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"] += data
        if self.fact is not None:
            self.fact["text"] += data


class _Folder:
    """An XBRL zip that was unpacked on upload (Kaggle unpacks archives), read the same way."""

    def __init__(self, root: Path):
        self.root = root

    def namelist(self) -> list[str]:
        return [p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()]

    def read(self, name: str) -> bytes:
        return (self.root / name).read_bytes()


def balance_sheet_file(z) -> tuple[str, str]:
    for name in sorted(n for n in z.namelist() if "/Attachment/" in n and n.endswith("ixbrl.htm")):
        text = z.read(name).decode("utf-8", "replace")
        if ("貸借対照表" in text or "財政状態計算書" in text) and text.count("<ix:nonFraction") > 20:
            return name, text
    raise ValueError("no balance sheet in the XBRL attachments")


def _cell(td: dict) -> dict | None:
    shown = re.sub(r"\s+", " ", td["text"]).strip()
    if td["facts"]:
        f = td["facts"][0]
        digits = re.sub(r"\D", "", f["text"])
        if f["nil"] or not digits:
            return {"text": shown or "－", "value": None, "nil": True, "negative": False}
        v = int(digits)
        return {"text": shown, "value": -v if f["negative"] else v, "nil": False, "negative": f["negative"]}
    return {"text": shown, "value": None, "nil": True, "negative": False} if squeeze(shown) in NIL_TOKENS else None


def statement_key(zip_path: Path) -> dict:
    """The whole balance sheet as one canonical table (all pages)."""
    z = zipfile.ZipFile(zip_path) if zip_path.is_file() else _Folder(zip_path)
    name, html = balance_sheet_file(z)
    # one context block at a time: a pattern spanning blocks would pair an id with the next block's date
    instants = {}
    for cid, body in re.findall(r'<xbrli:context id="([^"]+)">(.*?)</xbrli:context>', html, re.S):
        if m := re.search(r"<xbrli:instant>([^<]+)</xbrli:instant>", body):
            instants[cid] = m[1].strip()
    p = _Rows()
    p.feed(html)
    for row in p.rows:                               # grid column where each cell starts, colspans counted:
        col = 0                                      # some filers indent a label by empty cells before it
        for td in row:
            td["col"], col = col, col + td["span"]
    starts = {}                                      # grid column of each period's numbers
    for row in p.rows:
        for td in row:
            for f in td["facts"]:
                if f["context"] in instants:
                    starts.setdefault(f["context"], td["col"])
    contexts = sorted(starts, key=starts.get)        # columns left to right
    first_value = min(starts.values())
    columns = [{"id": f"c{j + 1}", "context": c, "period_end": instants[c], "header_raw": "", "role": None}
               for j, c in enumerate(contexts)]

    def column_of(td: dict) -> str:                  # by the number's period, else the nearest period column
        ctx = td["facts"][0]["context"] if td["facts"] and td["facts"][0]["context"] in starts else \
            min(contexts, key=lambda c: abs(starts[c] - td["col"]))
        return f"c{contexts.index(ctx) + 1}"

    def text(td: dict) -> str:
        return re.sub(r"\s+", " ", td["text"]).strip()

    rows = []
    for row in p.rows:
        label_tds = [td for td in row if td["col"] < first_value and not td["facts"] and text(td)]
        value_tds = [td for td in row if td["col"] >= first_value or td["facts"]]
        if not label_tds:                            # a heading row: the column headings
            for td in value_tds:
                if text(td) and not td["facts"] and not parse_unit(text(td)):
                    col = columns[int(column_of(td)[1:]) - 1]
                    col["header_raw"] = f"{col['header_raw']} {text(td)}".strip()
            continue
        label = " ".join(text(td) for td in label_tds)
        cells = {column_of(td): c for td in value_tds if (c := _cell(td)) is not None}
        if not cells and (squeeze(label) in ("科目", "勘定科目") or parse_unit(label) or parse_statement(label)):
            continue                                 # stub heading, unit line or title inside the table
        rows.append({"label": label, "x": label_tds[0]["col"] * 1000 + label_tds[0]["x"], "cells": cells})
    xs = []
    for x in sorted({r["x"] for r in rows}):         # indent levels: distinct left margins, 3 px apart
        if not xs or x - xs[-1][-1] > 3:
            xs.append([x])
        else:
            xs[-1].append(x)
    for r in rows:
        r["level"] = next(i for i, g in enumerate(xs) if g[0] <= r["x"] <= g[-1])
    visible = re.sub(r"<[^>]+>", " ", html[html.find("<body"):])
    title = next((ln.strip() for ln in visible.splitlines() if parse_statement(ln)), None)
    scales = re.findall(r'<ix:nonFraction[^>]*\bscale="(\d+)"', html)
    unit = parse_unit(visible) or {"0": "円", "3": "千円", "6": "百万円"}.get(max(set(scales), key=scales.count) if scales else "")
    return {"schema": "bsparse/0.1",
            "source": {"file": zip_path.name, "xbrl_file": Path(name).name, "reader": "filer inline XBRL"},
            "meta": {"amendment": None, "section_raw": None, "title_raw": title, "statement": parse_statement(title or ""),
                     "unit_raw": unit, "unit_scale": UNIT_SCALE.get(unit) if unit else None, "currency": "JPY"},
            "columns": columns, "rows": rows, "warnings": []}


def page_texts(pdf_path: Path) -> list[str]:
    with pdfplumber.open(pdf_path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


def split_pages(key: dict, texts: list[str]) -> list[tuple[int, list[dict]]]:
    """Which page prints which rows. A row scores 2 on a page that prints its label right before its first
    number, 1 on a page that prints the number, 0 otherwise; rows keep their order across pages (the
    monotone assignment with the highest score). The label test keeps 資産合計 on the page that prints it,
    not on the next one, where 負債純資産合計 repeats the same number."""
    flat = [squeeze(t) for t in texts]
    numbers = [set(_NUM.findall(t)) for t in flat]

    def first(r):
        c = next((c for c in r["cells"].values() if not c["nil"]), None)
        return f"{abs(c['value']):,}" if c else None

    def mark(r, v, j):
        label = re.escape(squeeze(r["label"]))
        if re.search(rf"(?<![぀-ヿ㐀-鿿A-Za-z]){label}[△▲\-]?{re.escape(v or '')}", flat[j]):
            return 2
        return 1 if v and v in numbers[j] else 0
    vals = [first(r) for r in key["rows"]]
    hits = [sum(v in s for v in vals if v) for s in numbers]
    if not any(hits):
        raise ValueError("no PDF page prints this balance sheet")
    best = max(range(len(texts)), key=lambda i: hits[i])
    pages = [i for i in range(len(texts)) if hits[i] >= max(3, 0.2 * hits[best])]
    pages = [i for i in pages if abs(i - best) <= len(pages)]           # one run of pages around the best one
    score = [[mark(r, v, pg) for pg in pages] for r, v in zip(key["rows"], vals)]
    n, m = len(vals), len(pages)
    dp = [[0] * m for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(m):
            dp[i][j] = max(dp[i - 1][:j + 1]) + score[i - 1][j]
    j, assign = max(range(m), key=lambda k: (dp[n][k], k)), [0] * n
    for i in range(n, 0, -1):                        # walk back: rows keep their order across pages; on a tie
        assign[i - 1] = j                            # the later page wins, so headings without numbers stay
        if i > 1:                                    # with the rows printed under them
            j = max(range(j + 1), key=lambda k: (dp[i - 1][k], k))
    return [(pages[j] + 1, [r for r, a in zip(key["rows"], assign) if a == j]) for j in range(m)
            if any(a == j for a in assign)]


def page_key(key: dict, rows: list[dict], text: str, doc: str, page: int) -> dict:
    """The key for one page: its rows, and only the header facts this page prints."""
    lines = text.splitlines()
    meta = dict(key["meta"])
    if not any(parse_statement(ln) for ln in lines):
        meta.update(title_raw=None, statement=None)
    unit = meta.get("unit_raw")                      # printed as 「（単位：百万円）」 or, on some pages, 「百万円」 per column
    if not unit or not (parse_unit(text) or (unit != "円" and unit in squeeze(text))):
        meta.update(unit_raw=None, unit_scale=None)
    printed = {parse_date(d) for d in _DATES.findall(squeeze(text))}   # a heading line often prints both dates
    columns =[{**c, "period_end": c["period_end"] if c["period_end"] in printed else None} for c in key["columns"]]
    table = build({**key, "meta": meta, "columns": columns,
                   "rows": [{k: v for k, v in r.items() if k != "x"} for r in rows], "warnings": []})
    table["source"] = {**key["source"], "pdf_page": page}
    table["provenance"] = {"status": f"answer key for TDnet document {doc}, PDF page {page}",
                           "method": "values, signs and columns from the filer's inline XBRL (benchmark/xbrl_key.py); "
                                     "the PDF text only locates the page that prints each row",
                           "independence": "made by no reader and by no model"}
    return table


def main(data_dir: str, out_dir: str) -> None:
    data, out = Path(data_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pages, failed = [], {}
    for zp in sorted(p for p in (data / "xbrl").iterdir() if p.suffix == ".zip" or p.is_dir()):
        doc = zp.stem if zp.is_file() else zp.name
        try:
            key = statement_key(zp)
            texts = page_texts(data / "pdf" / f"{doc}.pdf")
            split = split_pages(key, texts)
        except Exception as e:
            failed[doc] = f"{type(e).__name__}: {e}"
            continue
        for k, (page, rows) in enumerate(split):
            table = page_key(key, rows, texts[page - 1], doc, page)
            path = out / f"{doc}_p{page}.gold.json"
            path.write_text(json.dumps(table, ensure_ascii=False, indent=1), encoding="utf-8")
            pages.append({"doc": doc, "page": page, "key": path.name, "part": k + 1, "parts": len(split),
                          "rows": len(rows), "numbers": sum(not c["nil"] for r in rows for c in r["cells"].values())})
    (out / "pages.json").write_text(json.dumps({"pages": pages, "failed": failed}, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print(f"{len(pages)} pages from {len({p['doc'] for p in pages})} documents; failed: {failed}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
