"""Make the report's figures from the committed outputs, so nothing in them is typed by hand.

  python docs/report/make_figures.py

The page Ur AI sent (data/sample/balance_sheet_after_correction.pdf), from results/sample_page/ (the parser's
output and check report) and results/overlay_misread.png (the check overlay):
  page_full.png      the page's whole table, from the amendment label down to 資産合計
  sample_table.tex   every row the parser produced: level as indentation, signed values, kind; the cells the
                     page underlines as corrected are underlined
  sample_checks.tex  every sum on the page: the gap between the printed total and its printed parts, and the
                     gaps that the inferred rounding allows
  output_row.tex     the JSON record of one indented row (減価償却累計額 under 建物及び構築物), verbatim
  overlay_crop.png   the property-plant-and-equipment block of the check overlay
An image-only page, from results/extra_pages/ (Kaggle run 6, reader B):
  segment_page.png, segment_checks.tex, segment_table.tex
"""
from __future__ import annotations

import json
import pathlib

import pypdfium2 as pdfium
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report"
SAMPLE = ROOT / "results/sample_page/balance_sheet_after_correction_p1"
table = json.loads(SAMPLE.with_suffix(".json").read_text(encoding="utf-8"))
checks = json.loads(pathlib.Path(str(SAMPLE) + ".checks.json").read_text(encoding="utf-8"))
RED = r"\textcolor{inkH}"
MODE = {"truncate": "truncation (切捨て)", "round": "rounding (四捨五入)", "exact": "exact"}

# the page's table, in PDF points (x0, top, x1, bottom), rendered at 216 dpi
page = pdfium.PdfDocument(str(ROOT / "data/sample/balance_sheet_after_correction.pdf"))[0]
scale = 3.0
page.render(scale=scale).to_pil().crop(tuple(int(v * scale) for v in (50, 56, 532, 684))).save(OUT / "page_full.png")

# the property-plant-and-equipment block in the check overlay (150 dpi image of the page)
Image.open(ROOT / "results/overlay_misread.png").crop((110, 695, 1102, 1117)).save(OUT / "overlay_crop.png")


def amount(cell: dict | None) -> str:
    if cell is None:
        return ""
    if cell["nil"]:
        return "nil"
    return ("−" if cell["negative"] else "") + f"{abs(cell['value']):,}"


def tabular(spec: str, body: str) -> str:
    return (r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}" + spec + "@{}}\n" + r"\toprule" + "\n" + body
            + "\n" + r"\bottomrule" + "\n" + r"\end{tabular*}" + "\n")


# ---------------------------------------------------------------- the page Ur AI sent
meta, cols = table["meta"], table["columns"]
label_of = {r["id"]: r["label"] for r in table["rows"]}
underlined = {(u["label"], u["column"]) for u in meta.get("underlined_cells", [])}
lines = []
for r in table["rows"]:
    label = rf"\textbf{{{r['label']}}}" if r["kind"] == "total" else r["label"]
    cells = []
    for c in cols:
        v = amount(r["cells"].get(c["id"]))
        cells.append(rf"\underline{{{v}}}" if (r["label"], c["id"]) in underlined else v)
    lines.append(rf"\hspace*{{{0.8 * r['level']:.1f}em}}{label} & " + " & ".join(cells)
                 + rf" & \textcolor{{muted}}{{{r['kind']}}}\\")
head = (rf"\multicolumn{{4}}{{@{{}}l}}{{{meta['statement'].replace('_', ' ')}\,·\,{meta['amendment'].replace('_', ' ')}"
        rf"\,·\,unit: {meta['unit_raw']} (×{meta['unit_scale']:,} {meta['currency']})}}\\" + "\n" + r"\midrule" + "\n"
        + "Row & " + " & ".join(c["period_end"] for c in cols) + r" & Kind\\" + "\n" + r"\midrule")
(OUT / "sample_table.tex").write_text(tabular("lrrl", head + "\n" + "\n".join(lines)), encoding="utf-8")

