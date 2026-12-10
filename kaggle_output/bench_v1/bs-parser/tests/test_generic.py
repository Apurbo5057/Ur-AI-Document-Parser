"""Pages that are not balance sheets (data/extra/): a segment table and a Meiji-era Bank of Japan ledger.
Run: python -m pytest -q"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from bsparse.align import score
from bsparse.generic import check, find
from bsparse.normalize import parse_amount, parse_date, parse_statement, parse_unit, split_notes, squeeze
from bsparse.tree import build
from bsparse.vlmread import read_vlm_text

ROOT = Path(__file__).resolve().parents[1]
SEGMENT = json.loads((ROOT / "data/gold/segment_profit.gold.json").read_text(encoding="utf-8"))
BOJ = json.loads((ROOT / "data/gold/boj_meiji_assets.gold.json").read_text(encoding="utf-8"))


def named(table: dict, found: list[dict]) -> set:
    name = {r["id"]: squeeze(r["label"]) for r in table["rows"]} | {c["id"]: squeeze(c["header_raw"]) for c in table["columns"]}
    return {(name[x["target"]], frozenset(("+" if s > 0 else "-") + name[t] for t, s in zip(x["terms"], x["signs"])))
            for x in found}


def with_value(table: dict, label: str, col: str, text: str) -> dict:
    t = copy.deepcopy(table)
    next(r for r in t["rows"] if r["label"] == label)["cells"][col] = parse_amount(text)
    return t


def test_footnote_markers_are_not_digits():
    assert squeeze("① 715") == "1715"                         # what Unicode NFKC alone does to a footnote marker
    cell = parse_amount("① 715")
    assert cell["value"] == 715 and cell["notes"] == ["①"]
    assert parse_amount("⑥11,404")["value"] == 11404
    assert "notes" not in parse_amount("715")


def test_chinese_variant_forms_from_the_reader_are_folded():
    # what the official PaddleOCR-VL pipeline wrote on Kaggle (runs 3 and 5)
    assert parse_unit("（单位：百万円）") == "百万円"
    assert parse_statement("## （1） 連結貸借對照表") == "consolidated_balance_sheet"
    assert squeeze("3. 国庫金·官金") == squeeze("3. 国庫金・官金")


def test_era_month_and_period_dates():
    assert parse_date("明治15年12月") == "1882-12-31"          # 年月末: the end of the month
    assert parse_date("16年12月", era="明治") == "1883-12-31"
    assert parse_date("16年12月") is None                      # a two-digit year needs an era
    assert parse_date("令和元年5月") == "2019-05-31"
    assert parse_date("前連結会計年度(自 2022年4月1日 至 2023年3月31日)") == "2023-03-31"
    assert parse_date("当連結会計年度 (2026年3月31日)") == "2026-03-31"


def test_segment_table_identities_from_numbers_alone():
    found = find(SEGMENT)
    assert named(SEGMENT, found["rows"]) == {
        ("単体", frozenset({"+金利収支", "+非金利収支"})),
        ("連結業務粗利益", frozenset({"+単体", "+子会社等"})),
        ("連結業務粗利益", frozenset({"+経費", "+連結実質業務純益"})),   # i.e. 純益 = 粗利益 - 経費
    }
    assert named(SEGMENT, found["columns"]) == {
        ("法人マーケット部門", frozenset({"+法人マーケット不動産事業", "+法人マーケット証券代行事業", "+法人マーケット資産金融事業"})),
        ("合計", frozenset({"+リテール部門", "+法人マーケット部門", "+受託財産部門", "+市場部門", "+その他"})),
    }
    rep = check(SEGMENT)
    assert rep["summary"]["arithmetic"] == {"pass": 47} and rep["coverage"]["ratio"] == 1.0
    assert rep["verdict"] == "verified" and rep["rounding"]["inferred"] == "truncate"


def test_a_misread_breaks_its_identity_but_is_still_flagged_and_localized():
    bad = with_value(SEGMENT, "子会社等", "c9", "262,784")     # 3 read as 8, in the 合計 column
    rep = check(bad)
    assert rep["verdict"] == "flagged" and rep["summary"]["arithmetic"]["fail"] == 2
    assert [(s["label"], s["column"]) for s in rep["suspects"]] == [("子会社等", "c9")]


def test_boj_ledger_identities_markers_and_missing_unit():
    assert named(BOJ, find(BOJ)["rows"]) == {
        ("3.国庫金・官金", frozenset({"+(1)国庫貸付金"})),          # (2)-(4) are nil in every column
        ("4.政府貸出", frozenset({"+(1)政府貸付金", "+(2)政府法定貸上金"})),
        ("5.民間貸出", frozenset({"+(1)定期貸", "+(2)当座貸", "+(3)割引手形"})),
    }
    rep = check(BOJ)
    assert rep["summary"]["arithmetic"] == {"pass": 12}         # 3 identities x 4 columns ("－" = "－" counts)
    assert {u["label"] for u in rep["coverage"]["uncovered"]} == {"1. 地金", "2. 現金"}   # no identity reaches them
    assert {h["id"] for h in rep["checks"] if h["id"].startswith("header") and h["status"] == "fail"} == \
        {"header:unit", "header:statement"}                     # this crop prints neither
    assert rep["verdict"] == "flagged"
    # "③1,000" read through plain NFKC: only 2 columns test that identity, too few to keep it when it
    # fails once, so the error shows as lost coverage, not as a failed check (hence split_notes)
    misread = check(with_value(BOJ, "(1)政府貸付金", "c2", "31,000"))
    assert misread["verdict"] != "verified" and misread["coverage"]["in_some_check"] < rep["coverage"]["in_some_check"]


def segment_html(t: dict) -> str:
    """The segment page as a document VLM returns it: two-level column heading and nested label cells."""
    head = ('<tr><td rowspan="2" colspan="3"></td><td rowspan="2">リテール<br>部門</td><td colspan="4">法人マーケット</td>'
            '<td rowspan="2">受託財産<br>部門</td><td rowspan="2">市場<br>部門</td><td rowspan="2">その他</td>'
            '<td rowspan="2">合計</td></tr><tr><td>部門</td><td>不動産<br>事業</td><td>証券代行<br>事業</td>'
            '<td>資産金融<br>事業</td></tr>')
    lead = {"単体": '<td rowspan="4"></td><td colspan="2">', "金利収支": '<td rowspan="2"></td><td>',
            "非金利収支": "<td>", "子会社等": '<td colspan="2">'}
    rows = "".join(f"<tr>{lead.get(r['label'], '<td colspan=3>')}{r['label']}</td>"
                   + "".join(f"<td>{r['cells'][c['id']]['text']}</td>" for c in t["columns"]) + "</tr>"
                   for r in t["rows"])
    return f"{t['meta']['title_raw']}\n{t['meta']['period_raw']}\n（単位：百万円）\n<table>{head}{rows}</table>"


def boj_html(t: dict) -> str:
    """The ledger with its footnote markers in a column of their own, left of each number."""
    head = "<tr><td>年月末</td>" + "".join(f'<td colspan="2">{h}</td>' for h in
                                           ("明治<br>15年12月", "16年12月", "17年12月", "18年12月")) + "</tr>"
    rows = ""
    for r in t["rows"]:
        tds = ""
        for c in t["columns"]:
            cell = r["cells"].get(c["id"])
            tds += f"<td>{''.join(cell.get('notes', []))}</td><td>{split_notes(cell['text'])[0]}</td>" if cell else "<td></td><td></td>"
        rows += f"<tr><td>{r['label']}</td>{tds}</tr>"
    return f"<table>{head}{rows}</table>"


def test_vlm_html_with_two_level_heading_and_nested_labels():
    table = build(read_vlm_text(segment_html(SEGMENT), reader="vlm:test"))
    assert [c["header_path"] for c in table["columns"]][1:3] == [["法人マーケット", "部門"], ["法人マーケット", "不動産 事業"]]
    assert table["structure_from"] == "indentation"           # nested label cells give the levels
    s = score(table, SEGMENT)
    assert s["page_exact_match"], s
    assert check(table)["verdict"] == "verified"


def segment_html_run5(t: dict) -> str:
    """What the official pipeline returned in Kaggle run 5: it spanned 単体 over 4 rows and both label
    columns, so the next rows lost their label (金利収支) or their last number (非金利収支, 子会社等)."""
    head = ('<tr><td rowspan="2" colspan="2"></td><td rowspan="2">リテール部門</td><td colspan="4">法人マーケット</td>'
            '<td rowspan="2">受託財産部門</td><td rowspan="2">市場部門</td><td rowspan="2">その他</td><td rowspan="2">合計</td>'
            '</tr><tr><td>部門</td><td>不動産事業</td><td>証券代行事業</td><td>資産金融事業</td></tr>')
    body = ""
    for r in t["rows"]:
        tds = [f"<td>{r['cells'][c['id']]['text']}</td>" for c in t["columns"]]
        if r["label"] == "単体":
            body += f'<tr><td rowspan="4" colspan="2">単体</td>{"".join(tds)}</tr>'
        elif r["label"] == "金利収支":
            body += f"<tr>{''.join(tds)}</tr>"
        elif r["label"] in ("非金利収支", "子会社等"):
            body += f"<tr><td>{r['label']}</td>{''.join(tds[:-1])}</tr>"
        else:
            body += f'<tr><td colspan="2">{r["label"]}</td>{"".join(tds)}</tr>'
    return f"{t['meta']['title_raw']}\n{t['meta']['period_raw']}\n（单位：百万円）\n<table>{head}{body}</table>"


def test_a_bad_row_span_from_the_reader_loses_no_numbers_and_is_flagged():
    table = build(read_vlm_text(segment_html_run5(SEGMENT), reader="vlm:run5"))
    assert [r["label"] for r in table["rows"]][1:5] == ["単体", "", "非金利収支", "子会社等"]
    gold = {r["label"]: r for r in SEGMENT["rows"]}
    assert {c: x["text"] for c, x in table["rows"][2]["cells"].items()} == \
        {c: x["text"] for c, x in gold["金利収支"]["cells"].items()}          # in place, label missing
    assert sorted(table["rows"][3]["cells"]) == [f"c{k}" for k in range(1, 9)]   # re-aligned, 合計 missing
    assert score(table, SEGMENT)["cells"]["correct"] == 88
    rep = check(table)
    assert rep["verdict"] == "flagged"
    failed = {c["id"].split(":")[1] for c in rep["checks"] if c["id"].startswith("structure") and c["status"] == "fail"}
    assert failed == {"label", "cells"}


def test_no_indentation_means_the_hierarchy_is_unchecked():
    flat = copy.deepcopy(SEGMENT)
    for r in flat["rows"]:
        r.pop("level")
    rep = check(build(flat))                   # every number right, but nothing says 単体 is under 連結業務粗利益
    assert rep["summary"]["arithmetic"] == {"pass": 47}
    assert rep["verdict"] == "checks_pass_hierarchy_unknown"


def test_vlm_html_with_a_column_of_footnote_markers():
    table = build(read_vlm_text(boj_html(BOJ), reader="vlm:test"))
    assert [c["period_end"] for c in table["columns"]] == ["1882-12-31", "1883-12-31", "1884-12-31", "1885-12-31"]
    cash = next(r for r in table["rows"] if squeeze(r["label"]) == "2.現金")
    assert cash["cells"]["c1"]["value"] == 715 and cash["cells"]["c1"]["notes"] == ["①"]
    s = score(table, BOJ)
    assert s["cell_accuracy"] == 1.0 and s["label_accuracy"] == 1.0, s
    assert check(table)["summary"]["arithmetic"] == {"pass": 12}
