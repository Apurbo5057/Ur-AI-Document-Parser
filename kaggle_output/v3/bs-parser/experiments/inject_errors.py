"""How good is the label-free verifier? Inject every single realistic reading error into
the answer key, one at a time, and count how many the checks catch.

All trials are enumerated (no random sampling), so results are exactly reproducible.
  digit_confusion            one digit read as a look-alike (3->8, 5->6, 1->7, ...)
  digit_confusion_last_digit the same, in the units digit (smallest possible change)
  digit_dropped              one digit missing
  transposition              two neighbouring digits swapped
  sign_dropped               the △ lost (negative read as positive)
  columns_swapped            prior and current values swapped on one row
  rows_swapped               two neighbouring lines of one group swapped (value on the wrong row)
Plus the four real misreads I made reading a low-resolution screenshot of this page.

Run: python experiments/inject_errors.py   (CPU, about a minute)
"""
from __future__ import annotations

import copy
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bsparse.normalize import format_amount  # noqa: E402
from bsparse.verify import relations, verify  # noqa: E402

CONFUSE = {"0": "689", "1": "74", "2": "73", "3": "859", "4": "19",
           "5": "638", "6": "580", "7": "12", "8": "3690", "9": "840"}
REAL_MISREADS = [  # (path, column, what I read from the screenshot)
    ("資産の部/流動資産/流動資産合計", "c1", 5_863_654),
    ("資産の部/固定資産/有形固定資産/土地", "c1", 765_976),
    ("資産の部/固定資産/有形固定資産/土地", "c2", 705_408),
    ("資産の部/固定資産/投資その他の資産/投資有価証券", "c2", 218_536),
]


def set_value(cell: dict, v: int) -> None:
    cell.update(value=v, negative=v < 0, text=format_amount(v))


def digit_variants(v: int):
    s, sign = str(abs(v)), (-1 if v < 0 else 1)
    for i, ch in enumerate(s):
        for alt in CONFUSE[ch]:
            t = s[:i] + alt + s[i + 1:]
            if len(t) == 1 or t[0] != "0":
                yield ("digit_confusion_last_digit" if i == len(s) - 1 else "digit_confusion"), sign * int(t)
    if len(s) > 1:
        for i in range(len(s)):
            yield "digit_dropped", sign * int(s[:i] + s[i + 1:])
        for i in range(len(s) - 1):
            t = s[:i] + s[i + 1] + s[i] + s[i + 2:]
            if s[i] != s[i + 1] and t[0] != "0":
                yield "transposition", sign * int(t)


def trials(gold: dict):
    byid = {r["id"]: r for r in gold["rows"]}
    for r in gold["rows"]:
        for col, cell in r["cells"].items():
            if cell["nil"]:
                continue
            seen = set()
            for kind, nv in digit_variants(cell["value"]):
                if nv != cell["value"] and (kind, nv) not in seen:
                    seen.add((kind, nv))
                    yield kind, [(r["id"], col, nv)]
            if cell["value"] < 0:
                yield "sign_dropped", [(r["id"], col, -cell["value"])]
        c = r["cells"]
        if all(k in c and not c[k]["nil"] for k in ("c1", "c2")) and c["c1"]["value"] != c["c2"]["value"]:
            yield "columns_swapped", [(r["id"], "c1", c["c2"]["value"]), (r["id"], "c2", c["c1"]["value"])]
    for rel in relations(gold):
        if rel["type"] != "sum":
            continue
        for a, b in zip(rel["terms"], rel["terms"][1:]):
            for col in ("c1", "c2"):
                ca, cb = byid[a]["cells"].get(col), byid[b]["cells"].get(col)
                if ca and cb and not ca["nil"] and not cb["nil"] and ca["value"] != cb["value"]:
                    yield "rows_swapped", [(a, col, cb["value"]), (b, col, ca["value"])]


def run(gold: dict, teds_per_kind: int = 25) -> dict:
    from bsparse.teds import teds
    reference = copy.deepcopy(gold)
    byid = {r["id"]: r for r in gold["rows"]}
    bypath = {r["path"]: r["id"] for r in gold["rows"]}
    stats = defaultdict(lambda: defaultdict(list))
    jobs = list(trials(gold)) + [("real_screenshot_misread", [(bypath[p], c, v)]) for p, c, v in REAL_MISREADS]
    missed_examples = defaultdict(list)
    for kind, edits in jobs:
        saved = [(rid, col, dict(byid[rid]["cells"][col])) for rid, col, _ in edits]
        for rid, col, nv in edits:
            set_value(byid[rid]["cells"][col], nv)
        rep = verify(gold)
        caught = rep["verdict"] != "verified"
        stats[kind]["caught"].append(caught)
        stats[kind]["caught_naive"].append(verify(gold, "naive_tolerance")["verdict"] != "verified")
        if caught:
            sus = {(s["row"], s["column"]) for s in rep["suspects"]}
            stats[kind]["localized"].append(all((rid, col) in sus for rid, col, _ in edits))
            stats[kind]["n_suspects"].append(len(sus))
        elif len(missed_examples[kind]) < 3:
            rid, col, nv = edits[0]
            missed_examples[kind].append(f"{byid[rid]['label']} [{col}] {saved[0][2]['text']} -> {format_amount(nv)}")
        if len(stats[kind]["teds"]) < teds_per_kind:
            stats[kind]["teds"].append(teds(gold, reference))
        for rid, col, cell in saved:
            byid[rid]["cells"][col] = cell
    out = {}
    for kind, s in stats.items():
        n = len(s["caught"])
        out[kind] = {
            "trials": n,
            "caught": round(sum(s["caught"]) / n, 4),
            "caught_naive_tolerance": round(sum(s["caught_naive"]) / n, 4),
            "localized": round(sum(s["localized"]) / len(s["localized"]), 4) if s["localized"] else None,
            "median_suspects": statistics.median(s["n_suspects"]) if s["n_suspects"] else None,
            "mean_teds": round(statistics.fmean(s["teds"]), 5),
            "missed_examples": missed_examples.get(kind, []),
        }
    return out


def to_markdown(res: dict) -> str:
    order = ["digit_confusion", "digit_confusion_last_digit", "digit_dropped", "transposition", "sign_dropped",
             "columns_swapped", "rows_swapped", "real_screenshot_misread"]
    lines = ["| error type | trials | caught (rounding model) | caught (naive \\|gap\\|<=n) | caught error among suspects | median suspects | mean TEDS of the wrong table |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for k in order:
        if k in res:
            r = res[k]
            loc = f"{r['localized']:.0%}" if r["localized"] is not None else "-"
            lines.append(f"| {k} | {r['trials']} | {r['caught']:.1%} | {r['caught_naive_tolerance']:.1%} | {loc} | "
                         f"{r['median_suspects'] if r['median_suspects'] is not None else '-'} | {r['mean_teds']:.4f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    gold = json.loads((ROOT / "data/gold/balance_sheet_after_correction_p1.gold.json").read_text(encoding="utf-8"))
    res = run(gold)
    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "inject_errors.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    md = to_markdown(res)
    (out_dir / "inject_errors.md").write_text(md + "\n", encoding="utf-8")
    print(md)
    for k, r in res.items():
        if r["missed_examples"]:
            print(f"missed {k}: {r['missed_examples']}")
