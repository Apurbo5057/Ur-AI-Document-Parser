"""Score every reader on every benchmark page against the filer's XBRL answer key.

  python benchmark/score.py DATA_DIR KEYS_DIR VLM_DIR OUT_DIR

Reader A (the PDF text layer) runs here on DATA_DIR/pdf/<doc>.pdf; image readers come as
VLM_DIR/<reader>/<doc>_p<N>.md from the Kaggle run and are parsed and checked here, then the official
pipeline's table is arbitrated with reader A. A page counts as exact only if every row, label, parent,
number and printed header fact matches the key (docs/correctness.md). A page marked `verified` that is
not exact is a silent error. Writes OUT_DIR/<reader>/<page>.* (tables and check reports),
OUT_DIR/pages.json (one record per page and reader), OUT_DIR/summary.json and OUT_DIR/report.md.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bsparse import parse_pdf, write_outputs  # noqa: E402
from bsparse.align import arbitrate, score  # noqa: E402
from bsparse.generic import check  # noqa: E402
from bsparse.tree import build  # noqa: E402
from bsparse.vlmread import read_vlm_text  # noqa: E402

READERS = {"textlayer": "A · PDF text layer", "paddleocr_vl_16": "B · PaddleOCR-VL-1.6 pipeline (3A)",
           "paddleocr_vl_16_tf32": "B · PaddleOCR-VL-1.6 whole page (3B)", "gemini": "B · Gemini (3C)",
           "arbitrated": "A + 3A arbitrated"}
STRATA = {"jp_consolidated": "JP GAAP, consolidated", "jp_non_consolidated": "JP GAAP, non-consolidated",
          "ifrs_consolidated": "IFRS, consolidated"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def record(page: dict, reader: str, pred: dict, rep: dict, key: dict) -> dict:
    s = score(pred, key)
    return {**page, "reader": reader, "exact": s["page_exact_match"], "cells_correct": s["cells"]["correct"],
            "extra": s["cells"]["extra_in_pred"], "rows": s["rows"], "labels": s["label_accuracy"],
            "parents": s["parent_accuracy"], "header": s["header"], "verdict": rep["verdict"],
            "arithmetic": rep["summary"]["arithmetic"], "coverage": rep["coverage"]["ratio"],
            "silent_error": rep["verdict"] == "verified" and not s["page_exact_match"],
            "errors": s["cell_errors"][:6]}


def run(data: Path, keys: Path, vlm: Path, out: Path) -> list[dict]:
    strata = {d["doc"]: d["stratum"] for d in load(ROOT / "benchmark/manifest.json")["documents"]}
    recs = []
    for p in load(keys / "pages.json")["pages"]:
        name, key = f"{p['doc']}_p{p['page']}", load(keys / p["key"])
        page = {"page": name, "doc": p["doc"], "stratum": strata.get(p["doc"], "?"), "part": f"{p['part']}/{p['parts']}",
                "cells": sum(len(r["cells"]) for r in key["rows"])}
        tables = {}
        readers = [("textlayer", None)] + [(r, vlm / r / f"{name}.md") for r in READERS if (vlm / r / f"{name}.md").exists()]
        for reader, md in readers:
            try:
                if md is None:
                    table, rep = parse_pdf(str(data / "pdf" / f"{p['doc']}.pdf"), p["page"])
                else:
                    table = build(read_vlm_text(md.read_text(encoding="utf-8"), reader=f"vlm:{reader}"))
                    rep = check(table)
                write_outputs(table, rep, str(out / reader), name)
                tables[reader] = table
                recs.append(record(page, reader, table, rep, key))
            except Exception as e:     # a reader that cannot read the page gets every number wrong
                recs.append({**page, "reader": reader, "error": f"{type(e).__name__}: {e}"[:300]})
        if "textlayer" in tables and "paddleocr_vl_16" in tables:
            try:
                merged, _ = arbitrate(tables["paddleocr_vl_16"], tables["textlayer"])
                rep = check(merged)
                write_outputs(merged, rep, str(out / "arbitrated"), name)
                recs.append(record(page, "arbitrated", merged, rep, key))
            except Exception as e:
                recs.append({**page, "reader": "arbitrated", "error": f"{type(e).__name__}: {e}"[:300]})
    return recs


def summarize(recs: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in recs:
        groups[(r["reader"], "all")].append(r)
        groups[(r["reader"], r["stratum"])].append(r)
    rows = []
    for (reader, stratum), rs in groups.items():
        ok = [r for r in rs if "error" not in r]
        verified = [r for r in ok if r["verdict"] == "verified"]
        rows.append({"reader": reader, "stratum": stratum, "pages": len(rs), "failed_to_read": len(rs) - len(ok),
                     "exact": sum(r["exact"] for r in ok), "cells_correct": sum(r["cells_correct"] for r in ok),
                     "cells": sum(r["cells"] for r in rs), "verified": len(verified),
                     "verified_exact": sum(r["exact"] for r in verified),
                     "silent_errors": sum(r["silent_error"] for r in ok),
                     "verdicts": dict(Counter(r["verdict"] for r in ok))})
    order = list(READERS)
    return sorted(rows, key=lambda x: (x["stratum"] != "all", x["stratum"], order.index(x["reader"])))


def pct(a: int, b: int) -> str:
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "-"


def report(recs: list[dict], summary: list[dict]) -> str:
    docs = len({r["doc"] for r in recs})
    pages = len({r["page"] for r in recs})
    out = [f"# Benchmark: {pages} balance-sheet pages from {docs} TDnet earnings releases", "",
           "Answer keys: the filers' own inline XBRL (benchmark/xbrl_key.py), made by no reader and no model. "
           "Exact = every row, label, parent, number and printed header fact right. "
           "Silent error = marked `verified` but not exact.", ""]
    for stratum in ["all"] + list(STRATA):
        rows = [s for s in summary if s["stratum"] == stratum]
        if not rows:
            continue
        out += [f"## {STRATA.get(stratum, 'All pages')}", "",
                "| reader | pages | exact pages | numbers right | marked verified | verified and exact | silent errors | could not read |",
                "|---|---:|---:|---:|---:|---:|---:|---:|"]
        out += [f"| {READERS[s['reader']]} | {s['pages']} | {pct(s['exact'], s['pages'])} | {pct(s['cells_correct'], s['cells'])} | "
                f"{pct(s['verified'], s['pages'])} | {pct(s['verified_exact'], s['verified'])} | {s['silent_errors']} | "
                f"{s['failed_to_read']} |" for s in rows]
        out.append("")
    out += ["## Pages that were not exact", ""]
    for r in recs:
        if "error" in r:
            out.append(f"- {r['page']} · {READERS[r['reader']]}: could not read ({r['error']})")
        elif not r["exact"]:
            what = [f"header {k}" for k, v in r["header"].items() if not v]
            what += [f"{r['cells'] - r['cells_correct']} numbers"] if r["cells_correct"] < r["cells"] else []
            what += [f"labels {r['labels']}"] if r["labels"] < 1 else []
            what += [f"parents {r['parents']}"] if r["parents"] < 1 else []
            first = "; ".join(f"{e['label']} {e['column']} {e['gold']}→{e['pred']}" for e in r["errors"][:2])
            out.append(f"- {r['page']} · {READERS[r['reader']]} · {r['verdict']}: {', '.join(what) or 'rows'}"
                       + (f" (e.g. {first})" if first else ""))
    return "\n".join(out) + "\n"


def main(data_dir: str, keys_dir: str, vlm_dir: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    recs = run(Path(data_dir), Path(keys_dir), Path(vlm_dir), out)
    summary = summarize(recs)
    (out / "pages.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "report.md").write_text(report(recs, summary), encoding="utf-8")
    for s in summary:
        if s["stratum"] == "all":
            print(f"{READERS[s['reader']]:38s} exact {pct(s['exact'], s['pages']):14s} numbers {pct(s['cells_correct'], s['cells']):16s} "
                  f"verified {s['verified']:3d}  silent errors {s['silent_errors']}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
