"""End-to-end tests. Run: python -m pytest -q  (or: python tests/test_pipeline.py)"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from bsparse import parse_pdf
from bsparse.align import arbitrate, score
from bsparse.tree import build
from bsparse.verify import verify
from bsparse.vlmread import read_vlm_text

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "data/sample/balance_sheet_after_correction.pdf"
GOLD = json.loads((ROOT / "data/gold/balance_sheet_after_correction_p1.gold.json").read_text(encoding="utf-8"))


def as_vlm_html(table: dict, indent: bool = False) -> str:
    """Render a table the way document VLMs usually return it: an HTML table, no indentation."""
    head = "".join(f"<td>{c['header_raw']}</td>" for c in table["columns"])
    rows = [f"<tr><td></td>{head}</tr>"]
    for r in table["rows"]:
        label = ("\u3000" * r["level"] if indent else "") + r["label"]
        vals = "".join(f"<td>{r['cells'][c['id']]['text'] if c['id'] in r['cells'] else ''}</td>" for c in table["columns"])
        rows.append(f"<tr><td>{label}</td>{vals}</tr>")
    return f"{table['meta']['title_raw']}\n（単位：千円）\n<table>{''.join(rows)}</table>"


def as_nebula_markdown(table: dict) -> str:
    """Markdown in the style of the Nebula screenshot: indented labels, <br> inside header cells."""
    head = " | ".join(c["header_raw"].replace(" (", "<br>(") for c in table["columns"])
    lines = ["(訂正後)", "## 3．連結財務諸表及び主な注記", "### (1) 連結貸借対照表", "(単位：千円)", "",
             f"| 科目 | {head} |", "|---|---:|---:|"]
    for r in table["rows"]:
        vals = " | ".join(r["cells"][c["id"]]["text"] if c["id"] in r["cells"] else "" for c in table["columns"])
        lines.append(f"| {chr(0x3000) * r['level']}{r['label']} | {vals} |")
    return "\n".join(lines)


def with_cell(table: dict, label_path: str, col: str, text: str) -> dict:
    from bsparse.normalize import parse_amount
    t = copy.deepcopy(table)
    row = next(r for r in t["rows"] if r["path"] == label_path)
    row["cells"][col] = {**parse_amount(text), "bbox": row["cells"][col].get("bbox")}
    return t


LAND = "資産の部/固定資産/有形固定資産/土地"


def test_text_layer_matches_answer_key():
    table, report = parse_pdf(str(PDF))
    s = score(table, GOLD)
    assert s["page_exact_match"], s
    assert report["verdict"] == "verified" and report["rounding"]["inferred"] == "truncate"
    assert report["summary"]["arithmetic"] == {"pass": 20}


def test_vlm_html_without_indentation_rebuilds_the_same_tree():
    table = build(read_vlm_text(as_vlm_html(GOLD), reader="vlm:test"))
    assert table["structure_from"] == "labels"
    s = score(table, GOLD)
    assert s["cell_accuracy"] == 1.0 and s["parent_accuracy"] == 1.0 and s["kind_accuracy"] == 1.0, s
    assert verify(table)["verdict"] == "verified"


def test_nebula_style_markdown_with_br_and_indentation():
    table = build(read_vlm_text(as_nebula_markdown(GOLD), reader="vlm:nebula-style"))
    assert table["structure_from"] == "indentation"
    s = score(table, GOLD)
    assert s["page_exact_match"], s


def test_real_misread_is_flagged_and_localized():
    # 705,403 -> 705,408 is the misread I made from the low-resolution screenshot
    bad = with_cell(GOLD, LAND, "c2", "705,408")
    rep = verify(bad)
    assert rep["verdict"] == "flagged"
    assert any(x["label"] == "土地" and x["column"] == "c2" for x in rep["suspects"])
    # the naive |gap| <= n tolerance lets this one through; the truncation model does not
    assert verify(bad, mode="naive_tolerance")["verdict"] == "verified"


def test_arbitration_repairs_a_vlm_misread_using_the_checks():
    vlm = build(read_vlm_text(as_vlm_html(with_cell(GOLD, LAND, "c2", "705,408")), reader="vlm:test"))
    merged, log = arbitrate(vlm, GOLD)  # reader A = VLM (wrong), reader B = text layer
    assert [d["decision"] for d in log["decisions"]] == ["take_b"]
    assert log["final_verdict"] == "verified"


def test_swap_within_a_group_is_invisible_to_arithmetic():
    # the kind of error this correction notice fixed: totals unchanged, values on the wrong lines
    path_a = "資産の部/固定資産/投資その他の資産/投資有価証券"
    path_b = "資産の部/固定資産/投資その他の資産/関係会社株式"
    t = copy.deepcopy(GOLD)
    ra = next(r for r in t["rows"] if r["path"] == path_a)
    rb = next(r for r in t["rows"] if r["path"] == path_b)
    ra["cells"]["c2"], rb["cells"]["c2"] = rb["cells"]["c2"], ra["cells"]["c2"]
    assert verify(t)["verdict"] == "verified"           # arithmetic cannot see it
    assert not score(t, GOLD)["page_exact_match"]       # the answer key can
    merged, log = arbitrate(t, GOLD)                    # and a second reader flags it for a human
    assert len(log["needs_human"]) == 2


def test_cli_read_vlm_score_and_arbitrate():
    import tempfile
    from bsparse.__main__ import main
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "vlm.md"
        src.write_text(as_vlm_html(with_cell(GOLD, LAND, "c2", "705,408")), encoding="utf-8")
        assert main(["read-vlm", str(src), "--name", "vlm", "--out", d]) == 0
        assert (Path(d) / "vlm.checks.md").exists()
        pred = json.loads((Path(d) / "vlm.json").read_text(encoding="utf-8"))
        assert score(pred, GOLD)["cell_accuracy"] < 1.0
        assert main(["parse", str(PDF), "--out", d]) == 0
        assert main(["arbitrate", str(Path(d) / "vlm.json"),
                     str(Path(d) / "balance_sheet_after_correction_p1.json"), "--out", d]) == 0
        log = json.loads((Path(d) / "arbitration.json").read_text(encoding="utf-8"))
        assert [x["decision"] for x in log["decisions"]] == ["take_b"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
