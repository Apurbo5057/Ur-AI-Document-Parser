"""JSON is the canonical output; Markdown, CSV and the check report are views of it."""
from __future__ import annotations

import csv
import io

from .normalize import squeeze


def _col_title(col: dict) -> str:
    name = squeeze(col.get("header_raw") or col["id"]).split("(")[0]
    return f"{name} ({col['period_end']})" if col.get("period_end") else name


def to_markdown(table: dict, report: dict | None = None) -> str:
    meta, cols = table["meta"], table["columns"]
    out = []
    if meta.get("amendment"):
        out.append(f"({meta['amendment'].replace('_', ' ')})  ")
    if meta.get("title_raw"):
        out.append(f"**{meta['title_raw']}**  ")
    out.append(f"Unit: {meta.get('unit_raw')} · statement: {meta.get('statement')}\n")
    out.append("| 科目 | English (unofficial) | " + " | ".join(_col_title(c) for c in cols) + " |")
    out.append("|---|---|" + "---:|" * len(cols))
    for r in table["rows"]:
        indent = "\u3000" * r.get("level", 0) if r.get("level") is not None else ""
        vals = [r["cells"][c["id"]]["text"] if c["id"] in r["cells"] else "" for c in cols]
        out.append(f"| {indent}{r['label']} | {r.get('label_en') or ''} | " + " | ".join(vals) + " |")
    if meta.get("underlined_cells"):
        titles = {c["id"]: _col_title(c) for c in cols}
        what = meta.get("underline_meaning", "underlined in the source")
        out.append(f"\nUnderlined in the source ({what}): "
                   + "; ".join(f"{u['label']} [{titles[u['column']]}] {u['text']}" for u in meta["underlined_cells"]))
    if report:
        s = report["summary"]["arithmetic"]
        out.append(f"\nChecks: {s.get('pass', 0)} arithmetic identities pass, {s.get('fail', 0)} fail "
                   f"(rounding mode: {report['rounding']['mode_used']}); verdict: **{report['verdict']}**.")
    return "\n".join(out) + "\n"


def to_csv(table: dict) -> str:
    cols = table["columns"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["row_id", "level", "kind", "parent", "path", "label", "label_en", "unit"]
               + [f"value_{c.get('period_end') or c['id']}" for c in cols])
    unit = table["meta"].get("unit_raw")
    for r in table["rows"]:
        vals = []
        for c in cols:
            cell = r["cells"].get(c["id"])
            vals.append("" if cell is None or cell["nil"] else cell["value"])
        w.writerow([r["id"], r.get("level"), r["kind"], r.get("parent") or "", r["path"], r["label"],
                    r.get("label_en") or "", unit] + vals)
    return buf.getvalue()


def report_markdown(table: dict, report: dict) -> str:
    byid = {r["id"]: r for r in table["rows"]}
    rnd = report["rounding"]
    src = table.get("source", {})
    name = src.get("file") or src.get("reader") or "table"
    page = src.get("page_label") or src.get("page_index") or "?"
    out = [f"# Check report: {name} (page {page}, reader {src.get('reader', '?')})\n",
           f"Verdict: **{report['verdict']}**  ",
           f"Rounding mode: `{rnd['mode_used']}` (inferred: `{rnd['inferred']}`, log-likelihood {rnd['log_likelihood']})  ",
           f"Coverage: {report['coverage']['in_some_check']}/{report['coverage']['value_cells']} value cells "
           f"take part in at least one arithmetic check  ",
           f"Summary: {report['summary']}\n",
           "| check | column | printed | sum of lines | gap | possible gaps | status |",
           "|---|---|---:|---:|---:|---|---|"]
    arithmetic = ("sum", "net", "grand", "discovered", "discovered_across")
    for c in report["checks"]:
        if c.get("type") in arithmetic:
            what = c["explain"] if c["type"].startswith("discovered") else f"{c['type']}: {byid[c['target']]['label']}"
            where = byid[c["row"]]["label"] if c.get("row") else c["column"]   # checks across columns run per row
            out.append(f"| {what} | {where} | {c.get('printed', '')} | {c.get('sum', '')} | "
                       f"{c.get('gap', '')} | {c.get('allowed', '')} | {c['status']} |")
    other = [c for c in report["checks"] if c.get("type") not in arithmetic and c["status"] != "pass"]
    if other:
        out.append("\nOther findings:\n")
        out += [f"- {c['id']}: {c['status']} {c.get('explain', '')}" for c in other]
    if report["suspects"]:
        out.append("\nCells to re-read first:\n")
        out += [f"- {s['label']} [{s['column']}] = {s['text']}" for s in report["suspects"]]
    return "\n".join(out) + "\n"