# every sum on the page, both years: gap = printed total - sum of printed parts, and the gaps rounding allows
sums: dict[str, dict] = {}
for ch in checks["checks"]:
    if ch.get("type") not in ("sum", "net"):
        continue
    if ch["type"] == "sum":
        name = f"{label_of[ch['target']]} = sum of its {len(ch['terms'])} lines"
    else:
        name = f"{label_of[ch['target']]} = gross + depreciation"
    sums.setdefault(name, {})[ch["column"]] = ch


def gap(ch: dict) -> str:
    lo, hi = ch["allowed"]
    g = "0" if ch["gap"] == 0 else rf"\textcolor{{gapc}}{{{ch['gap']:+d}}}".replace("-", "−")
    return f"{g} ({lo} to {hi})".replace("(-", "(−") + ("" if ch["status"] == "pass" else " " + RED + "{fail}")


body = ("Sum on the page & " + " & ".join(c["period_end"] for c in cols) + r"\\" + "\n"
        + " & " + " & ".join("gap (allowed)" for _ in cols) + r"\\" + "\n" + r"\midrule" + "\n"
        + "\n".join(f"{name} & " + " & ".join(gap(by_col[c["id"]]) for c in cols) + r"\\" for name, by_col in sums.items()))
every = [ch for v in sums.values() for ch in v.values()]
ll = checks["rounding"]["log_likelihood"]
(OUT / "sample_checks.tex").write_text(
    tabular("lrr", body) + r"\par\vspace{3pt}" + "\n"
    + f"{sum(ch['status'] == 'pass' for ch in every)} of {len(every)} hold, and {sum(ch['gap'] != 0 for ch in every)} "
    + f"of them are not exact. Rounding inferred from the gaps: {MODE[checks['rounding']['inferred']]} "
    + "(log-likelihood " + f"{ll['truncate']:.1f}".replace("-", "−") + ", against "
    + f"{ll['round']:.1f}".replace("-", "−") + " for rounding). "
    + f"Signs: {checks['summary']['sign']['pass']} of {checks['coverage']['value_cells']} right. "
    + rf"Verdict: \textbf{{{checks['verdict']}}}.\par" + "\n", encoding="utf-8")


cells_all = [c for r in table["rows"] for c in r["cells"].values()]
(OUT / "sample_summary.tex").write_text("\n".join([
    rf"\textbf{{Verdict: {checks['verdict']}}}\par\smallskip",
    r"\begin{itemize}",
    rf"\item {len(table['rows'])} rows in {max(r['level'] for r in table['rows']) + 1} levels",
    rf"\item {sum(not c['nil'] for c in cells_all)} numbers and {sum(c['nil'] for c in cells_all)} nil cells",
    rf"\item {sum(ch['status'] == 'pass' for ch in every)} of {len(every)} sums hold "
    rf"({sum(ch['gap'] != 0 for ch in every)} not exact, but within rounding)",
    rf"\item {checks['coverage']['in_some_check']} of {checks['coverage']['value_cells']} numbers are in a sum",
    rf"\item {checks['summary']['sign']['pass']} of {checks['coverage']['value_cells']} signs right",
    rf"\item rounding inferred: {MODE[checks['rounding']['inferred']]}",
    rf"\item {len(meta.get('underlined_cells', []))} figures marked as corrected (underlined), recorded",
    r"\end{itemize}",
]) + "\n", encoding="utf-8")


def cell_json(c: dict) -> str:
    box = ", ".join(f"{v}" for v in c["bbox"])
    return (f'{{"text": "{c["text"]}", "value": {c["value"]},\n'
            f'         "negative": {str(c["negative"]).lower()}, "nil": {str(c["nil"]).lower()},\n'
            f'         "bbox": [{box}]}}')


r = next(r for r in table["rows"] if r["label"] == "減価償却累計額")
record = "\n".join([
    "{",
    f' "id": "{r["id"]}", "parent": "{r["parent"]}", "adjusts": "{r["adjusts"]}",',
    f' "label": "{r["label"]}",',
    f' "label_en": "{r["label_en"]}",',
    f' "level": {r["level"]}, "kind": "{r["kind"]}",',
    f' "path": "{r["path"]}",',
    ' "cells": {',
    f'  "c1": {cell_json(r["cells"]["c1"])},',
    f'  "c2": {cell_json(r["cells"]["c2"])}',
    " }",
    "}",
])
(OUT / "output_row.tex").write_text(r"\begin{Verbatim}[fontsize=\scriptsize,formatcom=\xeCJKVerbAddon]" + "\n" + record
                                    + "\n" + r"\end{Verbatim}" + "\n", encoding="utf-8")

