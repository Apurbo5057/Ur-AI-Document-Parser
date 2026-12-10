"""CPU part of the Kaggle run: unit tests, reader A on the sample page, speed, the verifier stress test, overlays.

Run from the repo root: python cpu_checks.py OUT_DIR [STEP ...]   (default: every step)
Writes OUT_DIR/cpu_checks.json plus logs and images. A failing step is recorded, not raised.
"""
from __future__ import annotations

import copy
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.getcwd())

PDF = "data/sample/balance_sheet_after_correction.pdf"
GOLD = "data/gold/balance_sheet_after_correction_p1.gold.json"
LAND = "資産の部/固定資産/有形固定資産/土地"
SINGLE_CHAR = ("digit_confusion", "digit_confusion_last_digit", "digit_dropped", "transposition", "sign_dropped")


def _run(args: list[str], log: Path, timeout: int | None = None) -> tuple[int, str, float]:
    t0 = time.time()
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    log.write_text(r.stdout + r.stderr, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr, round(time.time() - t0, 1)


def _load(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def tests(out: Path) -> dict:
    code, text, secs = _run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], out / "pytest.log", 1800)
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return {"exit_code": code, "seconds": secs, "result": lines[-1] if lines else ""}


def reader_a(out: Path) -> dict:
    from bsparse.align import score
    code, text, secs = _run([sys.executable, "-m", "bsparse", "parse", PDF, "--out", "results/textlayer"], out / "parse.log")
    stem = "results/textlayer/balance_sheet_after_correction_p1"
    table, rep = _load(stem + ".json"), _load(stem + ".checks.json")
    cells = [c for r in table["rows"] for c in r["cells"].values()]
    meta = table["meta"]
    return {"exit_code": code, "seconds_incl_python_startup": secs, "cli_summary": text.strip().splitlines()[-1],
            "rows": len(table["rows"]), "indent_levels": len({r.get("level") for r in table["rows"]}),
            "numbers": sum(not c["nil"] for c in cells), "nil_cells": sum(c["nil"] for c in cells),
            "header": {"statement": meta["statement"], "unit": meta["unit_raw"], "amendment": meta["amendment"],
                       "periods": [c["period_end"] for c in table["columns"]]},
            "underlined": meta.get("underlined_cells"), "verdict": rep["verdict"], "summary": rep["summary"],
            "rounding": rep["rounding"], "coverage": {k: rep["coverage"][k] for k in ("value_cells", "in_some_check")},
            "matches_answer_key": score(table, _load(GOLD))["page_exact_match"]}


def speed(out: Path, repeats: int = 20) -> dict:
    from bsparse.textlayer import read_page
    from bsparse.tree import build
    from bsparse.verify import verify
    t_read, t_verify = [], []
    for _ in range(repeats):
        t0 = time.perf_counter()
        table = build(read_page(PDF, 1))
        t_read.append(time.perf_counter() - t0)
        t0 = time.perf_counter()
        verify(table)
        t_verify.append(time.perf_counter() - t0)
    return {"repeats": repeats, "read_page_seconds_median": round(statistics.median(t_read), 3),
            "verify_ms_median": round(1000 * statistics.median(t_verify), 2),
            "cpu": platform.processor() or platform.machine(), "cores_available": os.cpu_count()}


def stress_test(out: Path) -> dict:
    committed = _load("results/inject_errors.json")
    shutil.copy("results/inject_errors.json", out / "inject_errors.committed.json")
    shutil.copy("results/inject_errors.md", out / "inject_errors.committed.md")
    code, text, secs = _run([sys.executable, "experiments/inject_errors.py"], out / "inject_errors.log", 3600)
    if code != 0:
        return {"exit_code": code, "seconds": secs, "error": text[-1500:]}
    new = _load("results/inject_errors.json")
    diffs = {k: {f: [committed.get(k, {}).get(f), v] for f, v in res.items() if committed.get(k, {}).get(f) != v}
             for k, res in new.items()}
    caught = {k: round(new[k]["caught"] * new[k]["trials"]) for k in SINGLE_CHAR if k in new}
    naive = {k: round(new[k]["caught_naive_tolerance"] * new[k]["trials"]) for k in SINGLE_CHAR if k in new}
    n_single = sum(new[k]["trials"] for k in caught)
    return {"exit_code": code, "seconds": secs, "trials": sum(r["trials"] for r in new.values()),
            "identical_to_committed": set(new) == set(committed) and not any(diffs.values()),
            "differences": {k: d for k, d in diffs.items() if d},
            "single_char_caught": f"{sum(caught.values())}/{n_single}", "single_char_caught_naive": f"{sum(naive.values())}/{n_single}",
            "table": {k: {f: r[f] for f in ("trials", "caught", "caught_naive_tolerance", "localized", "median_suspects", "mean_teds")}
                      for k, r in new.items()}}


def overlays(out: Path) -> dict:
    from bsparse import parse_pdf
    from bsparse.normalize import parse_amount
    from bsparse.overlay import draw
    from bsparse.verify import verify
    table, rep = parse_pdf(PDF)
    s = rep["summary"]["arithmetic"]
    draw(PDF, 1, table, rep, str(out / "overlay_clean.png"),
         caption=f"Reader A (PDF text layer): {s.get('pass', 0)} identities pass, {s.get('fail', 0)} fail; verdict "
                 f"{rep['verdict']}. Green = checked and consistent, blue = underlined (corrected) in the source.")
    bad = copy.deepcopy(table)
    row = next(r for r in bad["rows"] if r["path"] == LAND)
    row["cells"]["c2"] = {**parse_amount("705,408"), "bbox": row["cells"]["c2"]["bbox"]}
    rep_bad = verify(bad)
    draw(PDF, 1, bad, rep_bad, str(out / "overlay_misread.png"),
         caption="Simulated misread: land (2026) read as 705,408 instead of 705,403. "
                 "Red = re-read first, orange = in the failing sum.")
    return {"clean_verdict": rep["verdict"], "misread_verdict": rep_bad["verdict"],
            "misread_suspects": [f"{x['label']} [{x['column']}] {x['text']}" for x in rep_bad["suspects"]],
            "files": ["overlay_clean.png", "overlay_misread.png"]}


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    for step in sys.argv[2:] or ["tests", "reader_a", "speed", "stress_test", "overlays"]:
        t0 = time.time()
        try:
            result[step] = globals()[step](out)
        except Exception as e:  # record and go on: the other steps are independent
            result[step] = {"error": f"{type(e).__name__}: {e}"}
        print(f"{step} ({time.time() - t0:.1f} s):", json.dumps(result[step], ensure_ascii=False)[:2000], flush=True)
    (out / "cpu_checks.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
