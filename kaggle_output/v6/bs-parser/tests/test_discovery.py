"""Structure discovery from numbers alone. Run: python -m pytest -q"""
from __future__ import annotations

import json
from pathlib import Path

from bsparse.discover import discover
from bsparse.normalize import format_amount
from bsparse.verify import relations, verify

ROOT = Path(__file__).resolve().parents[1]
GOLD = json.loads((ROOT / "data/gold/balance_sheet_after_correction_p1.gold.json").read_text(encoding="utf-8"))


def make_table(lines: list[tuple[str, list]], ncols: int) -> dict:
    cols = [{"id": f"c{j + 1}"} for j in range(ncols)]
    rows = []
    for i, (label, vals) in enumerate(lines, 1):
        cells = {f"c{j + 1}": {"text": format_amount(v), "value": v, "nil": False, "negative": v < 0}
                 for j, v in enumerate(vals) if v is not None}
        rows.append({"id": f"r{i:02d}", "label": label, "cells": cells})
    return {"columns": cols, "rows": rows}


def named(table: dict, rels: list[dict]) -> set:
    lab = {r["id"]: r["label"] for r in table["rows"]} | {c["id"]: c["id"] for c in table["columns"]}
    return {(lab[x["target"]], tuple(("+" if s > 0 else "-") + lab[t] for t, s in zip(x["terms"], x["signs"]))) for x in rels}


def test_balance_sheet_structure_from_numbers_alone():
    blind = json.loads(json.dumps(GOLD))
    for r in blind["rows"]:
        r["label"] = ""  # no labels, no indentation, no Japanese
        r.pop("level", None)
    found = discover(blind)
    assert {(x["target"], frozenset(x["terms"])) for x in found["vertical"]} == \
           {(x["target"], frozenset(x["terms"])) for x in relations(GOLD)}
    assert found["horizontal"] == []
    rep = verify(GOLD, rels=found["vertical"])
    assert rep["verdict"] == "verified" and rep["rounding"]["inferred"] == "truncate"


def test_income_statement_needs_subtraction():
    pl = make_table([("売上高", [10000, 12000]), ("売上原価", [7000, 8500]), ("売上総利益", [3000, 3500]),
                     ("販売費及び一般管理費", [2000, 2200]), ("営業利益", [1000, 1300]), ("営業外収益", [None, None]),
                     ("受取利息", [10, 12]), ("受取配当金", [20, 25]), ("営業外収益合計", [30, 37]),
                     ("営業外費用", [None, None]), ("支払利息", [15, 18]), ("営業外費用合計", [15, 18]),
                     ("経常利益", [1015, 1319])], 2)
    got = named(pl, discover(pl)["vertical"])
    assert ("売上総利益", ("+売上高", "-売上原価")) in got
    assert ("営業利益", ("+売上総利益", "-販売費及び一般管理費")) in got
    assert ("経常利益", ("+営業利益", "+営業外収益合計", "-営業外費用合計")) in got


def test_matrix_has_totals_in_both_directions():
    # statement of changes in equity: columns 資本金, 資本剰余金, 利益剰余金, 自己株式, 株主資本合計
    ce = make_table([("当期首残高", [1000, 800, 5000, -200, 6600]), ("剰余金の配当", [None, None, -300, None, -300]),
                     ("当期純利益", [None, None, 700, None, 700]), ("自己株式の取得", [None, None, None, -50, -50]),
                     ("当期変動額合計", [None, None, 400, -50, 350]), ("当期末残高", [1000, 800, 5400, -250, 6950])], 5)
    found = discover(ce)
    got = named(ce, found["vertical"])
    assert ("当期変動額合計", ("+剰余金の配当", "+当期純利益", "+自己株式の取得")) in got
    assert ("当期末残高", ("+当期首残高", "+当期変動額合計")) in got
    assert named(ce, found["horizontal"]) == {("c5", ("+c1", "+c2", "+c3", "+c4"))}


def test_nebula_showcase_chart_and_receipt_have_the_same_arithmetic():
    # waterfall chart (operating profit, 億円) and retail receipt: values as Nebula transcribed them
    chart = make_table([("2025.4-6", [11661]), ("為替変動の影響", [3450]), ("原価改善の努力", [-850]),
                        ("営業面の努力", [700]), ("諸経費の増減・低減努力", [-1900]), ("その他", [-2426]),
                        ("2026.4-6", [10634])], 1)
    rel = discover(chart)["vertical"]
    assert named(chart, rel) == {("2026.4-6", ("+2025.4-6", "+為替変動の影響", "+原価改善の努力", "+営業面の努力",
                                               "+諸経費の増減・低減努力", "+その他"))}  # holds within rounding (gap -1)
    receipt = make_table([("コーラ※", [108]), ("ギュウニク※", [972]), ("ハミガキコ", [330]), ("合計", [1410])], 1)
    assert named(receipt, discover(receipt)["vertical"]) == {("合計", ("+コーラ※", "+ギュウニク※", "+ハミガキコ"))}
