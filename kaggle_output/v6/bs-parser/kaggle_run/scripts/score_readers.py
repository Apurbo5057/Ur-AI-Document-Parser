"""Step 4 of notebooks/reader_b_free_t4.ipynb: parse, verify, score and arbitrate every reader (CPU), page by page.

Same CLI calls as the notebook cell, plus three things from docs/correctness.md: TEDS against the answer key,
the reader's own verdict (a wrong page marked `verified` is a silent error), and the score of the table
after arbitration with reader A. Pages are the images in vlm_in/: p1 is the sample PDF page (answer key and
reader A); the others are image-only pages, scored when data/gold/<page>.gold.json exists.
Run from the repo root: python score_readers.py RUNS_DIR OUT_SUMMARY.json
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
from bsparse.align import score  # noqa: E402

PDF = "data/sample/balance_sheet_after_correction.pdf"
TEXTLAYER = "results/textlayer/balance_sheet_after_correction_p1.json"
GOLD = {"p1": "data/gold/balance_sheet_after_correction_p1.gold.json"}   # other pages: data/gold/<page>.gold.json


def cli(*args: str) -> tuple[int, str, str]:
    r = subprocess.run([sys.executable, "-m", "bsparse", *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    return r.returncode, r.stdout, r.stderr


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def teds_or_none(pred: dict, gold: dict):
    try:
        from bsparse.teds import teds
    except ImportError:  # apted missing
        return None
    return round(teds(pred, gold), 4)


def score_page(name: str, page: str, src: str) -> dict:
    tag = f"{name}_{page}"
    entry = {"source_file": src}
    code, out, err = cli("read-vlm", src, "--name", tag, "--out", f"results/{name}")
    print(out, err[-2000:])
    pred_path = f"results/{name}/{tag}.json"
    if code != 0 or not os.path.exists(pred_path):
        return {**entry, "error": "read-vlm failed: " + err[-1500:]}
    pred, checks = load(pred_path), load(f"results/{name}/{tag}.checks.json")
    entry["structure_from"] = pred.get("structure_from")
    entry["verifier"] = {"verdict": checks["verdict"], "arithmetic": checks["summary"]["arithmetic"],
                         "rounding": checks["rounding"]["mode_used"], "coverage": checks["coverage"]["ratio"],
                         "suspects": [f"{s['label']} [{s['column']}] {s['text']}" for s in checks["suspects"][:10]]}
    gold_path = GOLD.get(page, f"data/gold/{page}.gold.json")
    if not os.path.exists(gold_path):
        return {**entry, "answer_key": None}
    code, out, err = cli("score", pred_path, gold_path)
    if code != 0:
        return {**entry, "error": "score failed: " + err[-1500:]}
    sc, gold = json.loads(out), load(gold_path)
    entry.update({k: sc[k] for k in ("page_exact_match", "cell_accuracy", "label_accuracy", "parent_accuracy", "header")})
    entry.update(rows=sc["rows"], cells=sc["cells"], cell_errors=sc["cell_errors"][:20])
    entry["silent_error"] = checks["verdict"] == "verified" and not sc["page_exact_match"]
    entry["teds_vs_gold"] = teds_or_none(pred, gold)
    if page != "p1" or not os.path.exists(TEXTLAYER):
        return entry
    code, out, err = cli("arbitrate", pred_path, TEXTLAYER, "--out", f"results/{tag}_vs_textlayer")
    print(out[:1500], err[-1500:])
    if code != 0:
        return {**entry, "arbitration_error": err[-1500:]}
    log = load(f"results/{tag}_vs_textlayer/arbitration.json")
    merged = score(load(f"results/{tag}_vs_textlayer/merged.json"), gold)
    entry["arbitration_with_textlayer"] = {
        "agreed_cells": log["agreed_cells"], "decisions": dict(Counter(d["decision"] for d in log["decisions"])),
        "final_verdict": log["final_verdict"], "needs_human": len(log["needs_human"]),
        "merged_page_exact_match": merged["page_exact_match"], "merged_cell_accuracy": merged["cell_accuracy"]}
    return entry


if __name__ == "__main__":
    runs_dir, out_path = sys.argv[1], sys.argv[2]
    runs = {os.path.basename(p)[:-len(".run.json")]: load(p) for p in sorted(glob.glob(os.path.join(runs_dir, "*.run.json")))}
    code, out, err = cli("parse", PDF, "--out", "results/textlayer")
    print(out, err[-2000:])
    summary = {"runs": runs, "readers": {}}
    for out_dir in sorted(glob.glob("vlm_out/*")):
        if not os.path.isdir(out_dir):
            continue
        name = os.path.basename(out_dir)
        pages = summary["readers"][name] = {}
        for md in sorted(glob.glob(f"{out_dir}/*.md")):   # one Markdown file per page, named after its image
            page = os.path.splitext(os.path.basename(md))[0]
            try:
                pages[page] = score_page(name, page, md)
            except Exception as e:
                pages[page] = {"source_file": md, "error": f"{type(e).__name__}: {e}"}
            print(name, page, json.dumps(pages[page], ensure_ascii=False)[:1500])
        if not pages:
            summary["readers"][name] = {"error": "no .md output"}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
