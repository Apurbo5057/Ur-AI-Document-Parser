"""One Markdown file showing what the pipeline produced, page by page, next to the answer key.

Usage: python kaggle_run/review_markdown.py RUN_DIR [OUT.md]       (default OUT: RUN_DIR/review.md)
RUN_DIR is a downloaded Kaggle run (kaggle kernels output ... -p RUN_DIR) or a folder holding
results/, data/gold/ and vlm_in/. For every page and reader: the page image, the verdict of the checks,
and the table as parsed, indented by the hierarchy the pipeline built. A cell or label that differs
from the answer key is in bold, with the key's value after it.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bsparse.align import align_rows, map_columns, same_cell, score  # noqa: E402
from bsparse.normalize import squeeze  # noqa: E402

READERS = {"textlayer": "Reader A · PDF text layer (CPU)",
           "paddleocr_vl_16": "Reader B · PaddleOCR-VL-1.6, official pipeline (3A)",
           "paddleocr_vl_16_tf32": "Reader B · PaddleOCR-VL-1.6 through transformers, whole page (3B)",
           "gemini": "Reader B · Gemini (3C)"}
GOLD = {"p1": "balance_sheet_after_correction_p1"}   # other pages: data/gold/<page>.gold.json


def load(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def table_md(pred: dict, gold: dict | None) -> list[str]:
    cols, byid = pred["columns"], {r["id"]: r for r in pred["rows"]}
    rows = dict(align_rows(pred, gold)) if gold else {}       # pred row index -> key row index
    cmap = map_columns(pred, gold) if gold else {}            # pred column -> key column
    out = ["| row | " + " | ".join(c.get("header_raw") or c["id"] for c in cols) + " |", "|---|" + "---:|" * len(cols)]
    for i, r in enumerate(pred["rows"]):
        depth, p = 0, r.get("parent")
        while p:
            depth, p = depth + 1, byid[p].get("parent")
        g = gold["rows"][rows[i]] if i in rows else None
        label = r["label"] or "(no label)"
        if gold and g is None:
            label = f"**{label}** (not in key)"
        elif g and squeeze(g["label"]) != squeeze(r["label"]):
            label = f"**{label}** (key: {g['label']})"
        cells = []
        for c in cols:
            mine, key = r["cells"].get(c["id"]), (g["cells"].get(cmap.get(c["id"])) if g else None)
            text = mine["text"].strip() if mine else ""
            if g and not same_cell(mine, key):
                text = f"**{text or 'missing'}** (key: {key['text'] if key else 'none'})"
            cells.append(text)
        out.append(f"| {'　' * depth}{label} | " + " | ".join(cells) + " |")
    if gold:
        lost = [g["label"] for j, g in enumerate(gold["rows"]) if j not in rows.values()]
        if lost:
            out.append(f"\nRows of the answer key missing here: {', '.join(lost)}")
    return out


def checks_md(rep: dict) -> list[str]:
    s, cov = rep["summary"]["arithmetic"], rep["coverage"]
    out = [f"**Checks: {rep['verdict']}.** {s.get('pass', 0)} identities hold, {s.get('fail', 0)} fail, "
           f"{s.get('skip', 0)} cannot be tested (a cell is missing); {cov['in_some_check']}/{cov['value_cells']} "
           f"numbers are in at least one identity; rounding: {rep['rounding']['mode_used']}."]
    notes = [f"{c['status']}: {c.get('explain') or c['id']}" + (f" (column {c['column']})" if c.get("column") else "")
             for c in rep["checks"] if c["status"] in ("fail", "warn") and c.get("type") != "sign"]
    out += [f"- {n}" for n in notes[:10]] + (["- ..."] if len(notes) > 10 else [])
    if rep["suspects"]:
        out.append("- cells to re-read first: " + "; ".join(f"{x['label']} [{x['column']}] {x['text']}" for x in rep["suspects"][:6]))
    return out


def main(run_dir: str, out_path: str | None = None) -> Path:
    root = Path(run_dir) / "bs-parser" if (Path(run_dir) / "bs-parser").is_dir() else Path(run_dir)
    out = Path(out_path or Path(run_dir) / "review.md")
    pages: dict[str, list] = {}
    if (root / "results/textlayer/balance_sheet_after_correction_p1.json").exists():
        pages["p1"] = [("textlayer", root / "results/textlayer/balance_sheet_after_correction_p1.json")]
    for name in READERS:
        for f in sorted((root / "results" / name).glob(f"{name}_*.json")) if name != "textlayer" else []:
            if not f.name.endswith(".checks.json"):
                pages.setdefault(f.stem[len(name) + 1:], []).append((name, f))
    summary, body = ["| page | reader | checks | numbers right | exact match |", "|---|---|---|---:|---|"], []
    for page, items in pages.items():
        gold_path = root / "data/gold" / f"{GOLD.get(page, page)}.gold.json"
        gold = load(gold_path) if gold_path.exists() else None
        body += [f"\n## {page}" + (f": {gold['source'].get('file', '')}" if gold else "")]
        if (img := root / "vlm_in" / f"{page}.png").exists():
            body.append(f'\n<img src="{os.path.relpath(img, out.parent).replace(os.sep, "/")}" width="720">')
        for name, f in items:
            pred, rep = load(f), load(str(f)[:-len(".json")] + ".checks.json")
            sc = score(pred, gold) if gold else None
            right = f"{sc['cells']['correct']}/{sc['cells']['gold']}" if sc else "no key"
            summary.append(f"| {page} | {READERS[name]} | {rep['verdict']} | {right} | {sc['page_exact_match'] if sc else '-'} |")
            body += [f"\n### {READERS[name]}", ""] + checks_md(rep) + [""] + table_md(pred, gold)
    head = ["# What the pipeline produced", "",
            "Bold = differs from the answer key (the key's value follows). Indentation = the row hierarchy the "
            "pipeline built. A page is `verified` only if every check passes and every number is in one.", ""]
    out.write_text("\n".join(head + summary + body) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    print("wrote", main(*sys.argv[1:3]))