# ---------------------------------------------------------------- an image-only page: reader B on a segment table
EXTRA = ROOT / "results/extra_pages/paddleocr_vl_16"
seg = json.loads((EXTRA / "segment_profit.json").read_text(encoding="utf-8"))
segc = json.loads((EXTRA / "segment_profit.checks.json").read_text(encoding="utf-8"))
Image.open(ROOT / "data/extra/segment_profit.png").crop((0, 0, 918, 566)).save(OUT / "segment_page.png")
seg_label = {r["id"]: (r["label"] or "(no label)") for r in seg["rows"]}
header_of = {c["id"]: c["header_raw"] for c in seg["columns"]}

relations: dict[str, dict] = {}
for ch in segc["checks"]:
    if ch.get("type") not in ("discovered", "discovered_across"):
        continue
    across = ch["type"] == "discovered_across"  # a sum across columns, checked in each row
    name = header_of if across else seg_label
    text = f"{name[ch['target']]} = " + " + ".join(name[t] for t in ch["terms"])
    rel = relations.setdefault(text, {"across": across, "pass": 0, "skip": 0, "fail": 0})
    rel[ch["status"]] += 1
problems = []
for ch in segc["checks"]:
    if ch["status"] == "fail":
        e = ch["explain"]
        for cid, h in header_of.items():
            e = e.replace(f"no value or '－' in ['{cid}']", f"no value in {h} ({cid})")
        problems.append(e)
n_pass = sum(r["pass"] for r in relations.values())
n_skip = sum(r["skip"] for r in relations.values())
lines = [rf"\textbf{{Verdict: {segc['verdict']}}}\par\smallskip", r"Problems found:", r"\begin{itemize}"]
lines += [rf"\item {RED}{{{p}}}" for p in problems]
lines += [r"\end{itemize}\smallskip",
          rf"Sums found from the numbers alone ({n_pass} hold, {n_skip} cannot be tested):", r"\begin{itemize}"]
for text, r in relations.items():
    where = f"{r['pass']} rows" if r["across"] else f"{r['pass']} columns"
    lines.append(rf"\item {text} \textcolor{{muted}}{{(holds in {where}" + (f", {r['skip']} untestable" if r["skip"] else "")
                 + ")}")
lines += [r"\end{itemize}", rf"Rounding: {MODE[segc['rounding']['inferred']]} (inferred from the gaps)"]
(OUT / "segment_checks.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

seg_cols = [c["id"] for c in seg["columns"]]
m = seg["meta"]
body = []
for r in seg["rows"]:
    label = r["label"] or RED + "{(no label)}"
    cells = [amount(r["cells"][c]) if c in r["cells"] else RED + "{missing}" for c in seg_cols]
    body.append(label + " & " + " & ".join(cells) + r"\\")
head = (rf"\multicolumn{{{len(seg_cols) + 1}}}{{@{{}}l}}{{statement: {m['statement'].replace('_', ' ')}\,·\,unit: "
        rf"{m['unit_raw']} (×{m['unit_scale']:,} {m['currency']})\,·\,period: {m['period_end']} (from the title)}}\\"
        + "\n" + r"\midrule" + "\n" + "Row & " + " & ".join(seg_cols) + r"\\" + "\n" + r"\midrule")
(OUT / "segment_table.tex").write_text(
    tabular("l" + "r" * len(seg_cols), head + "\n" + "\n".join(body))
    + r"\par\vspace{2pt}{\raggedright " + r"\,·\,".join(f"{c} {header_of[c]}" for c in seg_cols) + r"\par}" + "\n",
    encoding="utf-8")
print("wrote", ", ".join(p.name for p in sorted(OUT.glob("*")) if p.suffix in {".png", ".tex"} and p.stem != "report"))
