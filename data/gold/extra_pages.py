"""Answer keys for the two image-only pages in data/extra/, typed by hand from the images.

Run: python data/gold/extra_pages.py   (writes <page>.gold.json next to this file)
The keys were then checked against the pages' own arithmetic: every identity that bsparse.generic finds
holds under truncation (tests/test_generic.py), so a typing error would show up as a failing check.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from bsparse.normalize import UNIT_SCALE, era_of, parse_amount, parse_date, period_role  # noqa: E402
from bsparse.tree import build  # noqa: E402

PAGES = {
    "segment_profit": {
        "title": "3．報告セグメントごとの連結業務粗利益、連結実質業務純益及び固定資産の金額に関する情報",
        "period": "前連結会計年度(自 2022年4月1日 至 2023年3月31日)", "unit": "百万円", "statement": "segment_information",
        "columns": [["リテール部門"], ["法人マーケット", "部門"], ["法人マーケット", "不動産事業"],
                    ["法人マーケット", "証券代行事業"], ["法人マーケット", "資産金融事業"], ["受託財産部門"],
                    ["市場部門"], ["その他"], ["合計"]],
        "rows": [  # label, indent level, one entry per column as printed
            ("連結業務粗利益", 0, "56,049 111,572 50,894 47,536 13,141 353,553 28,245 19,790 569,210"),
            ("単体", 1, "39,200 100,903 45,110 42,657 13,135 105,409 21,355 39,607 306,476"),
            ("金利収支", 2, "7,987 2,581 — — 2,581 9,369 310,759 40,208 370,906"),
            ("非金利収支", 2, "31,213 98,322 45,110 42,657 10,553 96,040 △289,404 △601 △64,429"),
            ("子会社等", 1, "16,848 10,668 5,784 4,878 5 248,143 6,889 △19,816 262,734"),
            ("経費", 0, "51,388 39,426 16,174 17,087 6,164 250,716 30,186 44,859 416,578"),
            ("連結実質業務純益", 0, "4,660 72,146 34,720 30,448 6,976 102,836 △1,941 △25,068 152,632"),
            ("固定資産", 0, "32,208 11,767 2,447 6,774 2,545 18,822 26,439 128,301 217,539"),
            ("固定資産の増加額", 0, "10,243 6,555 1,178 4,230 1,146 11,553 4,845 15,824 49,023"),
            ("減価償却費", 0, "4,365 4,446 918 2,519 1,009 6,016 4,727 11,259 30,815"),
        ],
    },
    "boj_meiji_assets": {   # this crop prints neither a title nor a unit
        "title": None, "period": None, "unit": None, "statement": None,
        "columns": [["明治15年12月"], ["16年12月"], ["17年12月"], ["18年12月"]],
        "rows": [  # circled numbers are footnote markers printed beside the amounts
            ("（資産）", 0, ""),
            ("1. 地金", 1, "— — — 35"),
            ("金地金", 2, "— — — —"),
            ("2. 現金", 1, "①715 2,265 3,279 9,041"),
            ("3. 国庫金・官金", 1, "— 3,997 — 11,404"),
            ("(1)国庫貸付金", 2, "— ②3,997 — ⑥11,404"),
            ("(2)地金銀正貨買上基預け金", 2, "— — — —"),
            ("(3)朝鮮政府貸渡金", 2, "— — — —"),
            ("(4)寄託預け金", 2, "— — — —"),
            ("4. 政府貸出", 1, "— 1,020 — 1,000"),
            ("(1)政府貸付金", 2, "— ③1,000 — ⑦1,000"),
            ("(2)政府法定貸上金", 2, "— ④20 — —"),
            ("5. 民間貸出", 1, "477 1,248 3,404 3,933"),
            ("(1)定期貸", 2, "477 692 1,021 2,586"),
            ("(2)当座貸", 2, "— — ⑤392 32"),
            ("(3)割引手形", 2, "— 556 1,991 1,315"),
        ],
    },
}


def gold(name: str) -> dict:
    spec, columns, era = PAGES[name], [], None
    for j, path in enumerate(spec["columns"], 1):
        heading = " ".join(path)
        era = era_of(heading) or era
        columns.append({"id": f"c{j}", "header_raw": heading, "header_path": path,
                        "period_end": parse_date(heading, era), "role": period_role(heading)})
    rows = [{"label": label, "level": level, "cells": {f"c{j}": parse_amount(t) for j, t in enumerate(values.split(), 1)}}
            for label, level, values in spec["rows"]]
    unit = spec["unit"]
    meta = {"amendment": None, "section_raw": None, "title_raw": spec["title"], "statement": spec["statement"],
            "unit_raw": unit, "unit_scale": UNIT_SCALE.get(unit) if unit else None, "currency": "JPY",
            "period_raw": spec["period"], "period_end": parse_date(spec["period"]) if spec["period"] else None}
    table = build({"schema": "bsparse/0.1", "source": {"file": f"{name}.png", "reader": "hand transcription"},
                   "meta": meta, "columns": columns, "rows": rows, "warnings": []})
    table["provenance"] = {"status": f"answer key (gold) for data/extra/{name}.png",
                           "method": "typed by hand from the image (data/gold/extra_pages.py), every row compared with it",
                           "arithmetic": "every identity found by bsparse.generic holds (tests/test_generic.py)",
                           "independence": "independent of every reader: no PDF text layer exists for this page",
                           "reviewed_on": "2026-10-22"}
    return table


if __name__ == "__main__":
    for name in PAGES:
        out = HERE / f"{name}.gold.json"
        out.write_text(json.dumps(gold(name), ensure_ascii=False, indent=1), encoding="utf-8")
        print("wrote", out)
